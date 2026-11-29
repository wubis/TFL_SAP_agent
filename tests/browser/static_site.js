// Checks a static export of the demo (traceability/demo_export.py) in a real browser.
// Usage: node static_site.js <base url of the served folder> <output folder for screenshots>
const { chromium } = require('playwright');

(async () => {
  const [base, out] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 }, deviceScaleFactor: 2 });
  const errors = [], failed = [], asked = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('response', response => { if (response.status() >= 400) failed.push(response.status() + ' ' + response.url()); });
  page.on('request', request => asked.push(request.method() + ' ' + new URL(request.url()).pathname));
  const check = (ok, what) => { console.log((ok ? 'ok   ' : 'FAIL ') + what); if (!ok) process.exitCode = 1; };
  const open = async label => { await page.locator('#components li', { hasText: label }).first().click(); await page.waitForTimeout(500); };

  await page.goto(base + '/');
  await page.waitForSelector('#components li[data-id]');
  check((await page.locator('#mode').textContent()).includes('read-only'), 'the page says it is a read-only hosted copy');
  check(await page.locator('#trial option').count() >= 1, 'the exported trials are listed');

  const conflict = await page.locator('#components li', { hasText: 'ANB020 (N=XX)' }).count();
  if (conflict) {
    await open('ANB020 (N=XX)');
    check((await page.locator('.findings').textContent()).includes('Conflict found'), 'the conflict finding is shown');
  } else {
    await page.locator('#components li[data-id]').first().click();
    await page.waitForTimeout(500);
  }
  const cited = await page.locator('#tab-finding .evidence li').count();
  if (cited) {
    await page.locator('#tab-finding .evidence li button.quote').first().click();
    await page.waitForFunction(() => document.querySelectorAll('#marks i').length > 0, null, { timeout: 15000 });
    check(true, 'a quotation is highlighted on the exported page image');
  }
  check(await page.getByRole('button', { name: 'Accept', exact: true }).count() === 0
    && (await page.locator('#tab-finding').textContent()).includes('read-only'), 'review buttons are replaced by a read-only note');
  await page.screenshot({ path: out + '/static-1-finding.png' });

  await page.locator('.pane.detail .tabs button', { hasText: 'Trace' }).click();
  check(await page.getByRole('button', { name: 'Run the agent now' }).count() === 0, 'no live run is offered');
  await page.getByRole('button', { name: 'Replay the saved run' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.steps li').length > 1 && !document.querySelector('.steps li.pending'), null, { timeout: 30000 });
  check(true, 'the saved run replays');

  await page.locator('.source-tabs button', { hasText: 'Passages' }).click();
  await page.locator('#query').fill('analysis set');
  await page.locator('#search button').click();
  await page.waitForFunction(() => [...document.querySelectorAll('.passage .ref span')].some(node => node.textContent.startsWith('Search result')));
  check(true, 'search over the SAP passages works in the browser');

  await page.locator('.pane.detail .tabs button', { hasText: 'Compare systems' }).click();
  await page.waitForFunction(() => /Top 10 passages/.test(document.querySelector('#tab-compare').textContent));
  check(true, 'the three systems are compared');

  const csv = await page.evaluate(async () => {
    const response = await fetch(document.getElementById('export-csv').getAttribute('href'));
    return response.ok ? (await response.text()).split('\n')[0] : '';
  });
  check(csv.includes('component_id'), 'the proposal matrix downloads');

  await page.locator('.views button', { hasText: 'Results' }).click();
  check((await page.locator('#results-body').textContent()).includes('Development results'), 'the results view renders');
  await page.screenshot({ path: out + '/static-2-results.png' });
  await page.locator('.views button', { hasText: 'How it works' }).click();
  await page.locator('.views button', { hasText: 'Workbench' }).click();
  await page.keyboard.press('a');
  await page.waitForTimeout(300);

  check(!asked.some(line => line.startsWith('POST') || line.includes('/api/')), 'the page asked for files only, never an API or a POST');
  check(failed.length === 0, 'no request failed: ' + JSON.stringify(failed.slice(0, 5)));
  check(errors.length === 0, 'no page errors: ' + JSON.stringify(errors.slice(0, 5)));
  await browser.close();
})();
