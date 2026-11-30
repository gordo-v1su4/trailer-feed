<script lang="ts">
  import { page } from '$app/state';
  import NoSignal from '$lib/portfolio/NoSignal.svelte';
  import Screen from '$lib/portfolio/Screen.svelte';
  import PlayerIcon from '$lib/portfolio/PlayerIcon.svelte';
  import { lockTitle, tuneOnView } from '$lib/portfolio/motion';
  import { channelsOf, kindLabel, monthYear, site, timecode } from '$lib/portfolio/site';
  import { plural, studio } from '$lib/ui/studio.svelte';

  const channels = $derived(channelsOf(studio.projects));
  const index = $derived(channels.findIndex((c) => c.project.runId === page.params.id));
  const channel = $derived(index >= 0 ? channels[index] : undefined);
  const next = $derived(channels.length > 1 ? channels[(index + 1) % channels.length] : undefined);
  const takes = $derived(channel?.project.takes ?? []);

  let pickedId = $state<string | null>(null);
  const take = $derived(takes.find((t) => t.id === pickedId) ?? channel?.take);
  const onAir = $derived(take?.id === channel?.take?.id);

  // A new channel starts on its on-air take.
  $effect(() => {
    void page.params.id;
    pickedId = null;
  });

  let video = $state<HTMLVideoElement | null>(null);
  let playing = $state(true);
  let muted = $state(true);
  let current = $state(0);
  let duration = $state(0);
  let player = $state<HTMLElement | null>(null);

  $effect(() => {
    const el = video;
    if (!el) return;
    const time = () => (current = el.currentTime);
    const meta = () => (duration = el.duration || 0);
    el.addEventListener('timeupdate', time);
    el.addEventListener('loadedmetadata', meta);
    meta();
    return () => {
      el.removeEventListener('timeupdate', time);
      el.removeEventListener('loadedmetadata', meta);
    };
  });

  function seek(event: Event) {
    if (!video) return;
    video.currentTime = Number((event.currentTarget as HTMLInputElement).value);
  }

  function fullscreen() {
    const el = video as (HTMLVideoElement & { webkitEnterFullscreen?: () => void }) | null;
    if (!el) return;
    if (player?.requestFullscreen) void player.requestFullscreen().catch(() => el.webkitEnterFullscreen?.());
    else el.webkitEnterFullscreen?.();
  }

  // Takes switch in place: tap a chip, swipe the picture, or use the arrow keys.
  const takeIndex = $derived(takes.findIndex((t) => t.id === take?.id));
  let chips = $state<HTMLElement | null>(null);
  let drawer = $state(false);

  function pick(id: string) {
    pickedId = id;
    playing = true;
  }

  function step(direction: number) {
    if (takes.length < 2) return;
    pick(takes[(takeIndex + direction + takes.length) % takes.length].id);
  }

  // Keep the playing take centred in the chip row (scrolls the row, never the page).
  $effect(() => {
    void take?.id;
    const row = chips;
    const chip = row?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!row || !chip) return;
    row.scrollTo({ left: chip.offsetLeft - row.clientWidth / 2 + chip.clientWidth / 2, behavior: 'smooth' });
  });

  let swipe: { x: number; y: number } | null = null;
  function swipeStart(event: PointerEvent) {
    swipe = { x: event.clientX, y: event.clientY };
  }
  function swipeEnd(event: PointerEvent) {
    if (!swipe) return;
    const dx = event.clientX - swipe.x;
    const dy = event.clientY - swipe.y;
    swipe = null;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.4) step(dx < 0 ? 1 : -1);
    else if (Math.abs(dx) < 8 && Math.abs(dy) < 8) playing = !playing;
  }

  function onKey(event: KeyboardEvent) {
    const target = event.target as HTMLElement;
    if (target.closest('input, textarea, select, [contenteditable]')) return;
    if (event.key === 'Escape') drawer = false;
    else if (event.key === 'ArrowRight') step(1);
    else if (event.key === 'ArrowLeft') step(-1);
  }

  const grids = $derived.by(() => {
    if (!channel) return [] as { url: string; label: string }[];
    const own = take?.artifact.shot_grid_url ? [{ url: take.artifact.shot_grid_url, label: `Contact sheet for take ${take.code}` }] : [];
    const project = channel.project.shotGrids.map((grid, i) => ({ url: grid.media_url!, label: `Contact sheet ${i + 1} for ${channel.project.title}` }));
    const seen = new Set<string>();
    return [...own, ...project].filter((g) => g.url && !seen.has(g.url) && seen.add(g.url)).slice(0, 1);
  });


  function lock(node: HTMLElement) {
    lockTitle(node, 0.15);
  }
