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
  import { channelsOf, site, type Channel } from '$lib/portfolio/site';
  import { studio } from '$lib/ui/studio.svelte';
  import { mediaQuery } from '$lib/viewport.svelte';

  gsap.registerPlugin(Flip);

  const hover = mediaQuery('(hover: hover) and (pointer: fine)');
  const phone = mediaQuery('(max-width: 860px)');
  /** Dev only: `?gputest` plays a same-origin file so the WebGPU path can be checked locally. */
  const gpuTest = import.meta.env.DEV && page.url.searchParams.has('gputest');
  const TEST_CLIP = '/data/comparisons/2026-07-pink-room-two-part-teaser-001/media/sora-2-001.mp4';

  /** Dev only: `?local` fills the wall from a local folder of named projects (scripts/local-wall.js). */
  const localMode = import.meta.env.DEV && page.url.searchParams.has('local');
  let localChannels = $state<Channel[] | null>(null);
  $effect(() => {
    if (!localMode) return;
    void fetch('/local-wall/manifest.json')
      .then((r) => r.json())
      .then((list: { title: string; kind: Channel['kind']; created: string; clips: string[] }[]) => {
        localChannels = list.map((item, i) => {
          const runId = `local-${i}`;
          const takes = item.clips.map((url, n) => ({
            id: `${runId}-${n}`,
            runId,
            code: `v${n + 1}`,
            number: n + 1,
            model: '',
            createdAt: item.created,
            artifact: { media_url: url, thumbnail_url: undefined },
          }));
          return {
            number: i + 1,
            code: String(i + 1).padStart(2, '0'),
            kind: item.kind,
            project: { runId, title: item.title, takes, created: item.created },
            take: takes.at(-1),
            poster: undefined,
            logline: '',
          } as unknown as Channel;
        });
      });
  });
  const loaded = $derived(localMode ? !!localChannels : studio.loaded);

  const filter = $derived(page.url.searchParams.get('on'));
  const channels = $derived(
    (localMode ? (localChannels ?? []) : channelsOf(studio.projects).reverse()).filter((c) => !filter || c.kind === filter),
  );

  let activeId = $state<string | null>(null);
  let openId = $state<string | null>(null);
  let openAt = $state<{ row: number; col: number } | null>(null);
  let openVideo = $state<HTMLVideoElement | null>(null);
  const tileVideos = $state<Record<string, HTMLVideoElement | null>>({});
  let grid = $state<HTMLElement | null>(null);

  const others = $derived(channels.filter((c) => c.project.runId !== openId));
  const active = $derived(channels.find((c) => c.project.runId === (openId ?? activeId)) ?? channels[0]);
  const ambientVideo = $derived(openId ? openVideo : activeId ? (tileVideos[activeId] ?? null) : null);

  /** Playhead of the previewing tile, for its thin progress line. */
  let progress = $state(0);
  $effect(() => {
    const video = activeId && !openId ? tileVideos[activeId] : null;
    progress = 0;
    if (!video) return;
    const update = () => (progress = video.duration ? video.currentTime / video.duration : 0);
    video.addEventListener('timeupdate', update);
    return () => video.removeEventListener('timeupdate', update);
  });

  function srcOf(channel: Channel) {
    return gpuTest ? TEST_CLIP : channel.take?.artifact.media_url;
  }

  /**
   * Tile shapes, in grid cells (each cell is 16:9). Desktop runs six columns,
   * phones two; the cycle mixes big squares, wides, talls and small tiles and
   * the grid packs them densely.
   */
  /**
   * Every tile is 16:9: shapes are 1x1, 2x2 or 3x3 cells of a 16:9 grid.
   * Full blocks of seven fill six columns by three rows exactly (one 3x3,
   * one 2x2, five 1x1); a short wall uses four columns (two 2x2, then 1x1).
   * Phones: one 2x2 then two 1x1, repeating.
   */
  const BLOCK = [3, 2, 1, 1, 1, 1, 1];
  const SHORT = [2, 2, 1, 1, 1, 1];
  const cols = $derived(channels.length < 7 ? 4 : 6);
  function cells(i: number) {
    if (channels.length < 7) return SHORT[i] ?? 1;
    const full = Math.floor(channels.length / 7) * 7;
    return i < full ? BLOCK[i % 7] : 1;
  }
  /** With a player open the rest step down (one medium, then small) so they wrap around it. */
  function shape(i: number, around = -1) {
    const p = i % 3 === 0 ? 2 : 1;
    if (around >= 0 && !phone.matches) {
      const n = around === 0 && cols === 6 ? 2 : 1;
      return `--n: ${n}; --p: 1;`;
    }
    const n = cells(i);
    // Every other block hangs its big tile on the right.
    const start = n === 3 && Math.floor(i / 7) % 2 === 1 ? '4' : 'auto';
    return `--n: ${n}; --p: ${p}; --cs: ${start};`;
  }

  /** Open a tile where it stands: it grows from its own row and side, and the rest pack around it. */
  async function setOpen(id: string | null) {
    if (id === openId) return;
    const tiles = grid?.querySelectorAll<HTMLElement>('[data-flip-id]');
    const state = tiles && !reducedMotion() ? Flip.getState(tiles) : null;

    if (id && grid) {
      const tile = grid.querySelector<HTMLElement>(`[data-flip-id="${id}"]`);
      const styles = getComputedStyle(grid);
      const gap = parseFloat(styles.columnGap) || 10;
      const top = (tile?.offsetTop ?? 0) - grid.offsetTop;
      const left = (tile?.offsetLeft ?? 0) - grid.offsetLeft;
      const columns = phone.matches ? 2 : cols;
      const span = phone.matches ? 2 : 4;
      const colWidth = (grid.clientWidth - gap * (columns - 1)) / columns;
      const row = colWidth * 0.5625;
      const startCol = Math.round(left / (colWidth + gap)) + 1;
      openAt = {
        row: Math.max(1, Math.round(top / (row + gap)) + 1),
        col: Math.min(startCol, columns - span + 1),
      };
    } else {
      openAt = null;
    }

    openId = id;
    if (id) activeId = id;
    await tick();
    renumber();
    if (state) Flip.from(state, { duration: 0.8, ease: 'expo.inOut', nested: true, scale: false });
    if (id) {
      // Snap the player to just under the header.
      const tile = grid?.querySelector<HTMLElement>(`[data-flip-id="${id}"]`);
      if (tile) {
        const top = tile.offsetTop + (tile.offsetParent as HTMLElement | null)!.getBoundingClientRect().top + scrollY;
        window.scrollTo({ top: top - 68, behavior: reducedMotion() ? 'auto' : 'smooth' });
      }
    }
  }

  /** Numbers follow what you see: left to right, top to bottom, after every reshuffle. */
  let order = $state<Record<string, number>>({});
  function renumber() {
    if (!grid) return;
    const tiles = [...grid.querySelectorAll<HTMLElement>('[data-flip-id]')];
    const placed = tiles.map((t) => ({ id: t.dataset.flipId!, top: t.offsetTop, left: t.offsetLeft }));
    placed.sort((a, b) => a.top - b.top || a.left - b.left);
    order = Object.fromEntries(placed.map((t, n) => [t.id, n + 1]));
  }
  $effect(() => {
    const el = grid;
    if (!el) return;
    void channels.length;
    void tick().then(renumber);
    const ro = new ResizeObserver(() => renumber());
    ro.observe(el);
    return () => ro.disconnect();
  });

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
      { rootMargin: '-42% 0px -42% 0px' },
    );
    grid.querySelectorAll('[data-flip-id]').forEach((tile) => io.observe(tile));
    return () => io.disconnect();
  });

  // A filter change closes the open player.
  $effect(() => {
    void filter;
    openId = null;
    openAt = null;
  });
