// Offline rendering regression: node --test tests/browser/upload_results_unit.js
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

// Only the DOM operations used to construct the results table. No browser, server, or model is needed.
class Element {
  constructor(tag, text = '') { this.tag = tag; this.text = text; this.nodeType = 1; this.children = []; this.attrs = {}; }
  setAttribute(key, value) { this.attrs[key] = value; }
  addEventListener() {}
  append(child) { this.children.push(child); }
  replaceChildren(...children) { this.children = children; }
  get textContent() { return this.text + this.children.map(child => child.textContent).join(''); }
}
const nodes = (root, predicate) => [root, ...root.children.flatMap(child => nodes(child, predicate))].filter(predicate);

test('uploaded results preserve agent provenance across reviewer decisions', () => {
  const source = fs.readFileSync(path.join(__dirname, '../../traceability/demo/app.js'), 'utf8');
  const context = vm.createContext({
    window: { TRACEABILITY_STATIC: true },
    document: { createElement: tag => new Element(tag), createTextNode: text => new Element('#text', text) },
    box: new Element('div'),
  });
  // Load the actual renderers without starting the app or attaching its page-wide event handlers.
  vm.runInContext(source.slice(0, source.lastIndexOf('\nwire();')), context);
  vm.runInContext(`
    const original = { status: 'supported', evidence: [{ page: 1 }] };
    const corrected = { status: 'needs_review', evidence: [{ page: 2 }, { page: 3 }] };
    const makeRow = (id, action) => ({
      component: { component_id: id, label: id, kind: 'population_label' },
      systems: { agent: { assessment: original, conflict_check: { slots: [] }, model_calls: 2 } },
      review: action ? { action, corrected_assessment: corrected } : null,
    });
    state.family = 'UPLOAD-TEST';
    state.trial = { family_id: state.family, uploaded: true, rows: [
      makeRow('corrected', 'correct'), makeRow('accepted', 'accept'), makeRow('pending'), makeRow('rejected', 'reject'),
      { component: { component_id: 'unrun', label: 'unrun', kind: 'table_row' }, systems: {} },
    ] };
    state.overview = { live: {} };
    uploads[state.family] = { name: 'Fictional SAP', trial: state.trial };
    renderUploadResults(box);
  `, context);

  const table = nodes(context.box, node => node.tag === 'table')[0];
  const rows = nodes(table, node => node.tag === 'tbody')[0].children;
  const cell = (index, cls) => rows[index].children.find(node => node.className === cls);
  assert.deepEqual(nodes(table, node => node.tag === 'th').map(node => node.textContent),
    ['Label', 'Agent proposal', 'Agent evidence', 'Agent conflict check', 'Your decision', 'Final assessment', 'Run']);
  for (let i = 0; i < 4; i++) {
    assert.equal(cell(i, 'proposal-status').textContent, 'Supported');
    assert.equal(cell(i, 'proposal-evidence').textContent, '1 quotation · SAP page 1');
    assert.equal(cell(i, 'proposal-conflict').textContent, 'No conflict');
  }
  assert.equal(cell(0, 'final-assessment').textContent, 'Needs review2 quotations · SAP pages 2, 3');
  assert.equal(cell(1, 'final-assessment').textContent, 'Supported1 quotation · SAP page 1');
  assert.equal(cell(2, 'final-assessment').textContent, 'Pending review');
  assert.equal(cell(3, 'final-assessment').textContent, 'No final assessment');
  assert.equal(cell(4, 'proposal-status').textContent, 'Not run yet');
  assert.equal(cell(4, 'final-assessment').textContent, 'Not run yet');
  assert.match(context.box.textContent, /Proposed: 4 supported\./);
  assert.doesNotMatch(context.box.textContent, /Proposed:.*needs review/);
});

test('not found on an upload with unread SAP pages is marked for a check', () => {
  const source = fs.readFileSync(path.join(__dirname, '../../traceability/demo/app.js'), 'utf8');
  const context = vm.createContext({
    window: { TRACEABILITY_STATIC: true },
    document: { createElement: tag => new Element(tag), createTextNode: text => new Element('#text', text) },
    box: new Element('div'),
  });
  vm.runInContext(source.slice(0, source.lastIndexOf('\nwire();')), context);
  vm.runInContext(`
    const makeRow = (id, status, action) => ({
      component: { component_id: id, label: id, kind: 'table_row' },
      systems: { agent: { assessment: { status, evidence: [] }, conflict_check: { slots: [] }, model_calls: 1 } },
      review: action ? { action } : null,
    });
    state.family = 'UPLOAD-GAP';
    state.trial = { family_id: state.family, uploaded: true, rows: [
      makeRow('absent', 'not_found_in_supplied_sap', 'accept'), makeRow('found', 'supported', 'accept') ] };
    state.overview = { live: {} };
    uploads[state.family] = { name: 'Fictional SAP', trial: state.trial, sap: { pages: [], unread_pages: [2, 5] } };
    renderUploadResults(box);
    var one = unreadNote('UPLOAD-ONE', { status: 'not_found_in_supplied_sap' });
    uploads['UPLOAD-ONE'] = { sap: { pages: [], unread_pages: [7] } };
    var seven = unreadNote('UPLOAD-ONE', { status: 'not_found_in_supplied_sap' });
    uploads['UPLOAD-WHOLE'] = { sap: { pages: [], unread_pages: [] } };
    var whole = unreadNote('UPLOAD-WHOLE', { status: 'not_found_in_supplied_sap' });
  `, context);

  const rows = nodes(context.box, node => node.tag === 'tbody')[0].children;
  const cell = (index, cls) => rows[index].children.find(node => node.className === cls);
  const note = 'SAP pages 2, 5 could not be read, so absence is not established. Check those pages before accepting.';
  assert.equal(cell(0, 'proposal-status').textContent, 'Not found in the SAP' + note);
  assert.equal(cell(0, 'final-assessment').textContent, 'Not found in the SAPNone cited' + note);
  assert.equal(cell(1, 'proposal-status').textContent, 'Supported');
  assert.equal(cell(1, 'final-assessment').textContent, 'SupportedNone cited');
  // An upload not yet made, and one read whole, have no note. One unread page is named in the singular.
  assert.equal(context.one, null);
  assert.equal(context.whole, null);
  assert.equal(context.seven, 'SAP page 7 could not be read, so absence is not established. Check that page before accepting.');
});
