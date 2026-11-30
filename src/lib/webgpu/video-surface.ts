/// <reference types="@webgpu/types" />
/**
 * Plays <video> elements through WebGPU: each frame is imported zero-copy as a
 * texture_external and drawn onto the surface's own canvas with object-fit,
 * a vignette and a dim, all on one shared device and one clock (GSAP's ticker).
 * A surface only redraws when its video presents a new frame or its look
 * changes. Any failure (no WebGPU, a cross-origin frame, device loss that
 * cannot recover) calls `onfail`, and the caller shows the plain <video>.
 */
import { gsap } from 'gsap';
import { getSharedDevice, observeFrames, onSharedDeviceLost, preferredFormat } from './shared-device';

const WGSL = /* wgsl */ `
struct Look {
  scale: vec2f,
  offset: vec2f,
  dim: f32,
  vignette: f32,
  pad: vec2f,
};
@group(0) @binding(0) var<uniform> look: Look;
@group(0) @binding(1) var frame: texture_external;
@group(0) @binding(2) var samp: sampler;

struct VertexOut {
  @builtin(position) position: vec4f,
  @location(0) uv: vec2f,
};

@vertex fn vs(@builtin(vertex_index) index: u32) -> VertexOut {
  var points = array<vec2f, 3>(vec2f(-1.0, -3.0), vec2f(-1.0, 1.0), vec2f(3.0, 1.0));
  let p = points[index];
  var out: VertexOut;
  out.position = vec4f(p, 0.0, 1.0);
  out.uv = vec2f((p.x + 1.0) * 0.5, (1.0 - p.y) * 0.5);
  return out;
}

@fragment fn fs(input: VertexOut) -> @location(0) vec4f {
  let uv = input.uv * look.scale + look.offset;
  let color = textureSampleBaseClampToEdge(frame, samp, clamp(uv, vec2f(0.0), vec2f(1.0))).rgb;
  let inside = step(0.0, uv.x) * step(uv.x, 1.0) * step(0.0, uv.y) * step(uv.y, 1.0);
  let edge = distance(input.uv, vec2f(0.5));
  let shade = (1.0 - look.vignette * smoothstep(0.32, 0.86, edge)) * look.dim;
  return vec4f(color * shade * inside, 1.0);
}
`;

export type Fit = 'cover' | 'contain';

export interface SurfaceLook {
  fit: Fit;
  /** 0..1 brightness multiplier. */
  dim: number;
  /** 0..1 strength of the edge falloff. */
  vignette: number;
  /** Render resolution relative to CSS pixels x DPR (the ambient wash uses a tiny one). */
  resolution: number;
}

interface Surface {
  canvas: HTMLCanvasElement;
  video: HTMLVideoElement;
  look: SurfaceLook;
  active: boolean;
  onfail: (error: unknown) => void;
  onfirstdraw?: () => void;
  firstDrawn: boolean;
  context: GPUCanvasContext | null;
  uniform: GPUBuffer | null;
  frames: ReturnType<typeof observeFrames>;
  drawn: string;
  cssWidth: number;
  cssHeight: number;
  resize: ResizeObserver;
}

const surfaces = new Set<Surface>();
let device: GPUDevice | null = null;
let pipeline: GPURenderPipeline | null = null;
let sampler: GPUSampler | null = null;
let format: GPUTextureFormat = 'bgra8unorm';
let ready: Promise<boolean> | null = null;
let ticking = false;

function init() {
  ready ??= (async () => {
    device = await getSharedDevice();
    if (!device) return false;
    format = preferredFormat();
    const module = device.createShaderModule({ code: WGSL });
    pipeline = device.createRenderPipeline({
      layout: 'auto',
      vertex: { module, entryPoint: 'vs' },
      fragment: { module, entryPoint: 'fs', targets: [{ format }] },
      primitive: { topology: 'triangle-list' },
    });
    sampler = device.createSampler({ magFilter: 'linear', minFilter: 'linear' });
    return true;
  })().catch((error) => {
    console.warn('[webgpu] video surfaces unavailable:', error);
    return false;
  });
  return ready;
}

onSharedDeviceLost(() => {
  device = null;
  pipeline = null;
  sampler = null;
  ready = null;
  for (const surface of surfaces) {
    surface.context = null;
    surface.uniform = null;
    surface.drawn = '';
  }
  void init().then((ok) => {
    if (!ok) for (const surface of [...surfaces]) fail(surface, new Error('WebGPU device lost'));
  });
});

function fail(surface: Surface, error: unknown) {
  detach(surface);
  surface.onfail(error);
}

