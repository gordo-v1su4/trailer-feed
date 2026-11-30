<script lang="ts">
  import type { Snippet } from 'svelte';
  import Bars from './Bars.svelte';
  import { tune } from './motion';
  import type { Kind } from './site';

  /**
   * The picture. Nothing is printed over the video; channel and take details
   * live outside the frame. A scrim is added only when copy sits on top.
   */
  let {
    src,
    poster,
    label,
    kind,
    playing = true,
    muted = true,
    loop = true,
    eager = false,
    scrim = false,
    video = $bindable(null),
    children,
  }: {
    src: string | undefined;
    poster: string | undefined;
    label: string;
    kind: Kind;
    playing?: boolean;
    muted?: boolean;
    loop?: boolean;
    eager?: boolean;
    scrim?: boolean;
    video?: HTMLVideoElement | null;
    children?: Snippet;
  } = $props();

  let screen = $state<HTMLElement | null>(null);
  let ready = $state(false);
  let failed = $state(false);
  let shown: string | undefined;

  // Swap the signal in place and tune to it; the first signal tunes too.
  $effect(() => {
    const url = src;
    const el = video;
    if (!el || !url || url === shown) return;
    shown = url;
    ready = false;
    failed = false;
    el.src = url;
    el.load();
    tune(screen);
  });

  $effect(() => {
    const el = video;
    if (!el || !src) return;
    const sync = () => {
      if (playing && !document.hidden) void el.play().catch(() => {});
      else el.pause();
    };
    sync();
    document.addEventListener('visibilitychange', sync);
    return () => document.removeEventListener('visibilitychange', sync);
  });
</script>

<div class="screen" bind:this={screen} data-kind={kind}>
  <div class="picture" data-picture>
    {#if poster}
      <img class="poster" class:hidden={ready && !failed} src={poster} alt="" loading={eager ? 'eager' : 'lazy'} fetchpriority={eager ? 'high' : 'auto'} decoding="async" />
    {:else}
      <div class="testcard"><Bars /></div>
    {/if}
    {#if src}
      <video
        bind:this={video}
        class:ready
        {muted}
        {loop}
        playsinline
        preload="metadata"
        aria-label={label}
        onloadeddata={() => (ready = true)}
        onerror={() => (failed = true)}
      ></video>
    {/if}
  </div>
  <div class="noise" data-noise aria-hidden="true"></div>
  <div class="roll" data-roll aria-hidden="true"></div>
  {#if scrim}<div class="scrim" aria-hidden="true"></div>{/if}

  {#if children}
    <div class="slot">{@render children()}</div>
  {/if}
</div>

<style>
  .screen {
    position: relative;
    width: 100%;
    height: 100%;
    overflow: hidden;
    background: #000;
    isolation: isolate;
  }
  .picture {
    position: absolute;
    inset: 0;
    transform-origin: 50% 50%;
  }
  .picture img,
  .picture video,
  .testcard {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .testcard {
    display: flex;
    opacity: 0.6;
  }
  .poster.hidden {
    opacity: 0;
  }
  video {
    opacity: 0;
  }
  video.ready {
    opacity: 1;
  }
  .noise {
    position: absolute;
    inset: 0;
    opacity: 0;
    background:
      repeating-linear-gradient(0deg, rgba(255, 255, 255, 0.14) 0 1px, transparent 1px 3px),
      repeating-linear-gradient(90deg, rgba(0, 0, 0, 0.5) 0 2px, transparent 2px 5px);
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
    background: linear-gradient(180deg, transparent, rgba(242, 236, 222, 0.45) 45%, rgba(242, 236, 222, 0.7) 50%, transparent);
    mix-blend-mode: overlay;
    pointer-events: none;
  }
  .scrim {
    position: absolute;
    inset: 0;
    background: linear-gradient(0deg, rgba(8, 8, 10, 0.86) 0%, rgba(8, 8, 10, 0.4) 32%, transparent 58%);
    pointer-events: none;
  }
  .slot {
    position: absolute;
    inset: auto 0 0 0;
  }
</style>
