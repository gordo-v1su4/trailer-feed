# Portfolio compatibility evidence — 2026-12-09

Scope: GitHub [trailer-feed#9](https://github.com/gordo-v1su4/trailer-feed/issues/9), isolated `codex/tf-portfolio-compat` from `4e3abdde745fc70a637419bb88279ad691b4dbe9`. No deployment or push. The canonical media URLs in tests are QA fixtures fulfilled locally, not live Review Room delivery evidence.

## Receiver

The public registration/refresh/document interfaces in `backend/test_external.py` verify persistence through restart, optional old payloads, validation, no media copy, ordered updates/clears, stale/equal revision no-op receipts, operation replay/conflict, unchanged root media URL, private target metadata and custom cover preservation, controlled image replacement, image tombstones, suppression blocking refresh, and same-target reactivation preserving artifact ID/version number at a fresh consent generation. Existing refresh-empty, reserve/retry, deletion and reactivation coverage remains passing.

Command: from `backend`, `uv run --no-project --python 3.12 --with-requirements requirements.txt python -X utf8 -m unittest discover` — 52 tests passed in the original candidate. After the display-title follow-up, the affected receiver suite `python -X utf8 -m unittest test_external` passed 31 tests using the same uv/requirements prefix.

Red/green evidence: registration first failed with missing `rating`; invalid rating initially consumed a reservation; canonical refresh initially returned 400; stale source revision initially overwrote the newer snapshot. Each failure preceded its narrow implementation.

Parent review found that an empty source label could blank the display title. The receiver-interface regression first failed with `''` instead of `Review version 1`, then passed after preserving the registration fallback while retaining the empty source label in creative metadata. It verifies the project document remains identical.

## Catalog

`bun test scripts/test-portfolio-catalog.test.ts` exercises the public studio refresh/channel interfaces through Vite's production Svelte transform. Four tests pass: highest-rated canonical default/poster; tie and unrated/local fallback; persisted number removal/restore, unavailable take filtering and empty-show hiding; intentional custom title-card cover. The first test failed with old hero `take-2` instead of rated `take-1`, then passed after restricting the existing chooser's candidate cohort.

## Browser/player

The isolated Vite server ran on `127.0.0.1:5197`; the original owner's server/checkout was not touched. `scripts/test-portfolio-player.js` intercepts only fixture catalog/media requests in its own Playwright session and exercises the real portfolio route/player. Its first meaningful failure rendered thumbnail numbers `[1,2,3,4]`; the `Take.number` label-only change yields `[1,2,5,6]` and matching accessible labels. It also verifies:

- Default hover video and generated poster both belong to highest-rated take 5.
- Clicking take 2 selects its actual controlled video URL.
- A real one-second H.264 test video crosses its end, loops, and remains take 2.
- Updating ratings through the running public studio refresh preserves manual take 2.
- Restoring takes 3/4 returns numbers `[1,2,3,4,5,6]`.
- Removing all eligible takes hides the show tile/player.

Reproduce in this isolated checkout:

```powershell
bunx vite dev --host 127.0.0.1 --port 5197 --strictPort
# A separate shell:
New-Item -ItemType Directory -Force .local,output/playwright | Out-Null
ffmpeg -hide_banner -loglevel error -f lavfi -i testsrc2=size=320x180:rate=24 -t 1 -c:v libx264 -pix_fmt yuv420p -movflags +faststart -y .local/portfolio-test.mp4
bunx @playwright/cli -s=tf-portfolio-compat open about:blank
bunx @playwright/cli -s=tf-portfolio-compat run-code --filename scripts/test-portfolio-player.js --raw
bunx @playwright/cli -s=tf-portfolio-compat close
```

The script writes a local screenshot to `output/playwright/portfolio-compat.png`. The test clip and screenshot are not release media or committed originals. Browser fixtures demonstrate playback behavior, not server CORS/grant authorization or a source outbox's delivery.

## Checks

`bun run check`: zero errors/warnings. Svelte autofixer reports no issues in the two changed Svelte files; its advisory suggestions concern existing media-event effects and an existing number-allocation Set. No effect or loop rewrite was made.

`bun test scripts/`: 15 tests, 62 assertions passed. Vite logs `The build was canceled` when the fixture test closes its middleware server during dependency pre-optimization; the suite exits 0 with all assertions passed. `BUILD_DIR=.local/portfolio-build bun run build` also passed, with generated catalog files restored afterward so no dataset changes enter this patch.

## Protected owner UI integration

The original `C:\Users\Gordo\Documents\Github\trailer-feed` checkout remains dirty on `codex/video-transitions`. Read-only comparison found owner changes in Player/GpuVideo/layout/route/webgpu, with untracked TakeStage, SignalIntro and the temporary-wall manifest/helpers. This patch edits none of those original files. It contains only backend receiver/tests, artifact types, the existing `featuredTake` chooser, Player number/ARIA expressions, and compatibility docs/tests.

The owner's Player replaces GpuVideo with TakeStage and changes chrome/transitions. Our Player diff changes only two take loops and their numeric/ARIA expressions, leaving those rendering decisions untouched. These lines still match the owner version and can be merged independently. The owner route uses temporary-wall selection, while the isolated base defaults to canonical catalog; no route/dataset delta is included in this patch. Applying the patch must retain the owner's route and temporary-wall manifest. Canonical ranking is consumed only when that route uses its existing canonical catalog path. Production combined with the owner UI requires a fresh canonical-path browser check after integration.

`git apply --check` of the entire staged patch against that dirty original checkout passed without writing to it. The original branch and dirty-path inventory were reread afterward and remained intact. The two `.gitignore` additions cover only Playwright's local session outputs and `output/playwright` evidence, so rerunning verification cannot accidentally stage a test clip/screenshot/session log.

Backend/API index `preview` retains the existing hero behavior; the frontend's `featuredTake` remains the single rating-ranking owner and overrides that preview only within its highest-rated candidate set. Direct API preview clients are not a new rating-ranking engine.

## Actual sender/receiver adapter integration

Follow-up QA invoked the real Review Room `destinationDelivery` actions through its existing Convex test adapter. The action's serialized fetch body and ingestion header were passed unmodified into the actual Trailer Feed public receiver functions against a fresh local SQLite database. Receipts came from that receiver; the harness did not invent target acknowledgements. Every possible target `httpx.Client` call was blocked so a media/storage fetch would fail the test. This establishes wire/receipt compatibility through the public interfaces, not live HTTP routing, CORS, deployed source grants or object-storage authorization.

`scripts/qa/portfolio-boundary.test.ts` passed one bounded integration test with 16 assertions. It covers real connection/reservation/six deliveries, rating snapshots with `poster_url: null`, shared-field clears and title fallback, old operation replay after a newer revision, an unpublished seventh take remaining private, exclusion/withdrawal of 3/4, same-target explicit restoration of their original artifact IDs/numbers, and all-published-take withdrawal. Source original keys remain unchanged. Generated QA payloads/catalogs and the raw request/response transcript stay ignored under `.local/source-target-qa`; none are committed.

## Combined protected owner UI

A copied ignored overlay used the owner's current Player, GpuVideo, TakeStage, SignalIntro, webgpu surface and route/layout files, plus the candidate's existing chooser/types and number-only Player patch. Existing dependencies were reused without installing anything; the QA Vite cache stayed inside the overlay. The owner route was exercised at `http://127.0.0.1:5291/?catalog`, preserving its default temporary-wall route and manifest.

The browser read the actual catalogs produced by the adapter test above. Only original/poster media bytes were intercepted using a local synthetic one-second clip. It proved default video/poster 5; visible and accessible 1/2/5/6; real selected-take looping; actual rating delivery changing the default to 6 while manual take 2 stays playing; restoration to 1–6; and empty-show hiding after actual source withdrawals. No page errors occurred. Screenshot: local `output/playwright/owner-ui-canonical.png`. The owned browser and 5291 listener were closed afterward. Four protected owner files have matching before/after hashes and the dirty-path inventory is unchanged.

The sanitized [boundary receipt](portfolio-boundary-receipt.json) records assertions, request counts, source/target revision evidence, artifact SHA256 values and owner before/after hashes. The raw local transcript and browser receipt are `.local/source-target-qa/transcript.json` and `.local/source-target-qa/owner-ui-receipt.json`.

## Reproduce bounded cross-app QA

Use an authorized local Review Room checkout with its existing dependencies. The adapter test is skipped during ordinary Trailer Feed tests unless `REVIEW_ROOM_SOURCE` is explicitly set. It replaces fetch with a strict local relay, so it cannot call a live destination. No production credentials are loaded.

```powershell
$env:REVIEW_ROOM_SOURCE='C:/Users/Gordo/Documents/Github/review-room-svelte'
$env:TRAILER_FEED_OWNER_SOURCE='C:/Users/Gordo/Documents/Github/trailer-feed'
bun test scripts/qa/portfolio-boundary.test.ts
# In a fresh isolated checkout: this refuses to replace an existing overlay.
bun scripts/qa/prepare-portfolio-owner-ui.mjs
New-Item -ItemType Directory -Force .local,output/playwright | Out-Null
ffmpeg -hide_banner -loglevel error -f lavfi -i testsrc2=size=320x180:rate=24 -t 1 -c:v libx264 -pix_fmt yuv420p -movflags +faststart -y .local/portfolio-test.mp4
# Separate shell, with cwd .local/owner-overlay:
bunx vite dev --host 127.0.0.1 --port 5291 --strictPort
# Back at the isolated checkout root, with REVIEW_ROOM_SOURCE still set:
bun scripts/qa/portfolio-owner-ui.mjs
```

The preparation script reproduces the bounded copy and captures owner hashes; the current run used the same explicit copy/number-patch steps before that reusable script was saved. Keep raw generated payloads, overlays and synthetic media out of commits. End the owned Vite session after the browser run.