</script>

<svelte:head>
  <title>Trailer Feed</title>
  <link rel="canonical" href={site.url + '/'} />
  <meta property="og:title" content="Trailer Feed" />
  <meta property="og:description" content={site.description} />
  {#if active?.poster}<meta property="og:image" content={active.poster} />{/if}
</svelte:head>

<Ambient video={ambientVideo} poster={active?.poster} />

<div class="wall">
  <h1 class="sr-only">Trailer Feed</h1>

  {#if loaded && channels.length}
    <!-- A slow crawl of what is on, like a broadcast ticker. -->
    <div class="ticker" aria-hidden="true" style={`--secs: ${Math.max(30, channels.length * 5)}s`}>
      <div class="ticker-track">
        {#each [0, 1] as copy (copy)}
          <span class="ticker-run">
            {#each channels as c (c.project.runId)}
              <span class="ticker-item">{c.project.title}</span>
            {/each}
          </span>
        {/each}
      </div>
    </div>
  {/if}

  {#if !loaded}
    <div class="loading"><span class="loading-bars"><Bars /></span></div>
  {:else if !channels.length}
    <p class="empty muted">Nothing here yet.</p>
  {:else}
    <ul class="grid" class:has-open={!!openId} bind:this={grid} style={`--cols: ${cols}`}>
      {#each channels as channel, i (channel.project.runId)}
        {@const id = channel.project.runId}
        {@const isOpen = openId === id}
        {@const isActive = activeId === id && !openId}
        {@const around = openId && !isOpen ? others.indexOf(channel) : -1}
        <li
          class="tile"
          class:open={isOpen}
          class:active={isActive}
          data-flip-id={id}
          data-kind={channel.kind}
          style={shape(i, around) + (isOpen && openAt ? `--row: ${openAt.row}; --col: ${openAt.col};` : '')}
        >
          {#if isOpen}
            <Player {channel} overlay onclose={() => setOpen(null)} bind:video={openVideo} />
          {:else}
            <button
              type="button"
              class="tile-btn"
              onclick={() => setOpen(id)}
              onpointerenter={(e) => e.pointerType === 'mouse' && (activeId = id)}
              onpointerleave={(e) => e.pointerType === 'mouse' && activeId === id && (activeId = null)}
              onfocus={() => (activeId = id)}
            >
              <GpuVideo eager={i === 0} src={srcOf(channel)} preload={hover.matches ? 'auto' : 'metadata'} poster={channel.poster} playing={isActive} vignette={0.3} bind:video={tileVideos[id]} />
              <span class="tile-shade" aria-hidden="true"></span>
              <span class="tile-no mono" aria-hidden="true">{String(order[id] ?? i + 1).padStart(2, '0')}</span>
              {#if isActive}<span class="tile-progress" style={`--p: ${progress}`} aria-hidden="true"></span>{/if}
              <span class="tile-meta">
                <span class="tile-title display">{channel.project.title}</span>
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
    max-width: 1680px;
    margin: 0 auto;
    padding: calc(var(--header) + var(--safe-t) + 10px) var(--gutter) clamp(40px, 6vw, 80px);
  }
  .ticker {
    position: relative;
    overflow: hidden;
    margin: 0 calc(var(--gutter) * -1) 10px;
    padding: 6px 0;
    border-block: 1px solid rgba(201, 204, 210, 0.07);
    -webkit-mask-image: linear-gradient(90deg, transparent, #000 8%, #000 92%, transparent);
    mask-image: linear-gradient(90deg, transparent, #000 8%, #000 92%, transparent);
  }
  .ticker-track {
    display: flex;
    width: max-content;
    animation: crawl var(--secs) linear infinite;
  }
  .ticker-run {
    display: flex;
    flex: none;
  }
  .ticker-item {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 0 22px;
    font: 500 10.5px / 1.6 var(--f-mono);
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
    white-space: nowrap;
  }
  @keyframes crawl {
    to {
      transform: translateX(-50%);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .ticker-track {
      animation: none;
    }
  }
  /* Playhead line: fades in from the start, solid at the head. */
  .tile-progress {
    position: absolute;
    left: 0;
    bottom: 0;
    z-index: 2;
    height: 2px;
    width: calc(var(--p) * 100%);
    background: linear-gradient(90deg, transparent, rgba(226, 229, 234, 0.95));
    pointer-events: none;
  }
  .loading {
    display: grid;
    place-items: center;
    min-height: 60vh;
  }
  .loading-bars {
    display: flex;
    width: 120px;
    height: 48px;
    border-radius: 6px;
    overflow: hidden;
    opacity: 0.85;
  }
  .empty {
    min-height: 40vh;
  }

  /* ---------- The wall: six 16:9 columns, packed densely ---------- */
  .grid {
    --gap: 10px;
    container-type: inline-size;
    display: grid;
    grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
    /* One 16:9 cell; shapes span whole squares of cells, so every tile stays 16:9. */
    grid-auto-rows: calc((100cqi - (var(--cols) - 1) * var(--gap)) / var(--cols) * 0.5625);
    grid-auto-flow: dense;
    gap: var(--gap);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .tile {
    position: relative;
    grid-column: var(--cs, auto) / span var(--n);
    grid-row: span var(--n);
    border-radius: 10px;
    overflow: hidden;
    background: #05060a;
  }
  .tile.open {
    grid-column: var(--col, 1) / span 4;
    grid-row: var(--row, auto) / span 4;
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

  .tile-shade {
    position: absolute;
    inset: 0;
    background: linear-gradient(0deg, rgba(6, 7, 10, 0.82) 0%, rgba(6, 7, 10, 0.15) 42%, transparent 62%);
    transition: opacity 0.5s;
  }
  .tile.active .tile-shade {
    opacity: 0.55;
  }
  .tile-no {
    position: absolute;
    top: 10px;
    left: 10px;
    padding: 2px 6px;
    border-radius: 5px;
    background: rgba(6, 7, 10, 0.55);
    backdrop-filter: blur(6px);
    -webkit-backdrop-filter: blur(6px);
    color: #c9ccd2;
    font-size: 10px;
  }
  .tile-meta {
    position: absolute;
    left: 12px;
    right: 12px;
    bottom: 10px;
    display: grid;
    gap: 3px;
    transition: translate 0.6s cubic-bezier(0.16, 1, 0.3, 1);
  }

  .tile-title {
    font-size: clamp(1.1rem, 0.7rem + 0.9vw, 1.7rem);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .tile[style*='--n: 3'] .tile-title,
  .tile[style*='--n: 2'] .tile-title {
    font-size: clamp(1.5rem, 0.8rem + 1.8vw, 2.8rem);
  }
  .tile-btn:focus-visible {
    outline: none;
  }

  /* ---------- Phone: two columns, same packing ---------- */
  @media (max-width: 860px) {
    .grid {
      --cols: 2 !important;
      --gap: 8px;
    }
    .tile {
      grid-column: span var(--p);
      grid-row: span var(--p);
      border-radius: 8px;
    }
    .tile.open {
      grid-column: 1 / span 2;
      grid-row: span 2;
    }
    .tile-title {
      font-size: 1.05rem;
    }
    .tile[style*='--p: 2'] .tile-title {
      font-size: 1.8rem;
    }
    .tile-no {
      top: 6px;
      left: 6px;
      padding: 1px 4px;
      border-radius: 4px;
      font-size: 8px;
    }
    .tile-meta {
      left: 9px;
      right: 9px;
      bottom: 7px;
    }
  }
</style>
