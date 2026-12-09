import { afterAll, expect, test } from 'bun:test';
import { createServer } from 'vite';

// Use the production Svelte transform and public catalog interfaces, not a copy
// of the selection algorithm or a private buildProject test export.
const server = await createServer({ server: { middlewareMode: true }, appType: 'custom', optimizeDeps: { noDiscovery: true, include: [] } });
const { studio } = await server.ssrLoadModule('/src/lib/ui/studio.svelte.ts');
const { channelsOf } = await server.ssrLoadModule('/src/lib/portfolio/site.ts');
afterAll(() => server.close());

const run = { run_id: 'canonical-rating-qa', title: 'Canonical QA', status: 'ready_for_review', created: '2026-12-01', question: '' };
function artifact(number: number, rating?: number) {
  return { artifact_id: `take-${number}`, run_id: run.run_id, version_number: number,
    artifact_type: 'video_result', status: 'generated', source: 'manual', provider: 'unknown',
    ownership: 'external', source_app: 'review-room', source_version_id: `source-${number}`,
    media_url: `https://review.v1su4.dev/api/destination-media/qa/source-${number}/original`,
    thumbnail_url: `https://review.v1su4.dev/api/destination-media/qa/source-${number}/poster`,
    title: `Take ${number}`, created_at: `2026-12-0${number}`, rating };
}
async function load(artifacts: ReturnType<typeof artifact>[], extra = {}) {
  const original = globalThis.fetch;
  globalThis.fetch = (async (url: string) => {
    const path = new URL(String(url)).pathname;
    const body = path.endsWith('comparisons.index.json') ? { runs: [{ ...run, ...extra }] }
      : path.endsWith('run.json') ? { ...run, ...extra }
      : path.endsWith('artifacts.json') ? artifacts : [];
    return new Response(JSON.stringify(body));
  }) as typeof fetch;
  try { await studio.refresh(true); } finally { globalThis.fetch = original; }
  return channelsOf(studio.projects);
}

test('canonical default and generated poster follow highest published rating over an older hero choice', async () => {
  const channels = await load([artifact(1, 5), artifact(2, 2)], { featured_artifact_id: 'take-2' });
  expect(channels).toHaveLength(1);
  expect(channels[0].take.id).toBe('take-1');
  expect(channels[0].poster).toBe('https://review.v1su4.dev/api/destination-media/qa/source-1/poster');
});

test('rating ties retain the old chooser within the highest cohort; unrated and local clips keep old defaults', async () => {
  const one = artifact(1, 5), two = artifact(2, 5), three = artifact(3, 1);
  expect((await load([one, two, three], { featured_artifact_id: 'take-1' }))[0].take.id).toBe('take-1');
  expect((await load([one, two, three], { featured_artifact_id: 'take-3' }))[0].take.id).toBe('take-2');
  expect((await load([one, { ...two, status: 'selected' }, three]))[0].take.id).toBe('take-2');
  expect((await load([one, two, three], { preview: two }))[0].take.id).toBe('take-2');
  expect((await load([artifact(1), artifact(2)], { featured_artifact_id: 'take-1' }))[0].take.id).toBe('take-1');
  const local = [one, three].map((item) => ({ ...item, ownership: 'server', source_app: undefined }));
  expect((await load(local))[0].take.id).toBe('take-3');
});

test('withdrawal leaves fixed numbers, restore returns slots, unavailable takes cannot win and empty shows disappear', async () => {
  const takes = [1, 2, 3, 4, 5, 6].map((number) => artifact(number, number === 3 ? 5 : 1));
  const visible = takes.filter((item) => ![3, 4].includes(item.version_number));
  const channels = await load([...visible, { ...artifact(7, 5), status: 'failed' }]);
  expect(channels[0].project.takes.map((take: { number: number }) => take.number)).toEqual([1, 2, 5, 6]);
  expect(channels[0].take.id).toBe('take-6');
  expect((await load(takes))[0].project.takes.map((take: { number: number }) => take.number)).toEqual([1, 2, 3, 4, 5, 6]);
  expect(await load([])).toEqual([]);
});

test('a custom project title card survives rating selection', async () => {
  const channels = await load([artifact(1, 5), artifact(2, 2)], { project_thumbnail_url: 'https://example.test/custom-cover.jpg' });
  expect(channels[0].take.id).toBe('take-1');
  expect(channels[0].poster).toBe('https://example.test/custom-cover.jpg');
  expect(channels[0].titleCard).toBe(true);
});
