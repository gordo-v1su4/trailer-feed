<script lang="ts">
  import GpuVideo from './GpuVideo.svelte';
  import PlayerIcon from './PlayerIcon.svelte';
  import { crtOn, tune } from './motion';
  import { timecode, type Channel } from './site';

  /**
   * The open player for one channel. While the chrome is awake (pointer
   * moving, a tap, or paused) every take drops in as a preview strip along the
   * top and the controls rise along the bottom; a segmented meter shows which
   * take is playing. Swipe or arrow keys also change take.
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
  // Chrome (takes strip + controls) starts hidden: just the picture. A moving
  // mouse or a tap on the picture brings it in; it sleeps again after a moment,
  // and picking a take sends it away at once.
  let awake = $state(false);
  let holding = $state(false);
  let sleepTimer: ReturnType<typeof setTimeout> | undefined;
  function wake() {
    awake = true;
    clearTimeout(sleepTimer);
    sleepTimer = setTimeout(() => (awake = false), 3000);
  }
  function sleep() {
    clearTimeout(sleepTimer);
    awake = false;
    holding = false;
    quietUntil = performance.now() + 900;
  }
  /** Only real mouse movement wakes the chrome; a still cursor (or the moment after a pick) does not. */
  let quietUntil = 0;
  let lastPointer: { x: number; y: number } | null = null;
  function onMove(event: PointerEvent) {
    if (event.pointerType !== 'mouse') return;
    const moved = !lastPointer || Math.hypot(event.clientX - lastPointer.x, event.clientY - lastPointer.y) > 6;
    lastPointer = { x: event.clientX, y: event.clientY };
    if (moved && performance.now() > quietUntil) wake();
  }
  $effect(() => () => clearTimeout(sleepTimer));
  const chrome = $derived(awake || holding);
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
    sleep();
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
    else if (Math.abs(dx) < 8 && Math.abs(dy) < 8) {
      // Mouse: a click plays or pauses. Touch: a tap shows or hides the chrome.
      if (event.pointerType === 'mouse') playing = !playing;
      else if (chrome) sleep();
      else wake();
    }
  }

  function onKey(event: KeyboardEvent) {
    if ((event.target as HTMLElement).closest('input, textarea, select')) return;
    if (event.key === 'Escape') onclose?.();
    else if (event.key === 'ArrowRight') step(1);
    else if (event.key === 'ArrowLeft') step(-1);
  }
</script>

<svelte:window onkeydown={onKey} />

<div
  class="player"
  class:overlay
  class:awake={chrome}
  bind:this={root}
  data-kind={channel.kind}
  role="group"
  aria-label={channel.project.title}
  onpointermove={onMove}
  onfocusin={(e) => (e.target as HTMLElement).closest('.controls, .takes') && wake()}
