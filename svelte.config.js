import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
const config = {
  preprocess: vitePreprocess(),
  kit: {
    adapter: adapter({
      pages: process.env.BUILD_DIR ?? 'public',
      assets: process.env.BUILD_DIR ?? 'public',
      fallback: 'index.html',
      precompress: false,
    }),
    // Static SPA — no SSR for this local tool.
    prerender: { entries: [] },
  },
};

export default config;