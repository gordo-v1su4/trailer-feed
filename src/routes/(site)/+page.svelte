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

  function srcOf(channel: Channel) {
    return gpuTest ? TEST_CLIP : channel.take?.artifact.media_url;
  }

  /**
   * Tile shapes, in grid cells (each cell is 16:9). Desktop runs six columns,
   * phones two; the cycle mixes big squares, wides, talls and small tiles and
   * the grid packs them densely.
   */
  const DESK = [
    [3, 3],
    [2, 1],
    [1, 1],
    [2, 2],
    [1, 1],
    [1, 1],
  ];
  const PHONE = [
    [2, 2],
    [1, 1],
    [1, 1],
    [1, 2],
    [1, 1],
    [1, 1],
  ];
  /** With a player open the rest step down (one medium, then small) so they wrap around it. */
  function shape(i: number, around = -1) {
    if (around >= 0 && !phone.matches) {
      const [c, r] = around === 0 ? [2, 2] : [1, 1];
      return `--c: ${c}; --r: ${r}; --pc: 1; --pr: 1;`;
    }
    const [c, r] = DESK[i % DESK.length];
    const [pc, pr] = PHONE[i % PHONE.length];
    // Every other group hangs its big tile on the right.
    const start = i % DESK.length === 0 && Math.floor(i / DESK.length) % 2 === 1 ? '4' : 'auto';
    return `--c: ${c}; --r: ${r}; --pc: ${pc}; --pr: ${pr}; --cs: ${start};`;
  }

  /** Open a tile where it stands: it grows from its own row and side, and the rest pack around it. */
  async function setOpen(id: string | null) {
    if (id === openId) return;
    const tiles = grid?.querySelectorAll<HTMLElement>('[data-flip-id]');
    const state = tiles && !reducedMotion() ? Flip.getState(tiles) : null;

    if (id && grid) {
      const tile = grid.querySelector<HTMLElement>(`[data-flip-id="${id}"]`);
      const styles = getComputedStyle(grid);
      const row = parseFloat(styles.gridAutoRows) || 100;
      const gap = parseFloat(styles.rowGap) || 10;
      const top = (tile?.offsetTop ?? 0) - grid.offsetTop;
      const left = (tile?.offsetLeft ?? 0) - grid.offsetLeft;
      const columns = phone.matches ? 2 : 6;
      const span = phone.matches ? 2 : 4;
      const colWidth = (grid.clientWidth - gap * (columns - 1)) / columns;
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
    if (state) Flip.from(state, { duration: 0.8, ease: 'expo.inOut', nested: true, scale: false });
    if (id) {
      const tile = grid?.querySelector<HTMLElement>(`[data-flip-id="${id}"]`);
      if (tile) {
        const rect = tile.getBoundingClientRect();
        if (rect.top < 64 || rect.bottom > innerHeight) {
          window.scrollTo({ top: rect.top + scrollY - 76, behavior: reducedMotion() ? 'auto' : 'smooth' });
        }
      }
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

  {#if !loaded}
    <div class="loading"><span class="loading-bars"><Bars /></span></div>
  {:else if !channels.length}
    <p class="empty muted">Nothing here yet.</p>
  {:else}
    <ul class="grid" bind:this={grid}>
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
              <span class="tile-no mono" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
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
    --cols: 6;
    container-type: inline-size;
    display: grid;
    grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
    grid-auto-rows: calc((100cqi - (var(--cols) - 1) * var(--gap)) / var(--cols) * 0.5625);
    grid-auto-flow: dense;
    gap: var(--gap);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .tile {
    position: relative;
    grid-column: var(--cs, auto) / span var(--c);
    grid-row: span var(--r);
    border-radius: 14px;
    overflow: hidden;
    background: #05060a;
    box-shadow: 0 16px 34px -18px rgba(0, 0, 0, 0.95);
  }
  .tile.open {
    grid-column: var(--col, 1) / span 4;
    grid-row: var(--row, auto) / span 4;
    z-index: 2;
    box-shadow: 0 30px 60px -24px rgba(0, 0, 0, 0.95);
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
  /* Selected edge: a hairline lit from the top left. */
  .tile::after {
    content: '';
    position: absolute;
    inset: 0;
    z-index: 3;
    border-radius: inherit;
    padding: 1px;
    background: linear-gradient(135deg, rgba(235, 238, 243, 0.75), rgba(235, 238, 243, 0.12) 35%, transparent 65%, rgba(235, 238, 243, 0.1));
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    opacity: 0.25;
    transition: opacity 0.4s;
    pointer-events: none;
  }
  .tile.active::after,
  .tile:focus-within::after {
    opacity: 1;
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
  .tile[style*='--c: 3'] .tile-title,
  .tile[style*='--c: 2; --r: 2'] .tile-title {
    font-size: clamp(1.5rem, 0.8rem + 1.8vw, 2.8rem);
  }
  .tile-btn:focus-visible {
    outline: none;
  }

  /* ---------- Phone: two columns, same packing ---------- */
  @media (max-width: 860px) {
    .grid {
      --cols: 2;
      --gap: 8px;
    }
    .tile {
      grid-column: span var(--pc);
      grid-row: span var(--pr);
      border-radius: 12px;
    }
    .tile.open {
      grid-column: 1 / span 2;
      grid-row: var(--row, auto) / span 2;
    }
    .tile-title {
      font-size: 1.05rem;
    }
    .tile[style*='--pc: 2; --pr: 2'] .tile-title {
      font-size: 1.8rem;
    }
    .tile-no {
      top: 7px;
      left: 7px;
      font-size: 9px;
    }
    .tile-meta {
      left: 9px;
      right: 9px;
      bottom: 7px;
    }
  }
</style>
