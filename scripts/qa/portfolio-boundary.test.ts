import { test, expect, jest } from 'bun:test';
import { resolve } from 'node:path';
const target = resolve(import.meta.dir, '../..');
const qa = resolve(target, '.local/source-target-qa');
const source = process.env.REVIEW_ROOM_SOURCE?.replaceAll('\\', '/');
const { convexTest } = source ? await import(`${source}/node_modules/convex-test/dist/index.js`) : {};
const { default: schema } = source ? await import(`${source}/convex/schema.ts`) : {};
const { internal } = source ? await import(`${source}/convex/_generated/api.js`) : {};
const modules = source ? Object.fromEntries([...new Bun.Glob('**/*.{ts,js}').scanSync({ cwd: `${source}/convex` })].map(file => [`../convex/${file}`, () => import(`${source}/convex/${file}`)])) : {};
const transcript: unknown[] = [];
async function receive(path: string, body = '', headers = { authorization: 'Bearer qa-ingest-only' }) {
  const process = Bun.spawn(['uv', 'run', '--no-project', '--python', '3.12', '--with-requirements', 'backend/requirements.txt', 'python', '-X', 'utf8', 'scripts/qa/portfolio_receiver.py'], { cwd: target, env: { ...globalThis.process.env }, stdin: 'pipe', stdout: 'pipe', stderr: 'pipe' });
  process.stdin.write(JSON.stringify({ path, body, headers })); process.stdin.end();
  const [stdout, stderr, exit] = await Promise.all([new Response(process.stdout).text(), new Response(process.stderr).text(), process.exited]);
  if (exit) throw new Error(stderr);
  const response = JSON.parse(stdout);
  transcript.push({ path, requestBody: body ? JSON.parse(body) : null, response });
  if (response.status >= 400) console.error('Receiver rejected', path, response);
  return response;
}

