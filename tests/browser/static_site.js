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
  const imageLoaded = () => page.waitForFunction(() => {
    const image = document.getElementById('page-image');
    return image.hidden || (image.complete && image.naturalWidth > 0);
  }, null, { timeout: 15000 }).then(() => true, () => false);

  await page.goto(base + '/');
  await page.waitForSelector('#components li[data-id]');
  check((await page.locator('#mode').textContent()).includes('read-only'), 'the page says it is a read-only hosted copy');
  check(await page.locator('#filter-decision').isHidden(), 'the decision filter is hidden');
  const overview = await page.evaluate(() => fetch('data/overview.json').then(response => response.json()));
  const families = await page.locator('#trial option').evaluateAll(options => options.map(option => option.value));
  check(families.length >= 1 && families.length === overview.trials.length, `the ${families.length} exported trial(s) are listed`);

  // Every trial: its data, its first and last page image, a highlighted quotation, and both matrix files.
  for (const family of families) {
    await page.locator('#trial').selectOption(family);
    await page.waitForFunction(id => document.querySelector('#components li[data-id]') && document.getElementById('export-csv').getAttribute('href').includes(id), family);
    const count = await page.locator('#components li[data-id]').count();
    check(count > 0, `${family}: components are listed`);
    const detail = await page.evaluate(id => fetch(`data/${id}/trial.json`).then(response => response.json()), family);
    if (detail.page_images !== false) {
      check(await imageLoaded(), `${family}: the first SAP page image loads`);
      await page.locator('#page-number').fill(String(detail.sap_pages.length));
      await page.locator('#page-number').dispatchEvent('change');
      check(await imageLoaded(), `${family}: the last SAP page image loads (page ${detail.sap_pages.length})`);
    }
    const cited = detail.rows.find(row => row.systems.agent && row.systems.agent.assessment.evidence.length);
    if (cited) {
      await page.locator(`#components li[data-id="${cited.component.component_id}"]`).click();
      await page.waitForSelector('#tab-finding .evidence li');
      if (detail.page_images !== false) {
        const marked = await page.waitForFunction(() => document.querySelectorAll('#marks i').length > 0, null, { timeout: 15000 }).then(() => true, () => false);
        check(marked, `${family}: a cited quotation is highlighted on its page image`);
      }
    } else {
      check(false, `${family}: no component with a cited quotation was found to check`);
    }
    const links = await page.evaluate(async () => {
      const read = async id => { const response = await fetch(document.getElementById(id).getAttribute('href')); return response.ok ? await response.text() : ''; };
      return { csv: (await read('export-csv')).split('\n')[0], json: (await read('export-json')).slice(0, 1) };
    });
    check(links.csv.includes('component_id') && links.json === '[', `${family}: both matrix files download`);
    await page.locator('.pane.detail .tabs button', { hasText: 'Compare systems' }).click();
    const keyword = await page.waitForFunction(() => document.querySelectorAll('#tab-compare li').length > 0, null, { timeout: 15000 }).then(() => true, () => false);
    check(keyword, `${family}: the comparison lists passages or citations`);
    await page.locator('.pane.detail .tabs button', { hasText: 'Finding' }).click();
  }

  check(await page.getByRole('button', { name: 'Accept', exact: true }).count() === 0
    && (await page.locator('#tab-finding').textContent()).includes('read-only'), 'review buttons are replaced by a read-only note');
  await page.screenshot({ path: out + '/static-1-finding.png' });
  await page.keyboard.press('a');
  await page.waitForFunction(() => !document.getElementById('toast').hidden && document.getElementById('toast').textContent.includes('read-only'));
  check(true, 'the accept key answers that the copy is read-only');

  await page.locator('.pane.detail .tabs button', { hasText: 'Trace' }).click();
  check(await page.getByRole('button', { name: 'Run the agent now' }).count() === 0, 'no live run is offered');
  await page.getByRole('button', { name: 'Replay the saved run' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.steps li').length > 1 && !document.querySelector('.steps li.pending'), null, { timeout: 30000 });
  check(true, 'the saved run replays');

  await page.locator('.source-tabs button', { hasText: 'Passages' }).click();
  await page.locator('#query').fill('analysis');
  await page.locator('#search button').click();
  await page.waitForFunction(() => [...document.querySelectorAll('.passage .ref span')].some(node => node.textContent.startsWith('Search result')));
  check(true, 'search over the SAP passages works in the browser');

  // A copy with the full results shows every table, one with the pooled scores shows those, and one with neither offers no tab.
  const resultsTab = page.locator('.views button', { hasText: 'Results' });
  if (overview.results) {
    await resultsTab.click();
    const results = await page.locator('#results-body').textContent();
    check(results.includes('These are development results') && await page.locator('#results-body table.story:not(.final) tbody tr').count() === 3,
      'the results view gives the three systems and labels them development results');
    check(overview.results.scope === 'summary' ? results.includes('only the pooled scores are shown') && !results.includes('The systems, every measure')
      : results.includes('The systems, every measure'), overview.results.scope === 'summary' ? 'the copy shows the pooled scores only' : 'the copy shows every table');
    await page.screenshot({ path: out + '/static-2-results.png' });
    await page.locator('.views button', { hasText: 'Workbench' }).click();
  } else {
    check(!(await resultsTab.isVisible()), 'a copy with no results offers no Results tab');
  }
  await page.locator('.views button', { hasText: 'How it works' }).click();
  const method = await page.locator('#method-body').textContent();
  check(method.includes('This hosted copy is read-only') && !method.includes('never overwritten'), 'the method page says this copy saves no decision');
  await page.locator('.views button', { hasText: 'Workbench' }).click();

  check(!asked.some(line => line.startsWith('POST') || line.includes('/api/')), 'the page asked for files only, never an API or a POST');
  check(failed.length === 0, 'no request failed: ' + JSON.stringify(failed.slice(0, 5)));
  check(errors.length === 0, 'no page errors: ' + JSON.stringify(errors.slice(0, 5)));
  await browser.close();
})();
