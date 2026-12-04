// Renders the BMG promo: node render.mjs [outDir] [fps] [startFrame] [endFrame]
// Frames are captured with headless Chromium (WebGL/SwiftShader) and encoded by ffmpeg (see build.sh).
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { createRequire } from 'node:module';
const here = path.dirname(fileURLToPath(import.meta.url));
const out = path.resolve(process.argv[2] || path.join(here, "frames"));
const FPS_ = +process.argv[3] || 30, A = +process.argv[4] || 0, B = +process.argv[5] || FPS_ * 30;
const WORKERS = +process.env.WORKERS || 4;
const require = createRequire(import.meta.url);
const threeDir = process.env.THREE_DIR || path.join(here, 'three');
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.jpg': 'image/jpeg', '.json': 'application/json', '.png': 'image/png' };
const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]); const f = u.startsWith('/three/') ? path.join(threeDir, u.slice(7)) : path.join(here, u === '/' ? 'index.html' : u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); } else { r.writeHead(200, { 'content-type': mime[path.extname(f)] || 'application/octet-stream' }); r.end(d); } }); });
await new Promise(r => srv.listen(0, r)); const url = `http://127.0.0.1:${srv.address().port}/`;
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'] });
let next = A, done = 0; const t0 = Date.now();
async function worker() {
  const page = await (await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 })).newPage();
  page.on('pageerror', e => console.error('PAGE ERROR', e.message)); page.on('console', m => m.type() === 'error' && console.error('console:', m.text()));
  await page.goto(url); await page.waitForFunction('window.__ready === true', null, { timeout: 60000 }); await page.evaluate(() => document.fonts.ready);
  while (true) { const f = next++; if (f >= B) break; await page.evaluate(t => window.seek(t), f / FPS_);
    await page.screenshot({ path: path.join(out, `f${String(f).padStart(5, '0')}.png`), type: 'png' });
    if (++done % 30 === 0) console.log(`${done}/${B - A} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s`); }
}
await Promise.all(Array.from({ length: WORKERS }, worker)); await browser.close(); srv.close(); console.log('done');
