// Checks a hosted copy of the demo that can run the agent (traceability.demo_export --live) in a real browser.
// It starts one live run, which calls the model and costs a few cents on the fictional trial, then accepts that
// result, corrects another proposal with a passage found by search, and exports the matrix. Last, it uploads the
// fictional SAP as a file, writes three labels, runs the agent on one of them, and exports that matrix too.
// Usage: node hosted_live.js <base url of the copy> <output folder for screenshots>
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const [base, out] = process.argv.slice(2);
  const sapFile = process.argv[4] || path.join(__dirname, '../../data/demonstration/demo-001.pdf');
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 }, deviceScaleFactor: 2 });
  const errors = [], failed = [], asked = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('response', response => { if (response.status() >= 400) failed.push(response.status() + ' ' + response.url()); });
  page.on('request', request => asked.push(request.method() + ' ' + new URL(request.url()).pathname));
  const check = (ok, what) => { console.log((ok ? 'ok   ' : 'FAIL ') + what); if (!ok) process.exitCode = 1; };
  const kind = () => page.locator('#trace-kind').textContent();
  const steps = () => page.locator('.steps li:not(.pending)').count();

  await page.goto(base + '/');
  await page.waitForSelector('#components li[data-id]');
  check((await page.locator('#mode').textContent()).includes('live runs on'), 'the page says live runs are on');
  const family = await page.locator('#trial').inputValue();
  const detail = await page.evaluate(id => fetch(`data/${id}/trial.json`).then(response => response.json()), family);
  const row = detail.rows.find(item => item.component.kind === 'population_label' && item.systems.agent && item.systems.agent.steps);
  const id = row.component.component_id, saved = row.systems.agent;
  await page.locator(`#components li[data-id="${id}"]`).click();
  await page.locator('.pane.detail .tabs button', { hasText: 'Trace' }).click();
  check((await kind()).startsWith('Saved run'), 'the trace says it shows a saved run');

  // A replay takes as long as the saved run took. It is not sped up.
  const recorded = saved.steps[saved.steps.length - 1].seconds;
  let began = Date.now();
  await page.getByRole('button', { name: 'Replay the saved run' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.steps li').length > 1 && !document.querySelector('.steps li.pending'), null, { timeout: 120000 });
  const replayed = (Date.now() - began) / 1000;
  check(replayed > recorded * 0.85 && replayed < recorded + 4, `the replay took ${replayed.toFixed(1)} s for a run recorded at ${recorded.toFixed(1)} s`);

  // A live run: the function is called, steps arrive while it works, and the result replaces the saved one.
  began = Date.now();
  await page.getByRole('button', { name: 'Run the agent now' }).click();
  await page.waitForFunction(() => document.getElementById('trace-kind').textContent.startsWith('Live run in progress'), null, { timeout: 10000 });
  check(true, 'the trace says a live run is in progress');
  await page.waitForFunction(() => document.querySelectorAll('.steps li').length >= 1, null, { timeout: 30000 });
  const firstStep = (Date.now() - began) / 1000;
  await page.screenshot({ path: out + '/hosted-live-1-running.png' });
  await page.waitForFunction(() => document.getElementById('trace-kind').textContent.startsWith('Live run made at'), null, { timeout: 120000 });
  const finished = (Date.now() - began) / 1000;
  check(asked.includes('POST /api/run'), 'the page called the run function');
  check(await steps() >= 3, `the finished run shows ${await steps()} steps`);
  check(finished - firstStep > 2, `the first step showed after ${firstStep.toFixed(1)} s and the run ended after ${finished.toFixed(1)} s`);
  check(await page.getByRole('button', { name: 'Replay this run' }).count() === 1, 'the replay button now refers to this run');
  const meta = await page.locator('.trace-head .meta').textContent();
  check(/model call/.test(meta) && /about \$/.test(meta), 'the run reports its model calls and cost: ' + meta);
  await page.screenshot({ path: out + '/hosted-live-2-finished.png' });

  await page.locator('.pane.detail .tabs button', { hasText: 'Finding' }).click();
  const finding = await page.locator('#tab-finding').textContent();
  check(/Proposed by the agent|Handed to a reviewer/.test(finding), 'the finding shows the new proposal');
  if (await page.locator('#tab-finding .evidence li').count()) {
    await page.locator('#tab-finding .evidence li').first().click();
    const marked = await page.waitForFunction(() => document.querySelectorAll('#marks i').length > 0, null, { timeout: 15000 }).then(() => true, () => false);
    check(marked, 'a quotation of the live result is highlighted on its page image');
  }
  await page.screenshot({ path: out + '/hosted-live-3-finding.png' });

  // Review on the hosted copy: the function checks each decision, and the page keeps it until it is reloaded.
  check(await page.locator('#filter-decision').isVisible() && finding.includes('kept on this page'), 'review is offered, and the page says where decisions are kept');
  await page.getByRole('button', { name: 'Accept', exact: true }).click();
  await page.waitForFunction(() => document.getElementById('progress').textContent.includes('1 accepted'), null, { timeout: 30000 });
  check(true, 'accepting the live proposal updates the count');
  const other = detail.rows.find(item => item.component.component_id !== id && item.systems.agent && item.systems.agent.assessment.evidence.length);
  await page.locator(`#components li[data-id="${other.component.component_id}"]`).click();
  await page.locator('.pane.detail .tabs button', { hasText: 'Finding' }).click();
  await page.getByRole('button', { name: 'Correct', exact: true }).click();
  const before = await page.locator('#tab-finding .evidence li').count();
  await page.locator('#query').fill('analysis populations participants');
  await page.locator('#search button').click();
  await page.waitForFunction(() => [...document.querySelectorAll('.passage .ref span')].some(node => node.textContent.startsWith('Search result')));
  const cited = await page.evaluate(() => {
    const card = [...document.querySelectorAll('.passage')].find(node => node.querySelector('.ref span').textContent.startsWith('Search result'));
    const text = card.querySelector('p').firstChild;
    const range = document.createRange();
    range.setStart(text, 0);
    range.setEnd(text, text.data.length > 60 ? text.data.lastIndexOf(' ', 60) : text.data.length);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    const words = selection.toString();
    card.querySelector('.cite button').click();
    return words;
  });
  await page.waitForFunction(count => document.querySelectorAll('#tab-finding .evidence li').length === count + 1, before);
  check(cited.length > 10, 'a passage found by search was cited: ' + JSON.stringify(cited.slice(0, 40)));
  await page.locator('#tab-finding select').selectOption('needs_review');
  await page.locator('#tab-finding textarea').nth(1).fill('Which population does this label refer to?');
  await page.locator('#note').fill('Corrected on the hosted copy.');
  await page.getByRole('button', { name: 'Save correction' }).click();
  await page.waitForFunction(() => document.getElementById('progress').textContent.includes('1 corrected'), null, { timeout: 30000 });
  check((await page.locator('.verdict').textContent()).includes('Corrected by the reviewer'), 'the correction is shown as the standing assessment');
  await page.screenshot({ path: out + '/hosted-live-4-corrected.png' });
  const [download] = await Promise.all([page.waitForEvent('download'), page.locator('#export-csv').click()]);
  await download.saveAs(out + '/hosted-matrix.csv');
  const matrix = fs.readFileSync(out + '/hosted-matrix.csv', 'utf8');
  check(matrix.includes('Corrected on the hosted copy.') && matrix.includes(',accept,') && matrix.includes(',correct,'), 'the exported matrix holds both decisions');
  check(matrix.includes('live-'), 'the exported matrix holds the live result, not the saved proposal it replaced');
  // The function takes a passage only when it is the SAP's own text.
  const forged = await page.evaluate(async () => {
    const passage = { passage_id: 'DEMO-001-SAP-v1:p1:forged', page: 1, text: 'The plan says whatever a visitor would like it to say' };
    const response = await fetch('api/run?do=review', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
      family: 'DEMO-001', action: 'accept', proposal: { component_id: 'DEMO-001-TABLE-14.2.1:population', mapping_id: 'forged', candidates: [passage],
        assessment: { status: 'supported', rationale: 'r', open_questions: [], convention_ids: [], evidence: [{ passage_id: passage.passage_id, quote: passage.text }] } } }) });
    return [response.status, (await response.json()).error];
  });
  check(forged[0] === 400 && forged[1].includes('not part of the SAP'), 'a decision on a forged passage is refused: ' + forged[1]);
  // The refusal above is the one expected failure, and the browser logs it.
  failed.splice(0, failed.length, ...failed.filter(line => !line.startsWith('400 ')));
  errors.splice(0, errors.length, ...errors.filter(text => !text.includes('status of 400')));

  // Nothing the function reads is served, and a request for another trial is refused inside the stream.
  const hidden = await page.evaluate(() => fetch('_function/traceability/agent.py').then(response => response.url.endsWith('agent.py') && response.ok));
  check(!hidden, 'the function\'s own files are not served');
  const refused = await page.evaluate(() => fetch('api/run?family=NCT00000000&component=x').then(response => response.text()));
  check(refused.includes('event: failed') && !refused.includes('event: step'), 'a run for a trial outside the copy is refused');

  // A SAP of the visitor's own: the file is read by the server, and a label written here is traced against it.
  check(await page.locator('#upload-open').isVisible(), 'uploading a SAP is offered');
  await page.locator('#upload-open').click();
  await page.locator('#upload-file').setInputFiles(sapFile);
  await page.locator('#upload-first').fill('1');
  await page.locator('#upload-last').fill('4');
  await page.locator('#upload-shell-title').fill('Change from Baseline in Pain Score at Week 12');
  await page.locator('#upload-population').fill('Full Analysis Set');
  await page.locator('#upload-labels .label-row input').first().fill('LS mean (SE)');
  await page.screenshot({ path: out + '/hosted-live-5-upload-form.png' });
  await page.locator('#upload-go').click();
  await page.waitForFunction(() => document.getElementById('trial').value.startsWith('UPLOAD-'), null, { timeout: 60000 });
  await page.waitForSelector('#components li[data-id]');
  check(await page.locator('#components li[data-id]').count() === 3, 'the uploaded SAP is a trial with the three labels that were written');
  check((await page.locator('#progress').textContent()).includes('none run yet'), 'the list says no label has been run');
  await page.locator('#components li', { hasText: 'Full Analysis Set' }).click();
  await page.locator('.pane.detail .tabs button', { hasText: 'Trace' }).click();
  await page.getByRole('button', { name: 'Run the agent now' }).click();
  await page.waitForFunction(() => document.getElementById('trace-kind').textContent.startsWith('Live run made at'), null, { timeout: 120000 });
  check(asked.includes('POST /api/run') && await steps() >= 3, `the agent ran on the uploaded SAP and shows ${await steps()} steps`);
  await page.locator('.pane.detail .tabs button', { hasText: 'Finding' }).click();
  const uploaded = await page.locator('#tab-finding').textContent();
  check(/Proposed by the agent|Handed to a reviewer/.test(uploaded) && await page.locator('#tab-finding .evidence li').count() > 0,
    'the finding cites the uploaded SAP: ' + (await page.locator('.verdict').textContent()).trim().slice(0, 40));
  await page.screenshot({ path: out + '/hosted-live-6-upload-finding.png' });
  await page.getByRole('button', { name: 'Accept', exact: true }).click();
  await page.waitForFunction(() => document.getElementById('progress').textContent.includes('1 accepted'), null, { timeout: 30000 });
  const [second] = await Promise.all([page.waitForEvent('download'), page.locator('#export-csv').click()]);
  await second.saveAs(out + '/hosted-upload-matrix.csv');
  const own = fs.readFileSync(out + '/hosted-upload-matrix.csv', 'utf8');
  check(own.includes('UPLOADED-SAP') && own.includes(',accept,') && own.includes('Full Analysis Set') && !own.includes('LS mean (SE)'),
    'the matrix of the uploaded SAP holds the label that was run and the decision on it');

  check(failed.length === 0, 'no request failed: ' + JSON.stringify(failed.slice(0, 5)));
  check(errors.length === 0, 'no page errors: ' + JSON.stringify(errors.slice(0, 5)));
  await browser.close();
})();