function detach(surface: Surface) {
  surfaces.delete(surface);
  surface.frames.dispose();
  surface.resize.disconnect();
  surface.context?.unconfigure();
  surface.uniform?.destroy();
  if (!surfaces.size && ticking) {
    gsap.ticker.remove(render);
    ticking = false;
  }
}

function fitTransform(fit: Fit, canvasAspect: number, videoAspect: number) {
  let sx = 1;
  let sy = 1;
  if (fit === 'cover') {
    if (videoAspect > canvasAspect) sx = canvasAspect / videoAspect;
    else sy = videoAspect / canvasAspect;
  } else if (videoAspect > canvasAspect) {
    sy = videoAspect / canvasAspect;
  } else {
    sx = canvasAspect / videoAspect;
  }
  return [sx, sy, (1 - sx) / 2, (1 - sy) / 2];
}

function draw(surface: Surface) {
  if (!device || !pipeline || !sampler) return;
  const { canvas, video, look } = surface;
  if (video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA || !video.videoWidth) return;

  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const width = Math.max(2, Math.min(1920, Math.round(surface.cssWidth * dpr * look.resolution)));
  const height = Math.max(2, Math.min(1080, Math.round(surface.cssHeight * dpr * look.resolution)));
  const lookKey = `${width}x${height}:${look.fit}:${look.dim.toFixed(3)}:${look.vignette}`;
  const key = `${surface.frames.revision()}|${lookKey}`;
  if (key === surface.drawn) return;

  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  if (!surface.context) {
    const context = canvas.getContext('webgpu');
    if (!context) throw new Error('No WebGPU canvas context');
    context.configure({ device, format, alphaMode: 'opaque' });
    surface.context = context;
  }
  surface.uniform ??= device.createBuffer({ size: 32, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });

  const [sx, sy, ox, oy] = fitTransform(look.fit, width / height, video.videoWidth / video.videoHeight);
  device.queue.writeBuffer(surface.uniform, 0, new Float32Array([sx, sy, ox, oy, look.dim, look.vignette, 0, 0]));

  // An external texture expires with the task that imported it: bind and draw now.
  const external = device.importExternalTexture({ source: video });
  const bindGroup = device.createBindGroup({
    layout: pipeline.getBindGroupLayout(0),
    entries: [
      { binding: 0, resource: { buffer: surface.uniform } },
      { binding: 1, resource: external },
      { binding: 2, resource: sampler },
    ],
  });
  const encoder = device.createCommandEncoder();
  const pass = encoder.beginRenderPass({
    colorAttachments: [
      { view: surface.context.getCurrentTexture().createView(), loadOp: 'clear', storeOp: 'store', clearValue: { r: 0, g: 0, b: 0, a: 1 } },
    ],
  });
  pass.setPipeline(pipeline);
  pass.setBindGroup(0, bindGroup);
  pass.draw(3);
  pass.end();
  device.queue.submit([encoder.finish()]);
  surface.drawn = key;
  if (!surface.firstDrawn) {
    surface.firstDrawn = true;
    surface.onfirstdraw?.();
  }
}

function render() {
  for (const surface of surfaces) {
    if (!surface.active) continue;
    try {
      draw(surface);
    } catch (error) {
      fail(surface, error);
    }
  }
}

export interface SurfaceHandle {
  setLook(look: Partial<SurfaceLook>): void;
  /** A new source is loading: report the next drawn frame as a first frame again. */
  rearm(): void;
  setActive(active: boolean): void;
  detach(): void;
}

/** Start drawing `video` onto `canvas`. Resolves to null when WebGPU cannot be used. */
export async function attachVideoSurface(
  canvas: HTMLCanvasElement,
  video: HTMLVideoElement,
  look: SurfaceLook,
  onfail: (error: unknown) => void,
  onfirstdraw?: () => void,
): Promise<SurfaceHandle | null> {
  if (!(await init())) return null;
  const surface: Surface = {
    canvas,
    video,
    look: { ...look },
    active: true,
    onfail,
    onfirstdraw,
    firstDrawn: false,
    context: null,
    uniform: null,
    frames: observeFrames(video),
    drawn: '',
    cssWidth: canvas.clientWidth,
    cssHeight: canvas.clientHeight,
    resize: new ResizeObserver(([entry]) => {
      surface.cssWidth = entry.contentRect.width;
      surface.cssHeight = entry.contentRect.height;
    }),
  };
  surface.resize.observe(canvas);
  surfaces.add(surface);
  if (!ticking) {
    gsap.ticker.add(render);
    ticking = true;
  }
  return {
    setLook(next) {
      Object.assign(surface.look, next);
    },
    setActive(active) {
      surface.active = active;
    },
    rearm() {
      surface.firstDrawn = false;
      surface.drawn = '';
    },
    detach() {
      detach(surface);
    },
  };
}
