/** Server-side renders of the 3D configurator: one headless Chromium shared by all requests, warm /render pages reused
 *  between jobs (textures stay loaded), a bounded queue, and a disk cache keyed by the job, so a view is drawn once.
 *
 *  Needs Chromium for playwright-core on the server: `npx playwright install chromium` (or RENDER_CHROMIUM=<path>).
 *  Without a GPU it renders on the CPU (SwiftShader): a few seconds a frame, fine for cached stills.
 *  Env: RENDER_ORIGIN (default http://127.0.0.1:$PORT), RENDER_CACHE_DIR, RENDER_CONCURRENCY (1), RENDER_GPU=1, RENDER_NO_SANDBOX=1. */
import { createHash } from 'node:crypto';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { Browser, Page } from 'playwright-core';
import { canonical, type RenderJob } from './job';

const VERSION = 'r1';   // bump when the engine's look changes: old cached images stop matching
const ORIGIN = process.env.RENDER_ORIGIN || `http://127.0.0.1:${process.env.PORT || 3000}`;
export const CACHE_DIR = process.env.RENDER_CACHE_DIR || path.join(process.cwd(), '.render-cache');
const SLOTS = Math.max(1, Math.min(4, Number(process.env.RENDER_CONCURRENCY) || 1));
const MAX_QUEUE = 6, MAX_FILES = 600, TIMEOUT = 90_000;

export class Busy extends Error {}

let buildId = '';
async function build() {
  if (!buildId) buildId = await fs.readFile(path.join(process.cwd(), process.env.NEXT_DIST || '.next', 'BUILD_ID'), 'utf8').then((s) => s.trim()).catch(() => 'dev');
  return buildId;
}
/** Cache file name of a job: same design + view on the same build → same image. */
export async function keyOf(job: RenderJob) {
  return createHash('sha256').update(`${VERSION}|${await build()}|${canonical(job)}`).digest('hex').slice(0, 40);
}
export const fileOf = (key: string) => path.join(CACHE_DIR, `${key}.png`);

let browser: Promise<Browser> | null = null;
function launch() {
  browser ??= import('playwright-core').then(({ chromium }) => chromium.launch({
    executablePath: process.env.RENDER_CHROMIUM || undefined,
    args: [
      ...(process.env.RENDER_GPU === '1' ? ['--enable-gpu', '--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']),
      ...(process.env.RENDER_NO_SANDBOX === '1' ? ['--no-sandbox'] : []),
    ],
  })).then((b) => { b.on('disconnected', () => { browser = null; pages.length = 0; }); return b; })
    .catch((e) => { browser = null; throw e; });
  return browser;
}

const pages: Page[] = [];
async function page(): Promise<Page> {
  const free = pages.pop(); if (free && !free.isClosed()) return free;
  const b = await launch(), p = await b.newPage({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
  await p.goto(`${ORIGIN}/render`, { waitUntil: 'load', timeout: TIMEOUT });
  await p.waitForFunction(() => typeof window.__bmgRender === 'function', null, { timeout: TIMEOUT });
  return p;
}

let running = 0;
const waiting: (() => void)[] = [];
async function slot<T>(fn: () => Promise<T>): Promise<T> {
  if (running >= SLOTS) { if (waiting.length >= MAX_QUEUE) throw new Busy('queue full'); await new Promise<void>((r) => waiting.push(r)); }
  running++;
  try { return await fn(); } finally { running--; waiting.shift()?.(); }
}

const inflight = new Map<string, Promise<string>>();
/** Renders the job (or reuses the cached image) and returns its cache key. Equal concurrent jobs share one render. */
export async function render(job: RenderJob): Promise<string> {
  const key = await keyOf(job), file = fileOf(key);
  if (await fs.stat(file).then(() => true, () => false)) return key;
  const running = inflight.get(key); if (running) return running;
  const p = slot(async () => {
    const pg = await page();
    let ok = false;
    try {
      await pg.setViewportSize({ width: job.w, height: job.h });
      let timer: ReturnType<typeof setTimeout> | undefined;
      const url = await Promise.race([pg.evaluate((j) => window.__bmgRender!(j), job),
        new Promise<never>((_, no) => { timer = setTimeout(() => no(new Error('render timeout')), TIMEOUT); })]).finally(() => clearTimeout(timer));
      if (typeof url !== 'string' || !url.startsWith('data:image/png;base64,')) throw new Error('no image');
      await fs.mkdir(CACHE_DIR, { recursive: true });
      const tmp = `${file}.${process.pid}.tmp`;
      await fs.writeFile(tmp, Buffer.from(url.slice(22), 'base64')); await fs.rename(tmp, file);
      ok = true;
      void prune();
      return key;
    } finally { if (ok) pages.push(pg); else void pg.close().catch(() => {}); }
  }).finally(() => inflight.delete(key));
  inflight.set(key, p);
  return p;
}

let pruning = false;
/** Keeps the cache to the newest MAX_FILES images. */
async function prune() {
  if (pruning) return; pruning = true;
  try {
    const names = (await fs.readdir(CACHE_DIR)).filter((f) => f.endsWith('.png'));
    if (names.length <= MAX_FILES) return;
    const st = await Promise.all(names.map(async (f) => ({ f, t: (await fs.stat(path.join(CACHE_DIR, f))).mtimeMs })));
    st.sort((a, b) => a.t - b.t);
    await Promise.all(st.slice(0, names.length - MAX_FILES).map(({ f }) => fs.unlink(path.join(CACHE_DIR, f)).catch(() => {})));
  } finally { pruning = false; }
}

/** Per-client budget of fresh renders (cache hits are free): 12 per 10 minutes. */
const spent = new Map<string, number[]>();
export function allow(client: string, now = Date.now()) {
  const win = 10 * 60_000, list = (spent.get(client) || []).filter((t) => now - t < win);
  if (list.length >= 12) { spent.set(client, list); return false; }
  list.push(now); spent.set(client, list);
  if (spent.size > 5000) for (const [k, v] of spent) if (!v.some((t) => now - t < win)) spent.delete(k);
  return true;
}
