// @ts-nocheck
// Dev-only Vite plugin: serves a local folder of named projects so the wall can
// be tried with many real videos (`/?local`). Same-origin files also exercise
// the WebGPU path, which Review Room media only allows on the live site.
// Folder: LOCAL_WALL_DIR, default E:\Higgsfield\Projects_By_Name\01_Named_Projects.
import fs from 'node:fs';
import path from 'node:path';

const DEFAULT_DIR = 'E:\\Higgsfield\\Projects_By_Name\\01_Named_Projects';
const MAX_PROJECTS = 48;
const MAX_TAKES = 5;

function guessKind(name) {
  if (/music video/i.test(name)) return 'music';
  if (/\bads?\b|commercial|old spice|spot/i.test(name)) return 'commercial';
  if (/test|location|academy|transfer|timelapse|installation|skyline|montage/i.test(name)) return 'idea';
  return 'trailer';
}

function manifest(root) {
  const folders = fs
    .readdirSync(root, { withFileTypes: true })
    .filter((d) => d.isDirectory())
    .map((d) => {
      const dir = path.join(root, d.name);
      const clips = fs
        .readdirSync(dir, { withFileTypes: true })
        .filter((f) => f.isFile() && /\.mp4$/i.test(f.name))
        .map((f) => ({ name: f.name, mtime: fs.statSync(path.join(dir, f.name)).mtimeMs }))
        .sort((a, b) => b.mtime - a.mtime);
      return { name: d.name, clips, newest: clips[0]?.mtime ?? 0 };
    })
    .filter((f) => f.clips.length)
    .sort((a, b) => b.newest - a.newest)
    .slice(0, MAX_PROJECTS);
  return folders.map((f) => ({
    title: f.name.replace(/\s*\([^)]*\)/g, '').trim(),
    kind: guessKind(f.name),
    created: new Date(f.newest).toISOString(),
    clips: f.clips.slice(0, MAX_TAKES).reverse().map((c) => `/local-wall/file/${encodeURIComponent(f.name)}/${encodeURIComponent(c.name)}`),
  }));
}

function sendFile(req, res, file) {
  const { size } = fs.statSync(file);
  const range = /bytes=(\d*)-(\d*)/.exec(req.headers.range ?? '');
  if (range) {
    const start = range[1] ? Number(range[1]) : 0;
    const end = range[2] ? Math.min(Number(range[2]), size - 1) : Math.min(start + 4 * 1024 * 1024, size - 1);
    res.writeHead(206, {
      'Content-Type': 'video/mp4',
      'Content-Length': end - start + 1,
      'Content-Range': `bytes ${start}-${end}/${size}`,
      'Accept-Ranges': 'bytes',
    });
    fs.createReadStream(file, { start, end }).pipe(res);
  } else {
    res.writeHead(200, { 'Content-Type': 'video/mp4', 'Content-Length': size, 'Accept-Ranges': 'bytes' });
    fs.createReadStream(file).pipe(res);
  }
}

/** @returns {import('vite').Plugin} */
export function localWall() {
  const root = process.env.LOCAL_WALL_DIR || DEFAULT_DIR;
  return {
    name: 'local-wall',
    // Ahead of SvelteKit, which would otherwise answer /local-wall/* with its 404 page.
    enforce: /** @type {const} */ ('pre'),
    apply: /** @type {const} */ ('serve'),
    configureServer(server) {
      server.middlewares.use('/local-wall', (req, res, next) => {
        if (!fs.existsSync(root)) return next();
        const url = decodeURIComponent((req.url ?? '').split('?')[0]);
        if (url === '/manifest.json') {
          res.setHeader('Content-Type', 'application/json');
          res.end(JSON.stringify(manifest(root)));
          return;
        }
        const match = /^\/file\/([^/]+)\/([^/]+\.mp4)$/i.exec(url);
        if (!match) return next();
        const file = path.join(root, match[1], match[2]);
        if (!file.startsWith(path.resolve(root)) || !fs.existsSync(file)) return next();
        sendFile(req, res, file);
      });
    },
  };
}
