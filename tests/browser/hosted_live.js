// Checks a hosted copy of the demo that can run the agent (traceability.demo_export --live) in a real browser.
// It starts one live run, which calls the model and costs a few cents on the fictional trial, then accepts that
// result, corrects another proposal with a passage found by search, and exports the matrix. Last, it uploads the
// fictional SAP and its shell as a file, has the shell read into labels, keeps three, runs the agent on one of them, and exports that matrix too. The
// Results view of that upload is then its own live runs: the check runs the two labels left from there.
// It also reads the Results view and the method page of the copy: one account of the development scores, and
// statements about sign-off and saved decisions that are true of this copy.
// Usage: node hosted_live.js <base url of the copy> <output folder for screenshots>
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const [base, out] = process.argv.slice(2);
  const sapFile = process.argv[4] || path.join(__dirname, '../../data/demonstration/demo-001.pdf');
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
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

  // The project's results on this copy: the pooled scores with one account of them, or no Results tab at all.
  const overview = await page.evaluate(() => fetch('data/overview.json').then(response => response.json()));
  const resultsTab = page.locator('.views button', { hasText: 'Results' });
  if (overview.results) {
    await resultsTab.click();
    const story = await page.locator('#results-body').textContent();
    const named = { agent: 'Agent', llm_two_pass: 'Two-pass LLM', llm_baseline: 'One-pass LLM' };
    const expected = Object.keys(named).map(key => [named[key], overview.results.headline.find(system => system.key === key).status.runs.join(', ')]);
    const shown = await page.locator('#results-body table.story:not(.final) tbody tr').evaluateAll(rows => rows.map(row => [...row.cells].slice(0, 2).map(cell => cell.textContent)));
    check(JSON.stringify(shown) === JSON.stringify(expected), 'the results show the three systems and their runs: ' + shown.map(row => row.join(' ')).join(' | '));
    check(story.includes('Development results') && story.includes('These are development results')
      && (overview.final_test ? story.includes('the held-out test is below') : story.includes('held-out trials have not been run')),
      'the results are labeled as development results, and say whether the held-out test has run');
    if (overview.final_test) {
      const final = await page.locator('#results-body table.final tbody tr').evaluateAll(rows => rows.map(row => [...row.cells].slice(0, 2).map(cell => cell.textContent)));
      const wanted = ['agent', 'llm_two_pass', 'llm_baseline'].map(key => [named[key], String(overview.final_test.systems.find(system => system.key === key).status_correct)]);
      check(JSON.stringify(final) === JSON.stringify(wanted) && story.includes('Held-out test') && story.includes('One run of each system'),
        'the held-out test shows each system and its single run: ' + final.map(row => row.join(' ')).join(' | '));
    }
    check(/A second model call[^.]* helps/.test(story) && story.includes('The agent does not outperform the two-pass LLM on average'),
      'the results say what the scores support: the second call helps, and the agent is not ahead of the two-pass LLM');
    check(!story.includes('not part of this hosted copy') && !story.includes('SECRET'), 'the Results view is not an empty page');
    await page.screenshot({ path: out + '/hosted-live-0-results.png' });
  } else {
    check(!(await resultsTab.isVisible()), 'a copy with no results offers no Results tab');
  }
  await page.locator('.views button', { hasText: 'How it works' }).click();
  const method = await page.locator('#method-body').textContent();
  const signed = (overview.references || {}).development || {};
  check(signed.signed_off === signed.trials ? method.includes('signed them off on') && !method.includes('has not signed them off')
    : method.includes('has not signed them off') || method.includes('has signed off the references of'),
    `the method page gives the sign-off the records give (${signed.signed_off} of ${signed.trials} development trials)`);
  check(method.includes('lost when it is reloaded') && method.includes('export the matrix'), 'the method page says decisions on this copy last until a reload');
  await page.screenshot({ path: out + '/hosted-live-0-method.png', fullPage: true });
  await page.locator('.views button', { hasText: 'Workbench' }).click();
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
  if ((await page.locator('#mode').textContent()).includes('Hybrid + Haiku')) {
    const trace = await page.locator('.steps').first().textContent();
    check(trace.includes('BM25 and BGE') && trace.includes('Hybrid search ranked'), 'the live trace uses hybrid retrieval');
  }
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
  // The shells are in the same file, on the page after the SAP. The server reads the SAP and then the shell.
  await page.locator('#upload-shell-first').fill('5');
  await page.locator('#upload-shell-last').fill('5');
  const seen = [failed.length, errors.length];
  await page.locator('#upload-last').fill('5');
  await page.locator('#upload-go').click();
  await page.waitForFunction(() => document.querySelector('#upload-error').textContent.includes('non-overlapping'));
  check(await page.locator('#upload-error').isVisible(), 'a shell page cannot be used as SAP evidence');
  // That refusal is expected as well, and the browser logs it. Only the 400 of this step leaves the tallies.
  failed.splice(seen[0], failed.length, ...failed.slice(seen[0]).filter(line => !(line.startsWith('400 ') && line.includes('do=read'))));
  errors.splice(seen[1], errors.length, ...errors.slice(seen[1]).filter(text => !text.includes('status of 400')));
  await page.locator('#upload-last').fill('4');
  await page.screenshot({ path: out + '/hosted-live-5-upload-form.png' });
  await page.locator('#upload-go').click();
  await page.waitForFunction(() => !document.getElementById('upload-check').hidden || !document.getElementById('upload-error').hidden, null, { timeout: 120000 });
  const refusal = await page.locator('#upload-error').isVisible() ? await page.locator('#upload-error').textContent() : '';
  check(!refusal && asked.includes('POST /api/run'), 'the server read the SAP and the shell file' + (refusal ? ': ' + refusal : ''));
  const block = page.locator('#upload-outputs .output-block');
  const labelsRead = await block.first().locator('.label-row input').evaluateAll(inputs => inputs.map(input => input.value));
  check(await block.count() === 1 && await block.first().locator('.output-title').inputValue() === 'Change from Baseline in Pain Score at Week 12'
    && await block.first().locator('.output-population').inputValue() === 'Full Analysis Set' && await block.first().locator('.output-type').inputValue() === 'table',
    'the shell was read as one table with its title and its population');
  check(['Low dose (N=XX)', 'Placebo (N=XX)', 'Mean (SD)', 'LS mean (SE)', '95% CI'].every(label => labelsRead.includes(label)) && labelsRead.some(label => label.startsWith('Missing pain scores')),
    `its ${labelsRead.length} labels were listed: ` + labelsRead.slice(0, 6).join(' | '));
  check((await page.locator('#upload-read').textContent()).includes('The model listed'), 'the page says the model listed the labels, and asks for them to be checked');
  // The context the agent will be given with every label is on the page too, to be checked and corrected like the labels.
  const endpointRead = await block.first().locator('.output-endpoint').inputValue(), groupsRead = await block.first().locator('.output-groups').inputValue();
  check(await block.first().locator('.output-endpoint').isVisible() && await block.first().locator('.output-groups').isVisible()
    && await block.first().locator('.output-visit').isVisible() && ['Low dose', 'Placebo'].every(group => groupsRead.includes(group))
    && (await block.first().locator('.output-context-note').textContent()).includes('The agent is told'),
    `the endpoint, visit, and treatment groups that were read are shown: "${endpointRead}" | "${groupsRead}"`);
  await block.first().locator('.output-endpoint').fill('Pain score (0 to 10)');
  await block.first().locator('.output-groups').fill('Low dose; Placebo; Low dose');
  await page.screenshot({ path: out + '/hosted-live-5b-upload-labels.png', fullPage: true });
  // The visitor edits the list before anything runs. Here every label but one is removed.
  await page.evaluate(() => document.querySelectorAll('#upload-outputs .label-row').forEach(row => { if (row.querySelector('input').value !== 'LS mean (SE)') row.querySelector('button').click(); }));
  check(await block.first().locator('.label-row').count() === 1, 'labels can be removed before the trial is made');
  await page.locator('#upload-go').click();
  await page.waitForFunction(() => document.getElementById('trial').value.startsWith('UPLOAD-'), null, { timeout: 60000 });
  await page.waitForSelector('#components li[data-id]');
  check(await page.locator('#components li[data-id]').count() === 3, 'the uploaded SAP is a trial with the three labels that were written');
  check((await page.locator('#progress').textContent()).includes('none run yet'), 'the list says no label has been run');
  await page.locator('#components li', { hasText: 'Full Analysis Set' }).click();
  const told = await page.locator('#context').textContent();
  check(told.includes('Pain score (0 to 10)') && told.includes('Low dose; Placebo') && !told.includes('High dose'),
    'the label carries the endpoint and the treatment groups as the visitor corrected them');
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

  // The Results view of an uploaded SAP is what the agent did on it: no saved page, and it runs the labels that are left.
  const ownResults = () => page.locator('#results-body').textContent();
  await resultsTab.click();
  check((await ownResults()).includes('Results for your SAP') && (await ownResults()).includes('the agent has run on 1 of 3 labels')
    && !(await ownResults()).includes('These are development results'), 'the Results view of the upload shows its own runs: 1 of 3 labels');
  const ranRow = page.locator('#results-body table.own tbody tr', { hasText: 'Full Analysis Set' });
  check(await page.locator('#results-body table.own tbody tr').count() === 3 && await ranRow.locator('.proposal-status .badge').count() === 1
    && /Accepted/.test(await ranRow.textContent()) && /model call/.test(await ranRow.textContent()),
    'the label that was run shows its status, the decision, and its run: ' + (await ranRow.textContent()).replace(/\s+/g, ' ').slice(0, 120));
  const callsBefore = asked.filter(line => line === 'POST /api/run').length;
  await page.getByRole('button', { name: 'Run the agent on the 2 labels not yet run' }).click();
  await page.waitForFunction(() => (document.getElementById('batch-line') || {}).textContent.startsWith('Label 1 of 2'), null, { timeout: 15000 });
  check(true, 'the two labels left are run from the Results view, one at a time');
  await page.screenshot({ path: out + '/hosted-live-7-upload-results-running.png' });
  await page.waitForFunction(() => /the agent has run on 3 of 3 labels|The runs stopped/.test(document.getElementById('results-body').textContent), null, { timeout: 240000 });
  const after = await ownResults();
  check(after.includes('the agent has run on 3 of 3 labels') && !after.includes('The runs stopped') && await page.locator('#results-body table.own .proposal-status .badge').count() === 3,
    'every label of the upload now has a live result');
  check(!/\bnull\b|\bundefined\b/.test(after), 'no absent part of the page is written out as a word');
  check(asked.filter(line => line === 'POST /api/run').length - callsBefore === 2 && await page.locator('#run-remaining').isDisabled(), 'two more runs called the function, and nothing is left to run');
  check(/1 accepted · 0 corrected · 0 rejected · 2 pending/.test(after) && /cost about \$/.test(after), 'the totals count the decisions and the cost of the runs');
  await page.screenshot({ path: out + '/hosted-live-8-upload-results.png', fullPage: true });
  const [third] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Export matrix: CSV' }).click()]);
  await third.saveAs(out + '/hosted-upload-matrix-all.csv');
  check(fs.readFileSync(out + '/hosted-upload-matrix-all.csv', 'utf8').includes('LS mean (SE)'), 'the matrix exported from the Results view holds the labels run there');

  // A correction changes the final assessment, never the account of the agent's original run.
  const proposalCells = async () => Promise.all(['.proposal-status', '.proposal-evidence', '.proposal-conflict']
    .map(selector => ranRow.locator(selector).textContent()));
  const originalProposal = await proposalCells();
  const originalSummary = await page.locator('#results-body .lede').textContent();
  check(await ranRow.locator('.final-assessment .badge').textContent() === originalProposal[0], 'accepting a proposal shows it as the final assessment');
  const unreviewed = page.locator('#results-body table.own tbody tr', { hasText: 'LS mean (SE)' });
  check((await unreviewed.locator('.final-assessment').textContent()) === 'Pending review', 'an unreviewed proposal has no final assessment');
  await ranRow.click();
  await page.locator('.pane.detail .tabs button', { hasText: 'Finding' }).click();
  await page.getByRole('button', { name: 'Correct', exact: true }).click();
  const correctionStatus = originalProposal[0] === 'Needs review' ? 'partially_supported' : 'needs_review';
  await page.locator('#tab-finding select').selectOption(correctionStatus);
  await page.locator('#tab-finding textarea').nth(1).fill('Does this population apply to this output?');
  // Change the evidence as well, so mixing its provenance would also be caught.
  while (await page.locator('#tab-finding .evidence li').count() > 1) {
    await page.locator('#tab-finding .evidence li').first().getByRole('button', { name: 'Remove' }).click();
  }
  const finalEvidenceCount = await page.locator('#tab-finding .evidence li').count();
  await page.getByRole('button', { name: 'Save correction' }).click();
  await page.waitForFunction(() => document.getElementById('progress').textContent.includes('1 corrected'));
  await resultsTab.click();
  check(JSON.stringify(await proposalCells()) === JSON.stringify(originalProposal), 'a correction preserves the original proposed status, evidence, and conflict check');
  check(await page.locator('#results-body .lede').textContent() === originalSummary, 'the Proposed totals still count agent proposals after a correction');
  check(await ranRow.locator('.final-assessment .badge').textContent() === (correctionStatus === 'needs_review' ? 'Needs review' : 'Partially supported')
    && (await ranRow.locator('.final-evidence').textContent()).startsWith(`${finalEvidenceCount} quotation`), 'the final assessment shows the reviewer correction and its own evidence');
  await page.screenshot({ path: out + '/hosted-live-9-upload-corrected.png', fullPage: true });
  await ranRow.click();
  await page.getByRole('button', { name: 'Reject', exact: true }).click();
  await page.waitForFunction(() => document.getElementById('progress').textContent.includes('1 rejected'));
  await resultsTab.click();
  check((await ranRow.locator('.final-assessment').textContent()) === 'No final assessment'
    && JSON.stringify(await proposalCells()) === JSON.stringify(originalProposal), 'rejecting a proposal leaves its original run visible and clears the final assessment');

  await page.locator('#results-body table.own tbody tr', { hasText: 'LS mean (SE)' }).click();
  check(await page.locator('#workbench').evaluate(node => node.classList.contains('on')) && (await page.locator('#components li.on').textContent()).includes('LS mean (SE)'),
    'a row of the results opens its label in the Workbench');
  // Back on a trial of the copy, the Results view is the project's development results again.
  await page.locator('#trial').selectOption(family);
  await page.waitForFunction(id => document.querySelector('#components li[data-id]') && document.querySelector('#components li[data-id]').dataset.id.startsWith(id), family);
  if (overview.results) {
    await resultsTab.click();
    check((await ownResults()).includes('These are development results') && !(await ownResults()).includes('Results for your SAP'), 'a trial of the copy shows the development results again');
  }

  // The labels can still be written by hand: the SAP is read, and an empty output is offered to fill in.
  await page.locator('.views button', { hasText: 'Workbench' }).click();
  await page.locator('#upload-open').click();
  await page.locator('#upload-file').setInputFiles(sapFile);
  await page.locator('#upload-typed').click();
  await page.waitForFunction(() => !document.getElementById('upload-check').hidden || !document.getElementById('upload-error').hidden, null, { timeout: 60000 });
  check(await page.locator('#upload-outputs .output-block').count() === 1 && await page.locator('#upload-outputs .output-title').inputValue() === ''
    && await page.locator('#upload-outputs .output-endpoint').inputValue() === '' && await page.locator('#upload-outputs .output-groups').inputValue() === ''
    && (await page.locator('#upload-read').textContent()).includes('Write the title and the labels'), 'the labels and their context can be typed instead of read from a file');
  await page.locator('#upload-cancel').click();

  check(failed.length === 0, 'no request failed: ' + JSON.stringify(failed.slice(0, 5)));
  check(errors.length === 0, 'no page errors: ' + JSON.stringify(errors.slice(0, 5)));
  await browser.close();
})();
