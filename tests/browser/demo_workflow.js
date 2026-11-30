// Drives the demo page in a real browser: browse, replay a saved run, run the agent live when the
// server has an API key, accept one proposal, correct another with a passage found by search, export.
// Usage: node demo_workflow.js <base url> <output folder>
const { chromium } = require('playwright');
const fs = require('fs');

(async () => {
  const [base, out] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 }, deviceScaleFactor: 2, acceptDownloads: true });
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  const check = (ok, what) => { console.log((ok ? 'ok   ' : 'FAIL ') + what); if (!ok) process.exitCode = 1; };
  const open = async label => { await page.locator('#components li', { hasText: label }).first().click(); await page.waitForTimeout(600); };

  await page.goto(base + '/');
  await page.waitForSelector('#components li[data-id]');
  check(await page.locator('#components li[data-id]').count() > 5, 'the component list is filled');

  // 1. A component whose label conflicts with the SAP: the finding, the highlighted quotation, the saved steps.
  await open('ANB020 (N=XX)');
  check((await page.locator('.verdict .badge').textContent()) === 'Needs review', 'the treatment column is proposed as needs review');
  check((await page.locator('.findings').textContent()).includes('Conflict found'), 'the conflict check result is shown');
  await page.waitForFunction(() => document.querySelectorAll('#marks i').length > 0);
  check(true, 'the first quotation is highlighted on the SAP page image');
  await page.screenshot({ path: out + '/demo-1-finding.png' });
  await page.locator('.pane.detail .tabs button', { hasText: 'Trace' }).click();
  await page.getByRole('button', { name: 'Replay the saved run' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.steps li').length > 2 && !document.querySelector('.steps li.pending'), null, { timeout: 30000 });
  check((await page.locator('.steps').textContent()).includes('Conflict check'), 'the replay ends with the conflict check');
  await page.screenshot({ path: out + '/demo-2-trace.png' });

  // 2. A live run, when the server allows it.
  const live = (await page.locator('#mode').textContent()).startsWith('Live runs on');
  if (live) {
    await open('Full Analysis Set');
    await page.locator('.pane.detail .tabs button', { hasText: 'Trace' }).click();
    await page.getByRole('button', { name: 'Run the agent now' }).click();
    await page.waitForFunction(() => /Code accepted the answer|Handed to a reviewer/.test(document.querySelector('#tab-trace').textContent)
      && !/Running/.test(document.querySelector('#tab-trace').textContent), null, { timeout: 180000 });
    check(true, 'a live run streamed its steps and finished');
    check(/\$0\.\d\d of/.test(await page.locator('#mode').textContent()), 'the spend meter moved: ' + await page.locator('#mode').textContent());
    await page.screenshot({ path: out + '/demo-3-live.png' });
  } else {
    console.log('skip the live run: the server has no API key');
  }

  // 3. Accept one proposal.
  await page.locator('.pane.detail .tabs button', { hasText: 'Finding' }).click();
  await open('Placebo (N=XX)');
  await page.getByRole('button', { name: 'Accept', exact: true }).click();
  await page.waitForFunction(() => document.getElementById('progress').textContent.includes('1 accepted'));
  check(true, 'accepting a proposal updates the count');

  // 4. Correct another: drop one quotation, add one found by search, and save.
  await open('Full Analysis Set');
  await page.getByRole('button', { name: 'Correct', exact: true }).click();
  const before = await page.locator('#tab-finding .evidence li').count();
  await page.locator('#query').fill('patients excluded from an analysis set listings');
  await page.locator('#search button').click();
  await page.waitForFunction(() => [...document.querySelectorAll('.passage .ref span')].some(node => node.textContent.startsWith('Search result')));
  const cited = await page.evaluate(() => {
    const card = [...document.querySelectorAll('.passage')].find(node => node.querySelector('.ref span').textContent.startsWith('Search result'));
    const text = card.querySelector('p').firstChild;
    const range = document.createRange();
    range.setStart(text, 0);
    // Whole words only: the page refuses a selection that ends inside a word.
    range.setEnd(text, text.data.length > 60 ? text.data.lastIndexOf(' ', 60) : text.data.length);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    const words = selection.toString();
    card.querySelector('.cite button').click();
    return words;
  });
  await page.waitForFunction(count => document.querySelectorAll('#tab-finding .evidence li').length === count + 1, before);
  // A selection cut inside a word is refused with a message and adds nothing.
  await page.evaluate(() => {
    const card = [...document.querySelectorAll('.passage')].find(node => node.querySelector('.ref span').textContent.startsWith('Search result'));
    const text = [...card.querySelector('p').childNodes].find(node => node.nodeType === 3 && node.data.trim().length > 12);
    const range = document.createRange();
    const from = text.data.search(/\S/);
    range.setStart(text, from + 1);
    range.setEnd(text, from + 9);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    card.querySelector('.cite button').click();
  });
  await page.waitForTimeout(300);
  check(await page.locator('#tab-finding .evidence li').count() === before + 1
    && (await page.locator('#toast').textContent()).includes('whole words'), 'a selection cut inside a word is refused');
  check(cited.length > 10 && (await page.locator('#tab-finding .evidence').textContent()).includes(cited.trim().slice(0, 30)), 'a passage found by search was cited: ' + JSON.stringify(cited.slice(0, 40)));
  await page.locator('#tab-finding select').selectOption('needs_review');
  await page.locator('#tab-finding textarea').nth(1).fill('Does the general listing rule or the title decide who is listed?');
  await page.locator('#note').fill('Corrected in the demo workflow check.');
  await page.getByRole('button', { name: 'Save correction' }).click();
  await page.waitForFunction(() => document.getElementById('progress').textContent.includes('1 corrected'));
  check((await page.locator('.verdict').textContent()).includes('Corrected by the reviewer'), 'the correction is shown as the standing assessment');
  await page.screenshot({ path: out + '/demo-4-corrected.png' });

  // 5. Export, then the other views.
  const [download] = await Promise.all([page.waitForEvent('download'), page.locator('#export-csv').click()]);
  await download.saveAs(out + '/demo-matrix.csv');
  const matrix = fs.readFileSync(out + '/demo-matrix.csv', 'utf8');
  check(matrix.includes('Corrected in the demo workflow check.') && matrix.includes(',accept,'), 'the exported matrix holds both decisions');
  await page.locator('.pane.detail .tabs button', { hasText: 'Compare systems' }).click();
  await page.waitForFunction(() => /Top 10 passages/.test(document.querySelector('#tab-compare').textContent));
  await page.screenshot({ path: out + '/demo-5-compare.png' });
  await page.locator('.views button', { hasText: 'Results' }).click();
  check((await page.locator('#results-body').textContent()).includes('Development results'), 'the results view renders');
  await page.screenshot({ path: out + '/demo-6-results.png', fullPage: true });
  await page.locator('.views button', { hasText: 'How it works' }).click();
  await page.screenshot({ path: out + '/demo-7-method.png', fullPage: true });
  check(errors.length === 0, 'no page errors: ' + JSON.stringify(errors));
  await browser.close();
})();