</script>

<svelte:head>
  {#if channel}
    <title>{channel.project.title}, {kindLabel(channel.kind).toLowerCase()} · Trailer Feed</title>
    <meta name="description" content={channel.logline || `${channel.project.title}, a ${kindLabel(channel.kind).toLowerCase()} on Trailer Feed with ${plural(takes.length, 'take')}.`} />
    <link rel="canonical" href={`${site.url}/work/${channel.project.runId}`} />
    <meta property="og:title" content={channel.project.title} />
    {#if channel.poster}<meta property="og:image" content={channel.poster} />{/if}
  {:else}
    <title>Trailer Feed</title>
  {/if}
</svelte:head>

<svelte:window onkeydown={onKey} />

{#if !studio.loaded}
  <div class="wait" aria-live="polite"><p class="osd muted">Tuning in</p></div>
{:else if !channel}
  <NoSignal />
{:else}
  <article class="work" data-kind={channel.kind}>
    <div class="player" bind:this={player}>
      <div class="frame" role="group" aria-label="Video. Swipe left or right for another take." onpointerdown={swipeStart} onpointerup={swipeEnd} onpointercancel={() => (swipe = null)}>
        <Screen
          src={take?.artifact.media_url}
          poster={take?.artifact.thumbnail_url || channel.poster}
          label={`${channel.project.title}, take ${take?.code ?? ''}`}
          kind={channel.kind}
          {playing}
          {muted}
          eager
          bind:video
        />
      </div>
      <div class="controls">
        <label class="scrub">
          <span class="sr-only">Seek</span>
          <input type="range" min="0" max={duration || 0} step="0.1" value={current} oninput={seek} disabled={!duration} style={`--pct: ${duration ? (current / duration) * 100 : 0}%`} />
        </label>
        <div class="bar">
          <div class="group">
            {#if takes.length > 1}<button type="button" class="ib" onclick={() => step(-1)} aria-label="Previous take"><PlayerIcon name="prev" /></button>{/if}
            <button type="button" class="ib main" onclick={() => (playing = !playing)} aria-label={playing ? 'Pause' : 'Play'}><PlayerIcon name={playing ? 'pause' : 'play'} size={20} /></button>
            {#if takes.length > 1}<button type="button" class="ib" onclick={() => step(1)} aria-label="Next take"><PlayerIcon name="next" /></button>{/if}
            <span class="time osd">{timecode(current)} / {timecode(duration)}</span>
          </div>
          <div class="group">
            {#if takes.length > 1}
              <button type="button" class="takes-toggle" aria-expanded={drawer} aria-controls="takes-drawer" onclick={() => (drawer = !drawer)}>
                {take?.code}<span class="of">/ {takes.length}</span><PlayerIcon name="chevron" size={14} />
              </button>
            {/if}
            <button type="button" class="ib" aria-pressed={!muted} onclick={() => (muted = !muted)} aria-label={muted ? 'Turn sound on' : 'Mute'}><PlayerIcon name={muted ? 'muted' : 'sound'} /></button>
            <button type="button" class="ib" onclick={fullscreen} aria-label="Full screen"><PlayerIcon name="fullscreen" /></button>
          </div>
        </div>
      </div>
      {#if takes.length > 1}
        <div class="drawer" class:open={drawer} id="takes-drawer" role="region" aria-label="Takes" inert={!drawer}>
          <p class="drawer-head osd"><span>Takes</span><span>Swipe the picture to flip</span></p>
          <ol class="chips" bind:this={chips}>
            {#each takes as t (t.id)}
              <li>
                <button type="button" class="chip" aria-pressed={t.id === take?.id} aria-label={`Play take ${t.code}${t.id === channel.take?.id ? ', hero take' : ''}`} onclick={() => pick(t.id)}>
                  {#if t.artifact.thumbnail_url}<img src={t.artifact.thumbnail_url} alt="" loading="lazy" decoding="async" />{/if}
                  <span class="chip-code osd">{t.code}</span>
                  {#if t.id === channel.take?.id}<span class="chip-hero osd" aria-hidden="true">Hero</span>{/if}
                </button>
              </li>
            {/each}
          </ol>
        </div>
      {/if}
    </div>

    <header class="head">
      <p class="crumb osd"><a class="ulink" href="/#guide">Guide</a> <span aria-hidden="true">/</span> CH {channel.code}</p>
      {#key channel.project.runId}
        <h1 class="title display" use:lock>{channel.project.title}</h1>
      {/key}
      <dl class="legend osd">
        <div title="Format"><dt class="sr-only">Format</dt><dd><span class="swatch"></span>{kindLabel(channel.kind)}</dd></div>
        <div title={`Playing take ${take?.code} of ${takes.length}${onAir ? ', the hero take' : ''}`}><dt class="sr-only">Take</dt><dd>{take?.code}<span class="muted">/{takes.length}</span>{#if onAir}<span class="hero-mark" aria-label="hero take"></span>{/if}</dd></div>
        {#if take?.model}<div title="Model"><dt class="sr-only">Model</dt><dd>{take.model}</dd></div>{/if}
        <div title="Made"><dt class="sr-only">Made</dt><dd class="muted">{monthYear(take?.createdAt || channel.project.created)}</dd></div>
      </dl>
      {#if channel.logline}
        <p class="logline">{channel.logline}</p>
      {/if}
    </header>


    {#if grids.length}
      <section class="sheets" aria-labelledby="sheets-title" use:tuneOnView>
        <div class="sec-head">
          <h2 id="sheets-title" class="sec-title display">Contact sheet</h2>
          <p class="muted">The storyboard planned before the render: one still, every shot in it.</p>
        </div>
        {#each grids as grid (grid.url)}
          <figure data-reveal>
            <img src={grid.url} alt={grid.label} loading="lazy" decoding="async" />
            <figcaption class="osd muted">{grid.label}</figcaption>
          </figure>
        {/each}
      </section>
    {/if}

    {#if next && next.project.runId !== channel.project.runId}
      <a class="next" href={`/work/${next.project.runId}`} data-kind={next.kind}>
        {#if next.poster}<img src={next.poster} alt="" loading="lazy" decoding="async" />{/if}
        <span class="next-copy">
          <span class="osd">Up next on CH {next.code}</span>
          <span class="next-title display">{next.project.title}</span>
        </span>
      </a>
    {/if}
  </article>
{/if}

<style>
  .wait {
    min-height: 100svh;
    display: grid;
    place-items: center;
  }
  .work {
    padding-top: calc(var(--header) + var(--safe-t));
  }
  .player {
    padding: 0 var(--gutter);
    background: var(--ground);
  }
  .player:fullscreen {
    padding: 0;
    display: grid;
    grid-template-rows: 1fr auto;
  }
  .frame {
    aspect-ratio: 16 / 9;
    max-height: calc(100svh - var(--header) - 64px);
    width: 100%;
  }
  .player:fullscreen .frame {
    max-height: none;
    height: 100%;
    aspect-ratio: auto;
  }
  .controls {
    display: grid;
    padding-bottom: 4px;
    border-bottom: 1px solid var(--line);
  }
  .player {
    position: relative;
  }
  .scrub {
    flex: 1;
    display: flex;
  }
  /* Seek: a thin track with a thin rectangular handle. No circles. */
  .scrub input {
    --pct: 0%;
    width: 100%;
    height: 24px;
    margin: 0;
    background: transparent;
    appearance: none;
    -webkit-appearance: none;
    cursor: pointer;
  }
  /* Played portion fades in from the start and is solid at the playhead.
     Faint ticks every tenth, like a hardware fader. */
  .scrub input::-webkit-slider-runnable-track {
    height: 3px;
    border-radius: 1px;
    background:
      linear-gradient(90deg, transparent 0, rgba(228, 222, 208, 0.9) var(--pct), transparent var(--pct)),
      repeating-linear-gradient(90deg, rgba(214, 210, 200, 0.28) 0 1px, transparent 1px 10%),
      rgba(214, 210, 200, 0.1);
  }
  .scrub input::-moz-range-track {
    height: 3px;
    background: rgba(214, 210, 200, 0.2);
  }
  .scrub input::-moz-range-progress {
    height: 3px;
    background: linear-gradient(90deg, transparent, rgba(228, 222, 208, 0.9));
  }
  .scrub input::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 4px;
    height: 16px;
    margin-top: -6.5px;
    border: 0;
    border-radius: 0;
    background: var(--lit);
  }
  .scrub input::-moz-range-thumb {
    width: 4px;
    height: 16px;
    border: 0;
    border-radius: 0;
    background: var(--lit);
  }
  .scrub input:focus-visible {
    outline-offset: 2px;
  }
  .time {
    margin-left: 8px;
    color: var(--muted);
    font-size: 11px;
    white-space: nowrap;
  }
  .bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-height: 40px;
  }
  .group {
    display: flex;
    align-items: center;
    gap: 2px;
  }
  /* Icon keys: the standard glyphs, quiet until touched. */
  .ib {
    display: inline-grid;
    place-items: center;
    width: 36px;
    height: 36px;
    padding: 0;
    border: 0;
    border-radius: 4px;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
    transition: color 0.25s, background-color 0.25s;
  }
  .ib:hover,
  .ib:focus-visible {
    color: var(--ink);
    background: rgba(214, 210, 200, 0.07);
  }
  .ib:active {
    translate: 0 1px;
  }
  .ib.main {
    color: var(--ink);
  }
  .takes-toggle {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    height: 30px;
    margin-right: 6px;
    padding: 0 6px 0 10px;
    border: 1px solid rgba(214, 210, 200, 0.12);
    border-radius: 4px;
    background: rgba(214, 210, 200, 0.03);
    color: var(--ink);
    font: 500 11px / 1 var(--f-osd);
    letter-spacing: 0.06em;
    text-transform: uppercase;
    cursor: pointer;
    transition: border-color 0.3s, background-color 0.3s;
  }
  .takes-toggle .of {
    color: var(--muted);
  }
  .takes-toggle :global(svg) {
    transition: rotate 0.4s cubic-bezier(0.16, 1, 0.3, 1);
  }
  .takes-toggle[aria-expanded='true'] :global(svg) {
    rotate: 180deg;
  }
  .takes-toggle:hover,
  .takes-toggle:focus-visible,
  .takes-toggle[aria-expanded='true'] {
    border-color: color-mix(in srgb, var(--k) 45%, transparent);
    background: color-mix(in srgb, var(--k) 10%, transparent);
  }
  /* Takes drawer: frosted and mostly transparent, it drops over the page. */
  .drawer {
    position: absolute;
    left: var(--gutter);
    right: var(--gutter);
    top: 100%;
    z-index: 6;
    margin-top: 6px;
    padding: 10px 10px 12px;
    border-radius: 8px;
    background: rgba(18, 18, 21, 0.55);
    backdrop-filter: blur(18px) saturate(1.3);
    -webkit-backdrop-filter: blur(18px) saturate(1.3);
    box-shadow: 0 24px 48px -16px rgba(0, 0, 0, 0.85);
    clip-path: inset(0 0 100% 0 round 8px);
    opacity: 0;
    visibility: hidden;
    transition: clip-path 0.55s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.3s, visibility 0s 0.55s;
  }
  .drawer.open {
    clip-path: inset(0 0 0 0 round 8px);
    opacity: 1;
    visibility: visible;
    transition: clip-path 0.55s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.3s;
  }
  .drawer::before {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: inherit;
    padding: 1px;
    background: linear-gradient(160deg, rgba(255, 246, 228, 0.4), rgba(255, 246, 228, 0.04) 45%, rgba(255, 246, 228, 0.1));
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    pointer-events: none;
  }
  .drawer-head {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    margin: 0 2px 8px;
    color: var(--muted);
    font-size: 10px;
  }
  .chip-hero {
    position: absolute;
    top: 4px;
    right: 5px;
    padding: 1px 4px;
    border-radius: 3px;
    background: rgba(0, 0, 0, 0.6);
    color: var(--k);
    font-size: 9px;
  }
  .chips {
    flex: 1;
    display: flex;
    gap: 8px;
    margin: 0;
    padding: 2px;
    list-style: none;
    overflow-x: auto;
    scroll-snap-type: x proximity;
    scrollbar-width: none;
  }
  .chips li {
    flex: none;
    scroll-snap-align: center;
  }
  .chip {
    position: relative;
    display: block;
    width: 96px;
    aspect-ratio: 16 / 9;
    padding: 0;
    border: 0;
    border-radius: 4px;
    overflow: hidden;
    background: #000;
    cursor: pointer;
    outline-offset: 2px;
  }
  .chip img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    opacity: 0.55;
    transition: opacity 0.3s, scale 0.5s cubic-bezier(0.16, 1, 0.3, 1);
  }
  /* Selected: no heavy outline. A hairline edge catches light from the top
     left, and the frame lifts on a soft shadow. */
  .chip::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: inherit;
    padding: 1px;
    background: linear-gradient(135deg, rgba(255, 246, 228, 0.95) 0%, rgba(255, 246, 228, 0.35) 30%, rgba(255, 246, 228, 0.04) 62%, rgba(255, 246, 228, 0.18) 100%);
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    opacity: 0;
    transition: opacity 0.35s;
    pointer-events: none;
  }
  .chip:hover img {
    opacity: 0.85;
    scale: 1.06;
  }
  .chip[aria-pressed='true'] img {
    opacity: 1;
  }
  .chip {
    transition: translate 0.4s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.4s;
  }
  .chip[aria-pressed='true'] {
    translate: 0 -1px;
    box-shadow: 0 8px 18px -6px rgba(0, 0, 0, 0.9), 0 2px 6px rgba(0, 0, 0, 0.5);
  }
  .chip[aria-pressed='true']::after {
    opacity: 1;
  }
  .chip-code {
    position: absolute;
    left: 5px;
    bottom: 4px;
    padding: 1px 4px;
    border-radius: 3px;
    background: rgba(0, 0, 0, 0.7);
    color: var(--ink);
    font-size: 10px;
  }
  .frame {
    touch-action: pan-y;
    user-select: none;
    -webkit-user-select: none;
  }

  .head {
    display: grid;
    grid-template-columns: repeat(12, minmax(0, 1fr));
    gap: 18px var(--gutter);
    padding: clamp(36px, 6vw, 88px) var(--gutter) clamp(48px, 7vw, 96px);
  }
  .crumb {
    grid-column: 1 / -1;
    margin: 0;
    display: flex;
    gap: 0.8em;
    align-items: center;
  }
  .title {
    grid-column: 1 / -1;
    font-size: var(--t-mega);
    transform-origin: 0 100%;
  }
  /* Legend: one quiet line of codes, separated by hairlines. */
  .legend {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    margin: 0;
    font-size: 11px;
    color: var(--ink);
  }
  .legend > div {
    display: flex;
    align-items: center;
    padding: 2px 12px;
    border-left: 1px solid var(--line);
  }
  .legend > div:first-child {
    padding-left: 0;
    border-left: 0;
  }
  .legend dd {
    display: flex;
    align-items: center;
    gap: 0.55em;
    margin: 0;
  }
  .hero-mark {
    width: 10px;
    height: 2px;
    margin-left: 4px;
    background: var(--k);
  }
  .logline {
    grid-column: 1 / 10;
    margin: 8px 0 0;
    font-size: var(--t-l);
    line-height: 1.2;
    letter-spacing: -0.015em;
    max-width: 30ch;
    text-wrap: pretty;
  }

  .sheets {
    padding: 0 var(--gutter) clamp(64px, 9vw, 128px);
  }
  .sec-head {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    justify-content: space-between;
    gap: 12px 24px;
    padding-bottom: 18px;
    margin-bottom: 22px;
    border-bottom: 1px solid var(--line);
  }
  .sec-head p {
    margin: 0;
    max-width: 30rem;
  }
  .sec-title {
    font-size: var(--t-xl);
  }
  .sheets figure {
    margin: 0 0 var(--gutter);
  }
  .sheets img {
    display: block;
    width: 100%;
    height: auto;
    background: #000;
  }
  .sheets figcaption {
    padding-top: 10px;
  }


  .next {
    position: relative;
    display: block;
    height: clamp(320px, 56vw, 78svh);
    overflow: hidden;
    text-decoration: none;
    background: #000;
  }
  .next img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    opacity: 0.55;
    transition: opacity 0.6s, scale 1.2s cubic-bezier(0.16, 1, 0.3, 1);
  }
  .next:hover img,
  .next:focus-visible img {
    opacity: 0.8;
    scale: 1.04;
  }
  .next-copy {
    position: absolute;
    inset: auto var(--gutter) var(--gutter);
    display: grid;
    gap: 12px;
  }
  .next-title {
    font-size: var(--t-mega);
    transition: translate 0.7s cubic-bezier(0.16, 1, 0.3, 1);
  }
  .next:hover .next-title,
  .next:focus-visible .next-title {
    translate: 0.2em 0;
  }

  @media (max-width: 860px) {
    .player {
      padding: 0;
      position: sticky;
      top: calc(var(--header) + var(--safe-t));
      z-index: 5;
    }
    .controls {
      padding: 0 var(--gutter);
      background: var(--ground);
    }
    .scrub {
      margin: 0 calc(var(--gutter) * -1);
    }
    .time {
      display: none;
    }
    .drawer {
      left: 8px;
      right: 8px;
    }
    .chip {
      width: 84px;
    }
    .head {
      grid-template-columns: 1fr;
      padding-top: 28px;
    }
    .title,
    .legend,
    .logline {
      grid-column: 1;
    }
    .title {
      font-size: clamp(2.9rem, 15vw, 5rem);
    }
    .logline {
      font-size: 1.3rem;
    }
    .next-title {
      font-size: clamp(2.6rem, 13vw, 4.4rem);
    }
  }
</style>
