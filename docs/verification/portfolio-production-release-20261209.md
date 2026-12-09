# Portfolio compatibility production release — December 9, 2026

Owner approved merging and deploying both coordinated PRs. [Trailer Feed PR #10](https://github.com/gordo-v1su4/trailer-feed/pull/10) was marked ready and merged with an exact-head check at `e5ec1d4ba19b934574b3bb2ae337d3c170a51455`. Merge commit: `8b97f5d0e8f95eab073a4ae539fd444c0decadcc`. Review Room PR #44 is the separate coordinated source release.

## Frontend release and promotion guard

The existing production frontend contained the owner's uncommitted TakeStage/player/intro/temporary-wall UI on `codex/video-transitions`, based on `4e3abdd`. Deploying Git main directly would have regressed that UI. The release used an ignored copied export combining those exact owner files with the reviewed compatibility chooser/types and number-only Player changes. No unrelated owner UI was committed or original file modified.

The existing Vercel project is `prj_dNKFMH3swl3yB68lzcT91hPPU5gN`, team `team_hAfdzqrVMkLwa63A3OxjexKN` / `gordo-v1su4s-projects`. Before merging, `autoAssignCustomDomains` was changed from `true` to `false` and read back. The existing Git connection and `main` production branch remain intact. The false setting was read back again after explicit promotion; it remains false. The canonical non-secret BWS record is `TRAILER_FEED_VERCEL_AUTO_ASSIGN_CUSTOM_DOMAINS` in `hermes_keys`; proxmox-home/vault inventory capture was completed by the coordinator (`proxmox-home` commit `0a0fd55`). No application environment or credential value was changed.

[Issue #11](https://github.com/gordo-v1su4/trailer-feed/issues/11) owns future preservation of the owner UI in Git and restoration of normal automatic promotion. Do not restore the prior `true` setting until that issue's owner-UI Git integration and release checks pass. Explicitly promoting this artifact did not re-enable automatic assignment.

| Role | Deployment |
| --- | --- |
| Previous production / frontend rollback | `dpl_FWByv28NeLWwiXMcgq4hH6vQU3EK`, `trailer-feed-m0pdm2j17-gordo-v1su4s-projects.vercel.app` |
| Released copied owner UI plus compatibility | `dpl_52TQ1oPXYfjEeaeqPdzCyGF5dDwH`, `trailer-feed-3ptblvrzs-gordo-v1su4s-projects.vercel.app` |
| Public production | `https://www.trailerfeed.video/` |
| Superseded first stage; never promoted | `dpl_8opdDzkUfTzt9sy8cq4c7rsgp7iy` |

The final stage included the tracked static assets and was deployed with Vercel CLI 68.9.0 using `--prod --skip-domain`, then verified Ready, HTML/entrypoints/favicon and an exact owner-manifest match (48 projects, 186 videos and 186 posters). The earlier stage omitted supplemental static assets and was superseded before any production promotion. The final stage was promoted explicitly by ID. A 102-file local source manifest has SHA256 `4a35a0829dc337a060ae0772c6eb25102020fdfd471ba363e1afffbc5d95f55d`; it stays under ignored `.local/tf-release-source-manifest.json`. The copied source export stays under `.local/release-portfolio-20261209`.

Vercel's recommended authenticated `vercel curl` command unexpectedly created one automation protection-bypass credential during stage inspection. The task-created entry was uniquely identified by its creation metadata, revoked using the native targeted-disable command, and absence verified. There were zero pre-existing bypass entries and zero remaining entries. Its value was never printed, committed or retained as a durable BWS item. Deployment Protection was not disabled. Avoid using that CLI command again if it would create another persistent bypass.

## Backend preflight, deployment and rollback

Running backend `68837a7858610698f959141d10b42a6f86232654` was proven an ancestor of the candidate. Its `backend/` and `deploy/` files match the candidate's `4e3abdd` baseline, so this release introduces only the reviewed backend compatibility delta. Before merge/deploy, the updater timer was verified inactive and disabled, the old container healthy and the rollback image available.

An online SQLite backup was made with the standard backup API through existing host `uv`, and integrity checked. No volume recreation or database restore occurred.

| Receipt | Value |
| --- | --- |
| Explicit preflight backup | `/opt/trailer-feed/backups/pre-portfolio-compat-20261209-68837a78.sqlite` |
| Preflight backup SHA256 | `50c102d9a3a3852a927b8bbc444409943b4fa21d1b300bb1d79be94917927cff` |
| Updater's additional online backup | `/opt/trailer-feed/backups/68837a7858610698f959141d10b42a6f86232654.sqlite` |
| Updater backup SHA256 | `8e7751b609e89294df2f1a1252e2775a7124c4d668e02fe3dfe550889d76ee56` |
| Old image, retained | `trailer-feed-api:68837a7858610698f959141d10b42a6f86232654`, `sha256:4e098eee2c2052480ee8b9170393fb1bd52285cbbee4b7d717bc0ac4e0b35813` |
| New healthy image | `trailer-feed-api:8b97f5d0e8f95eab073a4ae539fd444c0decadcc`, `sha256:e9dc9ccd486e5ee37c6ce701191d1062a9881b1887d3751b72c0620074856715` |
| Persistent catalog | `trailer-feed-data`, `/data/trailer-feed.sqlite` |

Deployment used the documented existing `sudo systemctl start trailer-feed-update.service` path. `/opt/trailer-feed/release` and public `/trailer-feed/health` now report merge commit `8b97f5d0e8f95eab073a4ae539fd444c0decadcc`. Docker remains project `trailer-feed`, service `api`, config `/opt/trailer-feed/repo/deploy/compose.yaml`; its existing Dockhand ownership was not replaced. The timer remains inactive and disabled. Runtime env remains mode 0600, 368 bytes; its contents were not printed or changed.

Before/after: 30 catalog documents, six projects, integrity `ok`, identical logical document digest `30de0aadae183da97bf4f91a573eade0ffb0cc04de4dbfa5fff4b6cde4f88b90`. This comparison was captured before any coordinated private source QA. Binary backup hashes differ between independent online backups; the logical catalog digest is the unchanged-data check.

Using the existing BWS-injected partner credential, public status returned 200 for an unregistered QA identity. A `refresh-source` payload with rating/revision zero and `poster_url: null` parsed and reached the expected 409 disconnected-version fence. Neither probe mutated records or media. This verified receiver readiness before the coordinator merged the source PR.

Rollback points are retained, not rehearsed. Frontend rollback can explicitly promote `dpl_FWByv28NeLWwiXMcgq4hH6vQU3EK`, then verify the promotion guard remains false. Backend rollback uses the retained old image/commit through the same compose project and existing volume; do not restore SQLite merely to roll back these additive JSON fields. A data restore is a separate deliberate recovery action. Keep the timer disabled during recovery.

## Public runtime evidence

No request interception, fixture responses or source-record writes were used for these production checks:

- Default temporary wall: 48 tiles; real temporary video decoded at 1280×720, readyState 4, advancing time.
- `/?catalog`: six existing canonical projects; hover and the actual TakeStage player loaded controlled Review Room destination-media URLs at 1280×720, readyState 4, advancing time.
- The canonical 30.041667-second take crossed its end and looped the same URL. The visible/accessibility take names were `Take 1`, `Take 2`, `Take 3`.
- A fresh 390×844 Chromium touch-emulated session showed seven decoded posters out of seven visible before any tap, with only one tile video attached.
- No page errors. The browser was closed afterward. This is Chromium mobile emulation, not a physical Safari/Android device claim.

Screenshots stay local under `output/playwright/tf-release-default-desktop.png`, `tf-release-canonical-desktop.png` and `tf-release-default-mobile.png`. Local runtime receipt: `.local/tf-public-release-check.json`, SHA256 `d52aa45f3b1376695818b23e93a0060d743cf495599e53112002380f2340ec78`. [Sanitized machine-readable release receipt](portfolio-production-release-20261209.json).

The original owner's Player, GpuVideo, TakeStage and portfolio route hashes still match the before/after hashes in [the boundary receipt](portfolio-boundary-receipt.json); its dirty-path inventory and original branch remain intact. The temporary manifest, original source files and stored media were preserved. Full private source-to-target publication/rating/withdrawal/restore acceptance remains the coordinated source QA responsibility, distinct from these existing-media production playback checks.