>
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

  {#if takes.length > 1}
    <!-- Every take, dropped in from the top while the chrome is awake. -->
    <div class="takes" role="region" aria-label="Takes" onpointerenter={(e) => e.pointerType === 'mouse' && (holding = true)} onpointerleave={() => (holding = false)}>
      <ol class="chips" bind:this={chips}>
        {#each takes as t, n (t.id)}
          <li>
            <button type="button" class="chip" aria-pressed={t.id === take?.id} aria-label={`Take ${n + 1} of ${takes.length}`} tabindex={chrome ? 0 : -1} onclick={() => pick(t.id)}>
              {#if t.artifact.thumbnail_url}
                <img src={t.artifact.thumbnail_url} alt="" loading="lazy" decoding="async" />
              {:else if t.artifact.media_url}
                <video src={`${t.artifact.media_url}#t=0.8`} preload="metadata" muted playsinline tabindex="-1"></video>
              {/if}
              <span class="chip-no mono">{n + 1}</span>
            </button>
          </li>
        {/each}
      </ol>
    </div>
  {/if}

  <div class="controls" role="group" aria-label="Player controls" onpointerenter={(e) => e.pointerType === 'mouse' && (holding = true)} onpointerleave={() => (holding = false)}>
    <label class="scrub">
      <span class="sr-only">Seek</span>
      <input type="range" min="0" max={duration || 0} step="0.1" value={current} oninput={seek} disabled={!duration} style={`--pct: ${duration ? (current / duration) * 100 : 0}%`} />
    </label>
    <div class="bar">
      <div class="group">
        <button type="button" class="ib main" onclick={() => (playing = !playing)} aria-label={playing ? 'Pause' : 'Play'}><PlayerIcon name={playing ? 'pause' : 'play'} size={20} /></button>
        {#if takes.length > 1}
          <button type="button" class="ib" onclick={() => step(-1)} aria-label="Previous take"><PlayerIcon name="prev" /></button>
          <!-- Take meter: one bar per take, the playing one lit. -->
          <div class="meter" role="group" aria-label={`Take ${index + 1} of ${takes.length}`}>
            {#each takes as t, n (t.id)}
              <button type="button" class="seg" class:on={t.id === take?.id} aria-label={`Take ${n + 1}`} aria-pressed={t.id === take?.id} onclick={() => pick(t.id)}><span></span></button>
            {/each}
          </div>
          <button type="button" class="ib" onclick={() => step(1)} aria-label="Next take"><PlayerIcon name="next" /></button>
        {/if}
        <span class="time mono">{timecode(current)} / {timecode(duration)}</span>
      </div>
      <div class="group">
        <button type="button" class="ib" aria-pressed={!muted} onclick={() => (muted = !muted)} aria-label={muted ? 'Turn sound on' : 'Mute'}><PlayerIcon name={muted ? 'muted' : 'sound'} /></button>
        <button type="button" class="ib" onclick={fullscreen} aria-label="Full screen"><PlayerIcon name="fullscreen" /></button>
        {#if onclose}<button type="button" class="ib" onclick={onclose} aria-label="Close player"><PlayerIcon name="close" /></button>{/if}
      </div>
    </div>
  </div>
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
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    min-height: 40px;
  }
  .group {
    display: flex;
    align-items: center;
    gap: 2px;
    min-width: 0;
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
    margin-left: 10px;
    color: var(--muted);
    white-space: nowrap;
  }

  /* Take meter: thin bars, the playing take lit. */
  .meter {
    display: flex;
    align-items: center;
    gap: 3px;
    padding: 0 2px;
  }
  .seg {
    display: grid;
    place-items: center;
    width: 14px;
    height: 28px;
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
  }
  .seg span {
    width: 12px;
    height: 3px;
    border-radius: 1px;
    background: rgba(201, 204, 210, 0.25);
    transition: background-color 0.3s, height 0.3s;
  }
  .seg:hover span {
    background: rgba(201, 204, 210, 0.55);
  }
  .seg.on span {
    height: 4px;
    background: #e2e5ea;
  }

  /* Takes: a strip of previews that drops in from the top. */
  .takes {
    position: absolute;
    left: 0;
    right: 0;
    top: 0;
    z-index: 3;
    padding: 10px 10px 22px;
    background: linear-gradient(180deg, rgba(6, 7, 10, 0.85), rgba(6, 7, 10, 0.45) 70%, transparent);
    transform: translateY(-100%);
    opacity: 0;
    /* Leaving is quick (a pick should clear the picture at once); arriving eases in. */
    transition: transform 0.2s cubic-bezier(0.5, 0, 1, 1), opacity 0.15s;
  }
  .chips {
    display: flex;
    gap: 8px;
    margin: 0;
    padding: 0;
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
    border-radius: 5px;
    overflow: hidden;
    background: #000;
    cursor: pointer;
  }
  .chip img,
  .chip video {
    width: 100%;
    height: 100%;
    object-fit: cover;
    opacity: 0.5;
    transition: opacity 0.3s;
    pointer-events: none;
  }
  .chip:hover img,
  .chip:hover video {
    opacity: 0.85;
  }
  .chip[aria-pressed='true'] img,
  .chip[aria-pressed='true'] video {
    opacity: 1;
  }
  /* The playing take: a thin line along its foot, fading in from the left. */
  .chip::after {
    content: '';
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 2px;
    background: linear-gradient(90deg, transparent, #e2e5ea);
    opacity: 0;
    transition: opacity 0.3s;
  }
  .chip[aria-pressed='true']::after {
    opacity: 1;
  }
  .chip-no {
    position: absolute;
    left: 5px;
    top: 4px;
    padding: 1px 4px;
    border-radius: 3px;
    background: rgba(0, 0, 0, 0.6);
    color: #d6dae1;
    font-size: 9px;
  }

  /* Overlay: the picture fills the tile; chrome floats over it and sleeps. */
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
    opacity: 0;
    transform: translateY(12px);
    transition: opacity 0.35s, transform 0.5s cubic-bezier(0.16, 1, 0.3, 1);
  }
  .player.awake .takes {
    transform: none;
    opacity: 1;
    transition: transform 0.45s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.25s;
  }
  .player.overlay.awake .controls {
    opacity: 1;
    transform: none;
  }
  .player:not(.overlay) .takes {
    transform: none;
    opacity: 1;
  }

  @media (max-width: 860px) {
    .controls {
      padding: 0 6px 2px;
    }
    .ib {
      width: 32px;
      height: 34px;
    }
    .time {
      display: none;
    }
    .chip {
      width: 76px;
    }
    .takes {
      padding: 8px 8px 18px;
    }
  }
</style>
