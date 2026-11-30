<script lang="ts">
  import { tick } from 'svelte';
  import { page } from '$app/state';
  import { gsap } from 'gsap';
  import { Flip } from 'gsap/Flip';
  import Ambient from '$lib/portfolio/Ambient.svelte';
  import Bars from '$lib/portfolio/Bars.svelte';
  import GpuVideo from '$lib/portfolio/GpuVideo.svelte';
  import Player from '$lib/portfolio/Player.svelte';
  import { reducedMotion } from '$lib/portfolio/motion';
  import { channelsOf, KINDS, kindLabel, site, type Channel } from '$lib/portfolio/site';
  import { plural, studio } from '$lib/ui/studio.svelte';
  import { mediaQuery } from '$lib/viewport.svelte';

  gsap.registerPlugin(Flip);

  const desktop = mediaQuery('(min-width: 861px)');
  const hover = mediaQuery('(hover: hover) and (pointer: fine)');
  /** Dev only: `?gputest` plays a same-origin file so the WebGPU path can be checked locally. */
  const gpuTest = import.meta.env.DEV && page.url.searchParams.has('gputest');
  const TEST_CLIP = '/data/comparisons/2026-07-pink-room-two-part-teaser-001/media/sora-2-001.mp4';

  const filter = $derived(page.url.searchParams.get('on'));
  const channels = $derived(
    channelsOf(studio.projects)
      .reverse()
      .filter((c) => !filter || c.kind === filter),
  );
  const heading = $derived(KINDS.find((k) => k.kind === filter)?.plural ?? 'All work');

  let activeId = $state<string | null>(null);
  let openId = $state<string | null>(null);
  let openVideo = $state<HTMLVideoElement | null>(null);
  const tileVideos = $state<Record<string, HTMLVideoElement | null>>({});
  let grid = $state<HTMLElement | null>(null);
  let openRows = $state(6);

  const active = $derived(channels.find((c) => c.project.runId === (openId ?? activeId)) ?? channels[0]);
  const ambientVideo = $derived(openId ? openVideo : activeId ? (tileVideos[activeId] ?? null) : null);

  function srcOf(channel: Channel) {
    return gpuTest ? TEST_CLIP : channel.take?.artifact.media_url;
  }

  /** Bento rhythm: a large tile then two small, mirrored on the next row. */
  function size(i: number) {
    const step = i % 6;
    if (step === 0) return 'lg';
    if (step === 3) return 'lg right';
    return 'sm';
  }

  // The open tile spans enough grid rows for a 16:9 picture plus its controls.
  $effect(() => {
    const el = grid;
    if (!el) return;
    const measure = () => {
      const styles = getComputedStyle(el);
      const row = parseFloat(styles.gridAutoRows) || 120;
      const gap = parseFloat(styles.rowGap) || 12;
      const height = (el.clientWidth * 9) / 16 + 64;
      openRows = Math.max(2, Math.round((height + gap) / (row + gap)));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  });

  async function setOpen(id: string | null) {
    if (id === openId) return;
    const tiles = grid?.querySelectorAll('[data-flip-id]');
    const state = tiles && !reducedMotion() ? Flip.getState(tiles) : null;
    openId = id;
    if (id) activeId = id;
    await tick();
    if (state) {
      Flip.from(state, { duration: 0.75, ease: 'expo.inOut', nested: true, scale: false });
    }
    if (id) {
      const tile = grid?.querySelector<HTMLElement>(`[data-flip-id="${id}"]`);
      const top = (tile?.getBoundingClientRect().top ?? 0) + window.scrollY - 72;
      window.scrollTo({ top, behavior: reducedMotion() ? 'auto' : 'smooth' });
    }
  }

  // Phones: the tile nearest the middle of the screen previews itself.
  $effect(() => {
    if (hover.matches || !grid) return;
    void channels.length;
    const io = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) activeId = (entry.target as HTMLElement).dataset.flipId ?? null;
        }
      },
      { rootMargin: '-40% 0px -40% 0px' },
    );
    grid.querySelectorAll('[data-flip-id]').forEach((tile) => io.observe(tile));
    return () => io.disconnect();
  });

  // A filter change closes the open player.
  $effect(() => {
    void filter;
    openId = null;
  });
