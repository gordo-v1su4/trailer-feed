# Review external registration checkpoint

V1S-166 implementation begins on `codex/external-review-versions`; it is not deployed.

`POST /external/review/connections` persists source project/folder IDs to a target run ID. Use `mode: "create"` with an explicitly confirmed title or `mode: "connect"` with an explicitly selected existing `run_id`. Omit `source_folder_id` for the project root. Creating with a colliding title returns409 and the existing target ID for a user choice. Replays return the persisted target despite either side's rename; they do not rematch names or silently move the connection. Removed targets cannot be recreated by a connection retry.

`POST /external/review/versions` accepts only the server-side Review ingestion bearer configured as `TRAILER_FEED_REVIEW_INGEST_KEY`. Owner login sessions do not grant this permission, and browser Origin requests are rejected. The deployment must provision this distinct secret through BWS; no runtime value has been created or configured by this code change.

First, `POST /external/review/batches` with immutable `batch_id`, connected target `run_id`, and up to 100 source identities (`source_asset_id`, `source_version_id`, timezone-aware `source_created_at`). SQLite atomically reserves every target Vn in oldest-first order before any item is delivered. A batch replay with reordered input is equivalent; changing its selection or target is a conflict. Local uploads account for these reservations too.

Each version delivery specifies that `batch_id`, target `run_id`, source identity and creation date, controlled `media_url`, optional `poster_url`, optional `grid`, up to 20 `references`, and initial `metadata`. Images specify exact `source_version_id` and controlled `media_url`; they must use the root's grant slug. Metadata copies model, prompt, source label/date, notes, release date/platforms and typed custom fields, including cleared number/boolean values. Media URLs must address the canonical HTTPS Review destination resolver and the selected exact version. Arbitrary URLs, private owner routes and token-bearing queries are rejected. The catalog contains external ownership/provenance and the resolver URL, without storage object keys or bearer credentials. Registration does not copy or fetch original media.

SQLite persists the source tuple, target project, artifact identity and assigned version. An immediate transaction serializes allocation. Retrying after restart returns the existing artifact and preserves target edits. A conflicting target project or missing disconnected artifact is rejected; ordinary retries cannot recreate it.

Reserved slots survive restart and partial delivery: a later successful delivery cannot take the failed older item's number. Concurrent retries produce one artifact. Draft projects become ready for review after successful delivery. Image attachments retain parent/source provenance and external ownership. Registration retries preserve all target edits and existing attachments. Invalid metadata does not consume the reservation.

Review connection/selection UI, durable outbox, target suppression and exact-version reactivation are implemented on stacked branches. Service provisioning, deployments and browser acceptance remain required; existing local uploads and unrelated checkout edits remain intact.

## Suppression and reactivation implementation

The stacked `codex/external-version-suppression` branch adds owner-confirmed `POST /versions/<artifact_id>/remove` with `run_id`, `confirm_artifact_id` and `expected_generation`. External removal persists `target_suppressed` before dropping the root and its external image attachments. It does not call storage or Review. Project removal also suppresses registered and reserved mappings after its existing target-storage cleanup succeeds. Source-deleted state is retained if a target removal is repeated.

Server-side `POST /external/review/status` reports exact source states, target identity and `consent_generation` for reconciliation. Every batch identity, reservation and delivered root carries a consent generation (initially1). Old delivery/batch retries cannot restore suppressed entries or act on a newer generation. A stale owner removal receives409 instead of deleting a reactivated version.

`POST /external/review/reactivations` requires `intent: "sync-again"`, exact source identity/date, target `run_id`, a new immutable `batch_id`, and the current `expected_generation`. It reserves the next generation for that exact suppressed version; optional higher `consent_generation` aligns with a Review grant whose generation advanced during an earlier failed handoff. Normal version delivery then uses the new batch/generation and a fresh Review grant. The operation replay is idempotent. Reactivation preserves Vn in the same target; another explicitly selected target gets a new local Vn. Independent persistent version counters retain the old project's allocation history after a move. Local upload allocation shares that counter under an immediate transaction.

The owner take-details UI confirms removal of the captured external artifact and consent generation, requires owner sign-in, and reloads the project after success. Takes sort by assigned target Vn, including an older source version published later. Review's explicit Sync again atomically rotates its grant and durably retries a separate reactivation operation before batch reservation; uncertain confirmations retain the same nonce, metadata revision and image preview.

## Terminal source deletion

Server-only `POST /external/review/source-deletions` accepts exact `source_asset_id`, `source_version_id` and `consent_generation`. It persists `source_deleted` before removing the corresponding root and its external image attachments, without storage or Review calls. Replays are idempotent, including after restart. Source deletion is terminal across consent generations: batch delivery, generic retry and explicit reactivation cannot recreate it. Deletion arriving before reservation creates a tombstone without allocating a target Vn; a delayed reservation is rejected.

Deleted image versions also receive terminal tombstones. Their matching external grid/reference attachments and parent links are removed deliberately while the video, Vn and populated target edits remain. Delayed initial delivery omits tombstoned images instead of recreating them. Distinct unallocated tombstone identities do not consume project Vn or collide with one another. Review emits these removals durably in its normal owner deletion/purge transaction, revokes root grants immediately, contracts deleted image allowlists and clears source reference metadata with a new revision.