// Opt-in only: REVIEW_ROOM_SOURCE points to the explicitly authorized local sender checkout.
test.skipIf(!source)('actual source delivery actions interoperate with the actual receiver and its catalog', async () => {
  process.env.QA_DATABASE_DIR = resolve(qa, `db-${Date.now()}`);
  jest.useFakeTimers();
  const oldFetch = globalThis.fetch, oldKey = process.env.TRAILER_FEED_REVIEW_INGEST_KEY;
  process.env.TRAILER_FEED_REVIEW_INGEST_KEY = 'qa-ingest-only';
  globalThis.fetch = (async (url, init) => {
    if (!String(url).startsWith('https://media.v1su4.dev/trailer-feed/external/review/')) throw new Error('Unexpected external request');
    const result = await receive(String(url).split('/').at(-1)!, String(init!.body), { authorization: (init!.headers as Record<string, string>).Authorization });
    return Response.json(result.body, { status: result.status });
  }) as typeof fetch;
  try {
    const t = convexTest(schema, modules);
    const ids = await t.run(async ctx => {
      const user = await ctx.db.insert('users', { email: 'owner@review-room.invalid' });
      const owner = await ctx.db.insert('appUsers', { authUserId: user, name: 'QA owner', role: 'admin' });
      const project = await ctx.db.insert('projects', { title: 'Actual source bridge QA', slug: 'actual-source-bridge', createdBy: owner, createdAt: 1, updatedAt: 1, downloadEnabledByDefault: false });
      const asset = await ctx.db.insert('videos', { projectId: project, title: 'QA clip', originalFilename: 'qa.mp4', storageKey: 'qa/source-original', mimeType: 'video/mp4', status: 'awaiting_review', viewed: false, rating: 0, isSelect: false, commentCount: 0, tags: [], downloadEnabled: false, order: 0, uploadedBy: owner, uploadedAt: 1, updatedAt: 1 });
      const versions = [];
      for (let number = 1; number <= 7; number++) versions.push(await ctx.db.insert('assetVersions', { assetId: asset, version: number, originalKey: `qa/unchanged-source-${number}`, posterKey: number === 5 ? 'qa/source-5-poster' : undefined, mimeType: 'video/mp4', sizeBytes: 100, processingState: 'ready', createdAt: number * 100, rating: number === 5 ? 5 : 1, sourceRevision: 0, creativeMetadata: { sourceLabel: '', model: 'Source model', prompt: `Original ${number}`, notes: 'Source notes', releasePlatforms: ['Cinema'], referenceImageVersionIds: [] } }));
      await ctx.db.patch(asset, { currentVersionId: versions[6] });
      return { project, asset, versions };
    });
    const connection = await t.action(internal.destinationDelivery.connect, { destinationKey: 'trailer-feed', projectId: ids.project, mode: 'create', targetTitle: 'Actual sender canonical QA' });
    const batch = await t.mutation(internal.destinationSync.confirm, { connectionId: connection.connectionId, confirmationId: 'bridge-confirm', versions: ids.versions.slice(0, 6).map(versionId => ({ versionId, expectedMetadataUpdatedAt: null })) });
    await t.action(internal.destinationDelivery.reserve, batch);
    let snapshot = await t.query(internal.destinationSync.snapshot, { projectId: ids.project });
    for (const job of snapshot.items) await t.action(internal.destinationDelivery.item, { jobId: job.id });
    snapshot = await t.query(internal.destinationSync.snapshot, { projectId: ids.project });
    expect(snapshot.items.map(item => item.state)).toEqual(Array(6).fill('synced'));
    const originalCatalog = (await receive('catalog')).body;
    const originalVideos = originalCatalog.documents[connection.targetRunId].artifacts;
    expect(originalVideos.map(item => item.version_number)).toEqual([1, 2, 3, 4, 5, 6]);
    expect(originalVideos.find(item => item.version_number === 5).rating).toBe(5);
    expect(originalVideos.every(item => !('object_key' in item))).toBe(true);
    await t.mutation(internal.personal.updateAssetReview, { assetId: ids.asset, versionId: ids.versions[1], rating: 4, expectedSourceRevision: 0 });
    let refreshes = await t.query(internal.destinationRefresh.snapshot, { projectId: ids.project });
    await t.action(internal.destinationDelivery.refreshMetadata, { refreshId: refreshes[0].id });
    expect((await t.query(internal.destinationRefresh.snapshot, { projectId: ids.project }))[0].state).toBe('complete');
    const ratedCatalog = (await receive('catalog')).body;
    const take2 = ratedCatalog.documents[connection.targetRunId].artifacts.find(item => item.version_number === 2);
    expect(take2).toMatchObject({ rating: 4, source_revision: 1, title: 'Review version 2', thumbnail_url: null });
    const oldRefresh = transcript.findLast(item => item.path === 'metadata-refreshes');
    await t.mutation(internal.personal.updateVersionMetadata, { versionId: ids.versions[1], expectedUpdatedAt: null, metadata: { sourceLabel: '', model: '', prompt: '', notes: '', releasePlatforms: [], customFields: [], referenceImageVersionIds: [] } });
    refreshes = await t.query(internal.destinationRefresh.snapshot, { projectId: ids.project });
    const pending = refreshes.find(item => item.state === 'queued');
    await t.action(internal.destinationDelivery.refreshMetadata, { refreshId: pending!.id });
    const clearedCatalog = (await receive('catalog')).body;
    const cleared = clearedCatalog.documents[connection.targetRunId].artifacts.find(item => item.version_number === 2);
    expect(cleared).toMatchObject({ rating: 4, source_revision: 2, version_prompt: '', video_model: '', notes: '', title: 'Review version 2' });
    const replay = await receive('metadata-refreshes', JSON.stringify(oldRefresh.requestBody));
    expect(replay.status).toBe(200);
    expect((await receive('catalog')).body.documents[connection.targetRunId].artifacts).toEqual(clearedCatalog.documents[connection.targetRunId].artifacts);
    await t.mutation(internal.personal.updateAssetReview, { assetId: ids.asset, versionId: ids.versions[6], rating: 5 });
    expect((await t.query(internal.destinationSync.snapshot, { projectId: ids.project })).items).toHaveLength(6);
    for (const index of [2, 3]) await t.mutation(internal.personal.setVersionExcluded, { versionId: ids.versions[index], excluded: true });
    const unsyncs = await t.query(internal.destinationUnsync.snapshot, { projectId: ids.project });
    for (const operation of unsyncs) await t.action(internal.destinationDelivery.unsyncVersion, { unsyncId: operation.id });
    const withdrawn = (await receive('catalog')).body;
    expect(withdrawn.documents[connection.targetRunId].artifacts.map(item => item.version_number)).toEqual([1, 2, 5, 6]);
    await Bun.write(`${qa}/withdrawn-catalog.json`, JSON.stringify(withdrawn, null, 2));
    await t.mutation(internal.personal.updateAssetReview, { assetId: ids.asset, versionId: ids.versions[5], rating: 5, expectedSourceRevision: 0 });
    const changedRefreshes = await t.query(internal.destinationRefresh.snapshot, { projectId: ids.project });
    for (const operation of changedRefreshes.filter(item => item.state === 'queued')) await t.action(internal.destinationDelivery.refreshMetadata, { refreshId: operation.id });
    await Bun.write(`${qa}/changed-catalog.json`, JSON.stringify((await receive('catalog')).body, null, 2));
    for (const index of [2, 3]) {
      await t.mutation(internal.personal.setVersionExcluded, { versionId: ids.versions[index], excluded: false });
      const again = await t.mutation(internal.destinationSync.syncAgain, { connectionId: connection.connectionId, confirmationId: `bridge-restore-${index}`, versionId: ids.versions[index], expectedGeneration: 1, expectedMetadataUpdatedAt: null });
      for (let step = 0; step < 3; step++) await t.action(internal.destinationDelivery.reserve, again);
      const jobs = (await t.query(internal.destinationSync.snapshot, { projectId: ids.project })).items;
      const job = jobs.find(item => item.versionId === ids.versions[index] && item.consentGeneration === 2);
      await t.action(internal.destinationDelivery.item, { jobId: job!.id });
    }
    const restored = (await receive('catalog')).body;
    expect(restored.documents[connection.targetRunId].artifacts.map(item => item.version_number).sort()).toEqual([1, 2, 3, 4, 5, 6]);
    for (const number of [3, 4]) expect(restored.documents[connection.targetRunId].artifacts.find(item => item.version_number === number).artifact_id).toBe(originalVideos.find(item => item.version_number === number).artifact_id);
    expect(await t.run(async ctx => Promise.all(ids.versions.map(async id => (await ctx.db.get(id))!.originalKey)))).toEqual([1, 2, 3, 4, 5, 6, 7].map(number => `qa/unchanged-source-${number}`));
    await Bun.write(`${qa}/restored-catalog.json`, JSON.stringify(restored, null, 2));
    for (const versionId of ids.versions.slice(0, 6)) await t.mutation(internal.personal.setVersionExcluded, { versionId, excluded: true });
    for (const operation of await t.query(internal.destinationUnsync.snapshot, { projectId: ids.project })) await t.action(internal.destinationDelivery.unsyncVersion, { unsyncId: operation.id });
    const empty = (await receive('catalog')).body;
    expect(empty.documents[connection.targetRunId].artifacts).toEqual([]);
    await Bun.write(`${qa}/empty-catalog.json`, JSON.stringify(empty, null, 2));
    await Bun.write(`${qa}/transcript.json`, JSON.stringify({ scope: 'actual source Convex adapter actions -> actual TrailerFeed public receiver functions, local SQLite; no live service/storage authorization claim', transcript }, null, 2));
  } finally {
    globalThis.fetch = oldFetch;
    if (oldKey === undefined) delete process.env.TRAILER_FEED_REVIEW_INGEST_KEY; else process.env.TRAILER_FEED_REVIEW_INGEST_KEY = oldKey;
    jest.clearAllTimers(); jest.useRealTimers();
  }
}, 120000);
