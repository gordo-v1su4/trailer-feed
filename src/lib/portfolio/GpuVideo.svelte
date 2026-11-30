<script lang="ts" module>
  /** Origins Review Room serves frames to with CORS (its destination grant). */
  const GPU_ORIGINS = new Set(['https://www.trailerfeed.video', 'https://trailerfeed.video']);

  function gpuEligible(src: string) {
    if (typeof navigator === 'undefined' || !('gpu' in navigator)) return false;
    try {
      const url = new URL(src, location.href);
      return url.origin === location.origin || GPU_ORIGINS.has(location.origin);
    } catch {
      return false;
    }
  }
</script>

<script lang="ts">
  import { attachVideoSurface, type Fit, type SurfaceHandle } from '$lib/webgpu/video-surface';

  /**
   * A video drawn through WebGPU (zero-copy texture_external) when the frames
   * may be read, otherwise a plain <video>. The <video> always does the
   * decoding; in GPU mode it sits invisible under the canvas.
   */
  let {
    src,
    poster,
    playing = true,
    muted = true,
    loop = true,
    fit = 'cover',
    dim = 1,
    vignette = 0,
    resolution = 1,
    preload = 'metadata',
    eager = false,
    video = $bindable(),
    gpu = $bindable(false),
  }: {
    src: string | undefined;
    poster?: string;
    playing?: boolean;
    muted?: boolean;
    loop?: boolean;
    fit?: Fit;
    dim?: number;
    vignette?: number;
    resolution?: number;
    preload?: 'none' | 'metadata' | 'auto';
    eager?: boolean;
    video?: HTMLVideoElement | null | undefined;
    gpu?: boolean;
  } = $props();

  let canvas = $state<HTMLCanvasElement | null>(null);
  let failed = $state(false);
  let ready = $state(false);
  /** The <video> has presented a real frame (not just loaded data). */
  let framed = $state(false);
  /** The GPU canvas has drawn its first frame. */
  let drawn = $state(false);
  let handle: SurfaceHandle | null = null;

  const wantGpu = $derived(!!src && !failed && gpuEligible(src));
  const gpuMode = $derived(wantGpu && gpu);
  /** The picture is only shown once a frame is really on screen; until then the poster stays. */
  const showMedia = $derived(playing && (gpuMode ? drawn : framed));

  $effect(() => {
    void src;
    ready = false;
    framed = false;
    drawn = false;
    handle?.rearm();
  });

  // Mark the first presented frame once playback starts.
  $effect(() => {
    const el = video;
    if (!el) return;
    let callback: number | undefined;
    const mark = () => (framed = true);
    const onPlaying = () => {
      if (typeof el.requestVideoFrameCallback === 'function') callback = el.requestVideoFrameCallback(mark);
      else if (el.currentTime > 0) mark();
    };
    const onTime = () => {
      if (el.currentTime > 0.05) mark();
    };
    el.addEventListener('playing', onPlaying);
    el.addEventListener('timeupdate', onTime);
    return () => {
      el.removeEventListener('playing', onPlaying);
      el.removeEventListener('timeupdate', onTime);
      if (callback !== undefined) el.cancelVideoFrameCallback(callback);
    };
  });

  // Attach the GPU surface to the current video element.
  $effect(() => {
    const el = video;
    const target = canvas;
    if (!wantGpu || !el || !target) return;
    let cancelled = false;
    drawn = false;
    void attachVideoSurface(
      target,
      el,
      { fit, dim, vignette, resolution },
      (error) => {
        console.warn('[webgpu] falling back to <video>:', error);
        gpu = false;
        failed = true;
      },
      () => (drawn = true),
    ).then((h) => {
      if (cancelled) return h?.detach();
      if (!h) {
        failed = true;
        return;
      }
      handle = h;
      gpu = true;
    });
    return () => {
      cancelled = true;
      handle?.detach();
      handle = null;
      gpu = false;
    };
  });

  $effect(() => {
    handle?.setLook({ fit, dim, vignette, resolution });
  });

  $effect(() => {
    handle?.setActive(playing);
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

<div class="gpu-video" data-mode={wantGpu && gpu ? 'webgpu' : 'video'} style={`--fit: ${fit}`}>
  {#if poster}<img class="poster" class:hidden={showMedia} src={poster} alt="" decoding="async" loading={eager ? 'eager' : 'lazy'} fetchpriority={eager ? 'high' : 'auto'} />{/if}
  {#if src}
    {#key wantGpu}
      <video
        bind:this={video}
        class:under={gpuMode}
        class:ready={gpuMode ? false : (playing && framed) || (!poster && ready)}
        {src}
        {muted}
        {loop}
        playsinline
        {preload}
        crossorigin={wantGpu ? 'anonymous' : undefined}
        onloadeddata={() => (ready = true)}
        onerror={(e) => {
          // An aborted load (the source just changed) is not a failure.
          const code = (e.currentTarget as HTMLVideoElement).error?.code;
          if (wantGpu && code !== MediaError.MEDIA_ERR_ABORTED) failed = true;
        }}
      ></video>
    {/key}
    {#if wantGpu}<canvas bind:this={canvas} class:ready={gpuMode && drawn && (playing || !poster)} aria-hidden="true"></canvas>{/if}
  {/if}
</div>

<style>
  .gpu-video {
    position: absolute;
    inset: 0;
    overflow: hidden;
    /* A soft placeholder while the poster loads, never a black hole. */
    background: linear-gradient(135deg, #17191e, #0d0e12 60%, #121419);
  }
  .poster,
  video,
  canvas {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: var(--fit);
  }
  .poster {
    transition: opacity 0.3s;
  }
  .poster.hidden {
    opacity: 0;
  }
  video {
    opacity: 0;
    transition: opacity 0.3s;
  }
  video.ready {
    opacity: 1;
  }
  /* GPU mode: the element still decodes, the canvas shows the frames. */
  video.under {
    opacity: 0 !important;
  }
  canvas {
    opacity: 0;
    transition: opacity 0.3s;
  }
  canvas.ready {
    opacity: 1;
  }
</style>
