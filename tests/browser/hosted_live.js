// Checks a hosted copy of the demo that can run the agent (traceability.demo_export --live) in a real browser.
// It starts one live run, which calls the model and costs a few cents on the fictional trial.
// Usage: node hosted_live.js <base url of the copy> <output folder for screenshots>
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
  check(asked.includes('GET /api/run'), 'the page called the run function');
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
  check(finding.includes('saves no review decisions'), 'the page says it saves no review decisions');
  await page.screenshot({ path: out + '/hosted-live-3-finding.png' });

  // Nothing the function reads is served, and a request for another trial is refused inside the stream.
  const hidden = await page.evaluate(() => fetch('_function/traceability/agent.py').then(response => response.url.endsWith('agent.py') && response.ok));
  check(!hidden, 'the function\'s own files are not served');
  const refused = await page.evaluate(() => fetch('api/run?family=NCT00000000&component=x').then(response => response.text()));
  check(refused.includes('event: failed') && !refused.includes('event: step'), 'a run for a trial outside the copy is refused');

  check(failed.length === 0, 'no request failed: ' + JSON.stringify(failed.slice(0, 5)));
  check(errors.length === 0, 'no page errors: ' + JSON.stringify(errors.slice(0, 5)));
  await browser.close();
})();