## Explicit fill-empty metadata refresh

Server-only `POST /external/review/metadata-refreshes` requires `intent: "refresh-empty"`, immutable `operation_id`, exact source identity/generation, target `run_id`, controlled root `media_url`, and candidate metadata/grid/references. It accepts only a registered mapping at the same generation. Suppression, source deletion and a missing project/artifact reject refresh before mutation; refresh cannot reactivate a version.

Only empty target fields are filled. Populated model, prompt, notes, grid and references remain, as do custom values including `false` and `0`; custom identities/kinds stay stable. Deleted reference tombstones are respected. Target Vn, created date, identity and media URL stay unchanged. Changed context increments its revision to protect concurrent owner edits. SQLite stores a request hash and receipt for each operation so a lost-response replay neither adds duplicate images nor refills a field the owner cleared after that operation.

Still required: Review-side refresh consent/transport/UI, unsync, explicit replacement of a deleted folder connection, service provisioning, deployments and live acceptance. Local checks prove implementation behavior, not deployed cross-app acceptance.

## Portfolio hero take

`featured_artifact_id` on the run document chooses which playable take appears on the public Home hero and in `comparisons.index.json` preview. Owner `POST /runs/<run_id>/featured` with `{"artifact_id": "<id>"}` or `{"artifact_id": null}` sets or clears it; the take gets `status: "selected"` while it is hero.

Review ingestion may set the hero on delivery with `"featured": true` or `"is_current": true` on `POST /external/review/versions` (intended for Review Room Make current / pick sync). Without hero metadata, preview falls back to a single `selected` video, then the newest playable take.

Backend verification on Windows: `uv run --with robyn==0.88.0 --with httpx==0.28.1 python -X utf8 -m unittest discover -s backend`. UTF-8 mode is required for the existing catalog seed files.

## Ordered source snapshots and portfolio defaults (issue #9)

Registration accepts optional top-level `rating` (integer 0–5; 0 is unrated) and `source_revision` (non-negative integer). Both are stored on the exact external video artifact; absent rating means 0 and absent revision remains legacy-compatible. Booleans, fractions, negative revisions and out-of-range ratings are rejected before consuming a reservation. A registration replay still returns the existing artifact without overwriting it.

The existing metadata-refresh endpoint additionally accepts `intent: "refresh-source"`. This is a complete snapshot of source-owned shared fields: model, prompt, source label, notes, release date/platforms, typed custom fields, optional source creation metadata, grid/references, rating and optional poster URL. Omission or empty values clear those source-owned fields. It replaces the mirrored title/model/prompt/notes and detaches obsolete source image artifacts. Unknown private target metadata keys and the run's intentional custom title-card cover remain untouched. Every image/poster must still use a controlled Review resolver; neither refresh nor registration fetches/copies original media or changes the published root media URL.

An intentionally empty `metadata.sourceLabel` stays empty in `creative_metadata`; the artifact's display title falls back to `Review version <destination version_number>`, matching registration. This does not change the destination project title or custom cover. Canonical poster snapshots are also complete: an omitted `poster_url` or explicit `null` clears the generated take poster. Send the existing controlled poster URL on every `refresh-source` request, including a rating-only edit, when it should remain. `refresh-source` is not a partial metadata patch; `refresh-empty` keeps its existing poster behavior.

For explicitly ordered canonical refreshes, only a revision greater than the stored revision applies. A stale or equal revision returns HTTP 200 with `changed: false` and a durable receipt for its operation ID. Revision 0 is valid on a legacy artifact without a revision. Missing revisions retain legacy behavior; senders using `refresh-source` must always include their shared metadata/rating counter to obtain ordering. Revision is compared within the current consent generation, after checking that the exact mapping is registered. Suppression/deletion and stale generations return 409 before any mutation or replay. Sync again re-registers at the next consent generation, retaining artifact ID and target version number in the same target. `refresh-empty` retains its fill-empty semantics, including preserving populated target edits.

The existing frontend `featuredTake` interface owns presentation ranking. Among available canonical Review Room takes it restricts the chooser to the highest positive rating. Within that tied cohort it retains the existing hero-ID, single-selected, index-preview, then last-take fallback. With all ratings zero/absent, or for noncanonical local/temporary clips, the existing chooser is unchanged. This does not choose publication membership: only registered published artifacts reach the catalog, withdrawal removes them, and an empty project has no public channel. Tile ordering stays unchanged.

The default hover/open video and generated poster use that same take; an intentional project title card remains the cover. The player's existing selected-take loop and manual choice remain intact across metadata refreshes. Thumbnail numbers, accessible take names and the meter use `Take.number`, derived from destination `version_number`, rather than array index: withdrawing 3/4 leaves 1/2/5/6, and same-target restoration returns 3/4 to their original slots. A source asset's `v001` is independent of its allocated destination take number.

Verification and protected-checkout integration notes: [portfolio compatibility evidence](verification/portfolio-compatibility.md). These checks use isolated canonical fixtures; production and end-to-end Review Room delivery remain pending release acceptance. No temporary-wall manifest, route, media or owner UI changes are included.
