// Run with: bunx @playwright/cli -s=tf-portfolio-compat run-code --filename scripts/test-portfolio-player.js
// Requires the isolated dev server on 5197 and .local/portfolio-test.mp4 (a 1s test clip).
async (page) => {
  const origin = 'http://127.0.0.1:5197';
  const run = { run_id: 'canonical-player-qa', title: 'Canonical player QA', question: '', status: 'ready_for_review', created: '2026-12-01' };
  const make = (number, rating) => ({ artifact_id: `take-${number}`, run_id: run.run_id,
    version_number: number, artifact_type: 'video_result', status: 'generated',
    ownership: 'external', source_app: 'review-room', source_version_id: `source-${number}`,
    media_url: `https://review.v1su4.dev/api/destination-media/qa/source-${number}/original`,
    thumbnail_url: `https://review.v1su4.dev/api/destination-media/qa/source-${number}/poster`,
    created_at: `2026-12-0${number}`, title: `Take ${number}`, provider: 'unknown', source: 'manual', rating });
  let artifacts = [make(1, 1), make(2, 2), make(5, 5), make(6, 3)];
  const check = (condition, message) => { if (!condition) throw new Error(message); };
  await page.route('https://media.v1su4.dev/trailer-feed/data/**', async (route) => {
    const url = route.request().url();
    const body = url.endsWith('comparisons.index.json') ? { runs: [run] }
      : url.endsWith('run.json') ? run : url.endsWith('artifacts.json') ? artifacts : [];
    await route.fulfill({ json: body, headers: { 'access-control-allow-origin': '*' } });
  });
  await page.route('https://review.v1su4.dev/api/destination-media/qa/**', async (route) => {
    if (route.request().url().endsWith('/poster')) {
      await route.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180"><rect width="320" height="180" fill="#213c49"/></svg>', headers: { 'access-control-allow-origin': '*' } });
    } else await route.fulfill({ path: '.local/portfolio-test.mp4', contentType: 'video/mp4', headers: { 'access-control-allow-origin': '*' } });
  });
  await page.goto(origin);
  await page.getByRole('button', { name: 'Canonical player QA', exact: true }).waitFor({ state: 'visible' }).catch(async () => {
    await page.locator('.tile-btn').waitFor({ state: 'visible' });
  });
  // Public wall hover uses the same take/poster pair before opening.
  await page.locator('.tile-btn').hover();
  check((await page.locator('.tile-btn video').getAttribute('src')).endsWith('/source-5/original'), 'hover default must be highest-rated take 5');
  check((await page.locator('.tile-btn img.poster').getAttribute('src')).endsWith('/source-5/poster'), 'generated poster must belong to default take 5');
  await page.locator('.tile-btn').click();
  await page.locator('.player').waitFor({ state: 'visible' });
  await page.locator('.player').hover();
  const numbers = await page.locator('.chip-no').allTextContents();
  check(JSON.stringify(numbers) === '["1","2","5","6"]', `fixed chip numbers: received ${JSON.stringify(numbers)}`);
  const labels = await page.locator('.chip').evaluateAll((nodes) => nodes.map((node) => node.getAttribute('aria-label')));
  check(JSON.stringify(labels) === '["Take 1","Take 2","Take 5","Take 6"]', `fixed accessible labels: ${JSON.stringify(labels)}`);
  await page.locator('.chip').first().focus();
  await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.takes')).opacity) > 0.99);
  await page.screenshot({ path: 'output/playwright/portfolio-compat.png' });
  await page.locator('.chip[aria-label="Take 2"]').click();
  await page.waitForFunction(() => document.querySelector('.player video')?.currentSrc.endsWith('/source-2/original'));
  const video = page.locator('.player .frame video');
  await video.evaluate(async (el) => { el.muted = true; await el.play(); });
  await page.waitForFunction(() => document.querySelector('.player .frame video')?.currentTime > 0.2);
  check(await video.evaluate((el) => el.loop), 'chosen take must loop');
  await video.evaluate((el) => { el.currentTime = el.duration - 0.08; });
  await page.waitForFunction(() => document.querySelector('.player .frame video')?.currentTime < 0.5);
  check((await video.getAttribute('src')).endsWith('/source-2/original'), 'loop must not advance to another take');
  // Drive the existing public catalog refresh in the running application.
  artifacts = artifacts.map((item) => ({ ...item, rating: item.version_number === 6 ? 5 : 0 }));
  await page.evaluate(async () => { const { studio } = await import('/src/lib/ui/studio.svelte.ts'); await studio.refresh(true); });
  check((await video.getAttribute('src')).endsWith('/source-2/original'), 'metadata refresh must preserve the manually chosen take');
  artifacts = [make(1, 1), make(2, 2), make(3, 3), make(4, 4), make(5, 5), make(6, 3)];
  await page.evaluate(async () => { const { studio } = await import('/src/lib/ui/studio.svelte.ts'); await studio.refresh(true); });
  await page.waitForFunction(() => document.querySelectorAll('.chip').length === 6);
  check(JSON.stringify(await page.locator('.chip-no').allTextContents()) === '["1","2","3","4","5","6"]', 'restored take numbers must return to their original slots');
  artifacts = [];
  await page.evaluate(async () => { const { studio } = await import('/src/lib/ui/studio.svelte.ts'); await studio.refresh(true); });
  await page.waitForFunction(() => !document.querySelector('.tile'));
  return { fixedNumbers: numbers, accessibleLabels: labels, highestRatedDefault: 5, manualTakePreserved: 2, actualLoop: true, restoredNumbers: [1, 2, 3, 4, 5, 6], emptyShowHidden: true };
}
