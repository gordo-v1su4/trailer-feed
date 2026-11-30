<script lang="ts">
  import GpuVideo from './GpuVideo.svelte';
  import PlayerIcon from './PlayerIcon.svelte';
  import { crtOn, tune } from './motion';
  import { timecode, type Channel } from './site';

  /**
   * The open player for one channel: the picture, standard icon controls, a
   * frosted takes drawer, swipe or arrow keys to change take.
   */
  let {
    channel,
    onclose,
    overlay = false,
    video = $bindable(),
  }: { channel: Channel; onclose?: () => void; overlay?: boolean; video?: HTMLVideoElement | null } = $props();

  const takes = $derived(channel.project.takes);
  let pickedId = $state<string | null>(null);
  const take = $derived(takes.find((t) => t.id === pickedId) ?? channel.take);
  const index = $derived(takes.findIndex((t) => t.id === take?.id));

  let root = $state<HTMLElement | null>(null);
  let frame = $state<HTMLElement | null>(null);
  let chips = $state<HTMLElement | null>(null);
  let playing = $state(true);
  let muted = $state(false);
  let drawer = $state(false);
  let current = $state(0);
  let duration = $state(0);

  // Opening switches the set on.
  $effect(() => {
    if (frame) crtOn(frame);
  });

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

  function pick(id: string) {
    if (id === take?.id) return;
    pickedId = id;
    playing = true;
    tune(frame);
  }

  function step(direction: number) {
    if (takes.length < 2) return;
    pick(takes[(index + direction + takes.length) % takes.length].id);
  }

  // Keep the playing take centred in the drawer row (scrolls the row only).
  $effect(() => {
    void take?.id;
    const row = chips;
    const chip = row?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!row || !chip) return;
    row.scrollTo({ left: chip.offsetLeft - row.clientWidth / 2 + chip.clientWidth / 2, behavior: 'smooth' });
  });

  function seek(event: Event) {
    if (video) video.currentTime = Number((event.currentTarget as HTMLInputElement).value);
  }

  function fullscreen() {
    const el = video as (HTMLVideoElement & { webkitEnterFullscreen?: () => void }) | null;
    if (root?.requestFullscreen) void root.requestFullscreen().catch(() => el?.webkitEnterFullscreen?.());
    else el?.webkitEnterFullscreen?.();
  }

  let swipe: { x: number; y: number } | null = null;
  function swipeEnd(event: PointerEvent) {
    if (!swipe) return;
    const dx = event.clientX - swipe.x;
    const dy = event.clientY - swipe.y;
    swipe = null;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.4) step(dx < 0 ? 1 : -1);
    else if (Math.abs(dx) < 8 && Math.abs(dy) < 8) playing = !playing;
  }

  function onKey(event: KeyboardEvent) {
    if ((event.target as HTMLElement).closest('input, textarea, select')) return;
    if (event.key === 'Escape') {
      if (drawer) drawer = false;
      else onclose?.();
    } else if (event.key === 'ArrowRight') step(1);
    else if (event.key === 'ArrowLeft') step(-1);
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="player" class:overlay class:paused={!playing} bind:this={root} data-kind={channel.kind}>
  <div
    class="frame"
    bind:this={frame}
    role="group"
    aria-label={`${channel.project.title}. Swipe left or right for another take.`}
    onpointerdown={(e) => (swipe = { x: e.clientX, y: e.clientY })}
    onpointerup={swipeEnd}
    onpointercancel={() => (swipe = null)}
  >
    <GpuVideo src={take?.artifact.media_url} poster={take?.artifact.thumbnail_url || channel.poster} {playing} {muted} fit="cover" bind:video />
    <div class="noise" data-noise aria-hidden="true"></div>
    <div class="roll" data-roll aria-hidden="true"></div>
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
        <span class="time mono">{timecode(current)} / {timecode(duration)}</span>
      </div>
      <div class="title-line">
        <span class="t">{channel.project.title}</span>
      </div>
      <div class="group">
        {#if takes.length > 1}
          <button type="button" class="takes-toggle" aria-expanded={drawer} onclick={() => (drawer = !drawer)}>
            <span class="code">{take?.code}<span class="of">/{takes.length}</span></span><PlayerIcon name="chevron" size={12} />
          </button>
        {/if}
        <button type="button" class="ib" aria-pressed={!muted} onclick={() => (muted = !muted)} aria-label={muted ? 'Turn sound on' : 'Mute'}><PlayerIcon name={muted ? 'muted' : 'sound'} /></button>
        <button type="button" class="ib" onclick={fullscreen} aria-label="Full screen"><PlayerIcon name="fullscreen" /></button>
        {#if onclose}<button type="button" class="ib" onclick={onclose} aria-label="Close player"><PlayerIcon name="close" /></button>{/if}
      </div>
    </div>
  </div>

  {#if takes.length > 1}
    <div class="drawer" class:open={drawer} role="region" aria-label="Takes" inert={!drawer}>
      <ol class="chips" bind:this={chips}>
        {#each takes as t (t.id)}
          <li>
            <button type="button" class="chip" aria-pressed={t.id === take?.id} aria-label={`Play take ${t.code}${t.id === channel.take?.id ? ', hero take' : ''}`} onclick={() => pick(t.id)}>
              {#if t.artifact.thumbnail_url}<img src={t.artifact.thumbnail_url} alt="" loading="lazy" decoding="async" />{/if}
              <span class="chip-code mono">{t.code}</span>
            </button>
          </li>
        {/each}
      </ol>
    </div>
  {/if}
</div>

<style>
  .player {
    position: relative;
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    width: 100%;
    height: 100%;
    background: #000;
  }
  .player:fullscreen {
    background: #000;
  }
  .frame {
    position: relative;
    overflow: hidden;
    touch-action: pan-y;
    user-select: none;
    -webkit-user-select: none;
  }
  .noise {
    position: absolute;
    inset: 0;
    opacity: 0;
    background: repeating-linear-gradient(0deg, rgba(255, 255, 255, 0.12) 0 1px, transparent 1px 3px);
    mix-blend-mode: screen;
    pointer-events: none;
  }
  .roll {
    position: absolute;
    left: 0;
    right: 0;
    top: 0;
    height: 16%;
    opacity: 0;
    background: linear-gradient(180deg, transparent, rgba(226, 229, 234, 0.4) 45%, rgba(226, 229, 234, 0.65) 50%, transparent);
    mix-blend-mode: overlay;
    pointer-events: none;
  }
  .controls {
    display: grid;
    padding: 0 10px 4px;
    background: linear-gradient(180deg, rgba(10, 11, 13, 0.9), #0a0b0d);
  }
  .scrub {
    display: flex;
  }
  .scrub input {
    width: 100%;
    height: 20px;
    margin: 0;
    background: transparent;
    appearance: none;
    -webkit-appearance: none;
    cursor: pointer;
  }
  /* Played portion fades in from the start and is solid at the playhead. */
  .scrub input::-webkit-slider-runnable-track {
    height: 3px;
    border-radius: 1px;
    background:
      linear-gradient(90deg, transparent 0, rgba(214, 218, 225, 0.9) var(--pct), transparent var(--pct)),
      repeating-linear-gradient(90deg, rgba(201, 204, 210, 0.22) 0 1px, transparent 1px 10%),
      rgba(201, 204, 210, 0.1);
  }
  .scrub input::-moz-range-track {
    height: 3px;
    background: rgba(201, 204, 210, 0.12);
  }
  .scrub input::-moz-range-progress {
    height: 3px;
    background: linear-gradient(90deg, transparent, rgba(214, 218, 225, 0.9));
  }
  .scrub input::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 4px;
    height: 14px;
    margin-top: -5.5px;
    border: 0;
    border-radius: 0;
    background: #d6dae1;
  }
  .scrub input::-moz-range-thumb {
    width: 4px;
    height: 14px;
    border: 0;
    border-radius: 0;
    background: #d6dae1;
  }
  .bar {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 12px;
    min-height: 40px;
  }
  .group {
    display: flex;
    align-items: center;
    gap: 2px;
  }
  .title-line {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    min-width: 0;
    font-size: var(--t-s);
  }
  .title-line .t {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-weight: 600;
    color: #d6dae1;
  }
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
    color: #e1e4e9;
    background: rgba(201, 204, 210, 0.08);
  }
  .ib.main {
    color: #e1e4e9;
  }
  .time {
    margin-left: 8px;
    color: var(--muted);
    white-space: nowrap;
  }
  .takes-toggle {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    height: 28px;
    margin-right: 4px;
    padding: 0 6px 0 9px;
    white-space: nowrap;
    flex: none;
    border: 1px solid rgba(201, 204, 210, 0.14);
    border-radius: 4px;
    background: rgba(201, 204, 210, 0.04);
    color: #d6dae1;
    font: 500 11px / 1 var(--f-mono);
    font-variant-numeric: tabular-nums;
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
  .takes-toggle[aria-expanded='true'] {
    border-color: rgba(201, 204, 210, 0.3);
    background: rgba(201, 204, 210, 0.08);
  }
  /* Takes drawer: frosted, mostly transparent, rises over the picture. */
  .drawer {
    position: absolute;
    left: 10px;
    right: 10px;
    bottom: calc(100% - var(--frame-bottom, 0px));
    bottom: 72px;
    z-index: 3;
    padding: 10px;
    border-radius: 8px;
    background: rgba(14, 15, 18, 0.5);
    backdrop-filter: blur(18px) saturate(1.3);
    -webkit-backdrop-filter: blur(18px) saturate(1.3);
    box-shadow: 0 24px 48px -16px rgba(0, 0, 0, 0.85);
    clip-path: inset(100% 0 0 0 round 8px);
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
  .chips {
    display: flex;
    gap: 8px;
    margin: 0;
    padding: 2px;
    list-style: none;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .chips li {
    flex: none;
  }
  .chip {
    position: relative;
    display: block;
    width: 112px;
    aspect-ratio: 16 / 9;
    padding: 0;
    border: 0;
    border-radius: 4px;
    overflow: hidden;
    background: #000;
    cursor: pointer;
    transition: translate 0.4s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.4s;
  }
  .chip img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    opacity: 0.5;
    transition: opacity 0.3s;
  }
  .chip:hover img {
    opacity: 0.85;
  }
  .chip[aria-pressed='true'] {
    translate: 0 -1px;
    box-shadow: 0 8px 18px -6px rgba(0, 0, 0, 0.9);
  }
  .chip[aria-pressed='true'] img {
    opacity: 1;
  }
  .chip::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: inherit;
    padding: 1px;
    background: linear-gradient(135deg, rgba(235, 238, 243, 0.9), rgba(235, 238, 243, 0.2) 35%, transparent 65%, rgba(235, 238, 243, 0.15));
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    opacity: 0;
    transition: opacity 0.3s;
    pointer-events: none;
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
    background: rgba(0, 0, 0, 0.65);
    color: #d6dae1;
  }

  /* Overlay: the picture fills the tile; controls float over its foot and
     fade out while the pointer is away. */
  .player.overlay {
    grid-template-rows: minmax(0, 1fr);
  }
  .player.overlay .controls {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 2;
    padding-top: 28px;
    background: linear-gradient(0deg, rgba(6, 7, 10, 0.9), rgba(6, 7, 10, 0.55) 55%, transparent);
    transition: opacity 0.35s;
  }
  @media (hover: hover) and (pointer: fine) {
    .player.overlay:not(:hover):not(:focus-within):not(.paused) .controls {
      opacity: 0;
    }
  }
  .player.overlay .drawer {
    bottom: 76px;
  }

  @media (max-width: 860px) {
    .controls {
      padding: 0 6px 2px;
    }
    .bar {
      gap: 4px;
    }
    .ib {
      width: 32px;
      height: 34px;
    }
    .title-line {
      display: none;
    }
    .bar {
      grid-template-columns: auto minmax(0, 1fr) auto;
    }
    .time {
      display: none;
    }
    .title-line {
      justify-content: start;
    }
    .chip {
      width: 88px;
    }
  }
</style>