</script>

<svelte:head>
  <title>Trailer Feed: AI-directed trailers, commercials and ideas</title>
  <link rel="canonical" href={site.url + '/'} />
  <meta property="og:title" content="Trailer Feed" />
  <meta property="og:description" content={site.description} />
  {#if active?.poster}<meta property="og:image" content={active.poster} />{/if}
</svelte:head>

<Ambient video={ambientVideo} poster={active?.poster} />

<div class="wall">
  <header class="intro">
    <h1 class="display">{heading}</h1>
    <p class="meta">
      {#if studio.loaded}{plural(channels.length, 'piece')}, {plural(channels.reduce((n, c) => n + c.project.takes.length, 0), 'take')}{:else}Tuning in{/if}
    </p>
  </header>

  {#if !studio.loaded}
    <div class="loading"><span class="loading-bars"><Bars /></span></div>
  {:else if !channels.length}
    <p class="empty muted">Nothing here yet.</p>
  {:else}
    <ul class="grid" class:has-open={!!openId} bind:this={grid} style={`--open-rows: ${openRows}`}>
      {#each channels as channel (channel.project.runId)}
        {@const id = channel.project.runId}
        {@const isOpen = openId === id}
        {@const isActive = activeId === id && !openId}
        <li class="tile {size(channels.indexOf(channel))}" class:open={isOpen} class:active={isActive} data-flip-id={id} data-kind={channel.kind}>
          {#if isOpen}
            <Player {channel} onclose={() => setOpen(null)} bind:video={openVideo} />
          {:else}
            <button
              type="button"
              class="tile-btn"
              aria-label={`Play ${channel.project.title}, ${kindLabel(channel.kind).toLowerCase()}`}
              onclick={() => setOpen(id)}
              onpointerenter={(e) => e.pointerType === 'mouse' && (activeId = id)}
              onpointerleave={(e) => e.pointerType === 'mouse' && activeId === id && (activeId = null)}
              onfocus={() => (activeId = id)}
            >
              <GpuVideo
                src={isActive ? srcOf(channel) : undefined}
                poster={channel.poster}
                playing={isActive}
                vignette={0.35}
                bind:video={tileVideos[id]}
              />
              <span class="tile-shade" aria-hidden="true"></span>
              <span class="tile-meta">
                <span class="tile-title display">{channel.project.title}</span>
                <span class="tile-sub meta"><span class="swatch"></span>{kindLabel(channel.kind)}<span class="dim">{plural(channel.project.takes.length, 'take')}</span></span>
              </span>
            </button>
          {/if}
        </li>
      {/each}
    </ul>
  {/if}
</div>

<style>
  .wall {
    position: relative;
    z-index: 1;
    padding: calc(var(--header) + var(--safe-t) + clamp(20px, 4vw, 56px)) var(--gutter) clamp(48px, 7vw, 96px);
    max-width: 1680px;
    margin: 0 auto;
  }
  .intro {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px 24px;
    margin-bottom: clamp(16px, 2.4vw, 28px);
  }
  .intro h1 {
    font-size: var(--t-xl);
  }
  .loading {
    display: grid;
    place-items: center;
    min-height: 40vh;
  }
  .loading-bars {
    display: flex;
    width: 120px;
    height: 48px;
    border-radius: 4px;
    overflow: hidden;
    opacity: 0.8;
  }
  .empty {
    min-height: 30vh;
  }

  /* ---------- The wall ---------- */
  .grid {
    --gap: 12px;
    display: grid;
    grid-template-columns: repeat(12, minmax(0, 1fr));
    grid-auto-rows: clamp(96px, 8.4vw, 148px);
    grid-auto-flow: dense;
    gap: var(--gap);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  /* With a player open, keep reading order so it opens where it was. */
  .grid.has-open {
    grid-auto-flow: row;
  }
  .grid.has-open .tile.lg.right {
    grid-column: span 7;
  }
  .tile {
    position: relative;
    grid-column: span 5;
    grid-row: span 2;
    border-radius: 8px;
    overflow: hidden;
    background: #000;
    box-shadow: 0 18px 40px -20px rgba(0, 0, 0, 0.9);
  }
  .tile.lg {
    grid-column: span 7;
    grid-row: span 4;
  }
  .tile.lg.right {
    grid-column: 6 / span 7;
  }
  .tile.open {
    grid-column: 1 / -1;
    grid-row: span var(--open-rows);
    z-index: 2;
  }
  .tile-btn {
    position: absolute;
    inset: 0;
    display: block;
    width: 100%;
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    text-align: left;
    cursor: pointer;
  }
  .tile-btn :global(.gpu-video) {
    transition: scale 0.9s cubic-bezier(0.16, 1, 0.3, 1);
  }
  .tile.active .tile-btn :global(.gpu-video) {
    scale: 1.03;
  }
  .tile-shade {
    position: absolute;
    inset: 0;
    background: linear-gradient(0deg, rgba(10, 11, 13, 0.82) 0%, rgba(10, 11, 13, 0.2) 38%, transparent 60%);
    transition: opacity 0.5s;
  }
  .tile.active .tile-shade {
    opacity: 0.45;
  }
  /* Selected edge: a hairline lit from the top left. */
  .tile::after {
    content: '';
    position: absolute;
    inset: 0;
    z-index: 3;
    border-radius: inherit;
    padding: 1px;
    background: linear-gradient(135deg, rgba(235, 238, 243, 0.7), rgba(235, 238, 243, 0.12) 35%, transparent 65%, rgba(235, 238, 243, 0.1));
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    opacity: 0;
    transition: opacity 0.4s;
    pointer-events: none;
  }
  .tile.active::after,
  .tile:focus-within::after {
    opacity: 1;
  }
  .tile-meta {
    position: absolute;
    left: clamp(12px, 1.4vw, 20px);
    right: clamp(12px, 1.4vw, 20px);
    bottom: clamp(10px, 1.2vw, 18px);
    display: grid;
    gap: 6px;
    transition: translate 0.6s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.4s;
  }
  .tile.active .tile-meta {
    translate: 0 4px;
    opacity: 0.85;
  }
  .tile-title {
    font-size: clamp(1.3rem, 0.8rem + 1.2vw, 2.1rem);
  }
  .tile.lg .tile-title {
    font-size: clamp(1.8rem, 1rem + 2.2vw, 3.4rem);
  }
  .tile-sub {
    display: flex;
    align-items: center;
    gap: 8px;
    color: #b9bdc5;
  }
  .tile-sub .dim {
    color: var(--muted);
  }
  .tile-btn:focus-visible {
    outline: none;
  }

  /* ---------- Phone ---------- */
  @media (max-width: 860px) {
    .grid {
      grid-template-columns: minmax(0, 1fr);
      grid-auto-rows: auto;
      grid-auto-flow: row;
      gap: 10px;
    }
    .tile,
    .tile.lg,
    .tile.lg.right {
      grid-column: 1;
      grid-row: auto;
      aspect-ratio: 16 / 9;
    }
    .tile.open {
      grid-column: 1;
      grid-row: auto;
      aspect-ratio: auto;
      height: calc((100vw - var(--gutter) * 2) * 9 / 16 + 64px);
      margin-inline: calc(var(--gutter) * -1);
      height: calc(100vw * 9 / 16 + 64px);
      border-radius: 0;
    }
    .tile-title,
    .tile.lg .tile-title {
      font-size: 1.5rem;
    }
  }
</style>
