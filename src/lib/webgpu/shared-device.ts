/// <reference types="@webgpu/types" />
/**
 * One GPUDevice for the whole app, ported from Beatsmaxxer Pro
 * (svelte/src/lib/rendering/webgpu/SharedGpuDevice.ts).
 *
 * A device is not forever: the browser drops it under memory pressure, when a
 * phone backgrounds the tab, or on a driver reset. Owners subscribe to loss and
 * rebuild; `reason: 'destroyed'` is our own teardown and is never republished.
 */
let sharedDevicePromise: Promise<GPUDevice | null> | null = null;
let sharedContext: { gpu: GPU; adapter: GPUAdapter; device: GPUDevice } | null = null;
const lostListeners = new Set<(info: GPUDeviceLostInfo) => void>();

export function onSharedDeviceLost(listener: (info: GPUDeviceLostInfo) => void) {
  lostListeners.add(listener);
  return () => lostListeners.delete(listener);
}

export function gpuAvailable() {
  return typeof navigator !== 'undefined' && 'gpu' in navigator;
}

export async function getSharedDevice(): Promise<GPUDevice | null> {
  if (sharedDevicePromise) return sharedDevicePromise;
  sharedDevicePromise = (async () => {
    if (!gpuAvailable()) return null;
    const gpu = navigator.gpu;
    const adapter = await gpu.requestAdapter().catch(() => null);
    if (!adapter) return null;
    const device = await adapter.requestDevice().catch(() => null);
    if (!device) return null;
    sharedContext = { gpu, adapter, device };
    globalThis.addEventListener?.('pagehide', (event) => {
      if (!(event as PageTransitionEvent).persisted) device.destroy();
    });
    void device.lost.then((info) => {
      if (sharedContext?.device !== device) return;
      sharedDevicePromise = null;
      sharedContext = null;
      if (info.reason === 'destroyed') return;
      for (const listener of [...lostListeners]) {
        try {
          listener(info);
        } catch (err) {
          console.error('[webgpu] device-lost listener threw:', err);
        }
      }
    });
    return device;
  })();
  return sharedDevicePromise;
}

export function preferredFormat(): GPUTextureFormat {
  return sharedContext?.gpu.getPreferredCanvasFormat() ?? navigator.gpu?.getPreferredCanvasFormat() ?? 'bgra8unorm';
}

/**
 * Bump a revision each time the video presents a new frame, so a surface only
 * redraws when there is something new (Beatsmaxxer's observeFrames).
 */
export function observeFrames(video: HTMLVideoElement) {
  let revision = 0;
  let callback: number | undefined;
  let disposed = false;
  const hasCallbacks = typeof video.requestVideoFrameCallback === 'function';
  const dirty = () => {
    revision++;
  };
  const presented: VideoFrameRequestCallback = () => {
    if (disposed) return;
    dirty();
    callback = video.requestVideoFrameCallback(presented);
  };
  video.addEventListener('seeked', dirty);
  video.addEventListener('loadeddata', dirty);
  if (hasCallbacks) callback = video.requestVideoFrameCallback(presented);
  return {
    revision: () => (hasCallbacks ? revision : `${revision}:${video.currentTime}`),
    dispose() {
      disposed = true;
      if (callback !== undefined) video.cancelVideoFrameCallback(callback);
      video.removeEventListener('seeked', dirty);
      video.removeEventListener('loadeddata', dirty);
    },
  };
}
