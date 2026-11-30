<script lang="ts">
  import { attachVideoSurface, type SurfaceHandle } from '$lib/webgpu/video-surface';

  /**
   * The room's light: a fixed backdrop washed in whatever is playing. The
   * playing tile's own <video> is drawn through WebGPU at a tiny resolution and
   * blurred, so the wall glows with the picture without decoding it twice.
   * Without WebGPU (or for frames it may not read) the poster carries the glow.
   */
  let { video, poster }: { video: HTMLVideoElement | null; poster: string | undefined } = $props();

  let canvas = $state<HTMLCanvasElement | null>(null);
  let live = $state(false);
  let layers = $state<{ id: number; src: string }[]>([]);
  let next = 0;

  // Cross-fade posters: keep the last two so the old glow fades under the new.
  $effect(() => {
    if (!poster || layers.at(-1)?.src === poster) return;
    layers = [...layers.slice(-1), { id: next++, src: poster }];
  });

  $effect(() => {
    const el = video;
    const target = canvas;
    live = false;
    if (!el || !target || !el.crossOrigin) return;
    let handle: SurfaceHandle | null = null;
    let cancelled = false;
    void attachVideoSurface(target, el, { fit: 'cover', dim: 0.62, vignette: 0.5, resolution: 0.06 }, () => (live = false)).then((h) => {
      if (cancelled) return h?.detach();
      handle = h;
      live = !!h;
    });
    return () => {
      cancelled = true;
      handle?.detach();
      live = false;
    };
  });
</script>

<div class="ambient" aria-hidden="true">
  {#each layers as layer (layer.id)}
    <img src={layer.src} alt="" class="glow" />
  {/each}
  <canvas bind:this={canvas} class:live></canvas>
  <div class="shade"></div>
</div>

<style>
  .ambient {
    position: fixed;
    inset: 0;
    z-index: 0;
    overflow: hidden;
    background: #0a0b0d;
    pointer-events: none;
  }
  .glow,
  canvas {
    position: absolute;
    inset: -12%;
    width: 124%;
    height: 124%;
    object-fit: cover;
    filter: blur(48px) saturate(1.25);
  }
  .glow {
    opacity: 0.42;
    animation: rise 1.2s cubic-bezier(0.16, 1, 0.3, 1) both;
  }
  @keyframes rise {
    from {
      opacity: 0;
    }
  }
  canvas {
    opacity: 0;
    transition: opacity 0.8s;
  }
  canvas.live {
    opacity: 0.75;
  }
  .shade {
    position: absolute;
    inset: 0;
    background:
      radial-gradient(ellipse at 50% 30%, transparent 0%, rgba(10, 11, 13, 0.55) 70%),
      linear-gradient(180deg, rgba(10, 11, 13, 0.35), rgba(10, 11, 13, 0.85));
  }
  @media (prefers-reduced-motion: reduce) {
    .glow {
      animation: none;
    }
  }
</style>
