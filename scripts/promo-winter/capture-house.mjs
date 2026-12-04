// Renders stills of the project's own 3D house (the /render page of the Next app, same engine as the calculator).
// Usage: node capture-house.mjs <outDir> [origin=http://127.0.0.1:3100] ; shots are defined in SHOTS below.
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
const require = createRequire(import.meta.url); const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');
const out = path.resolve(process.argv[2] || 'house'), origin = process.argv[3] || 'http://127.0.0.1:3100';
fs.mkdirSync(out, { recursive: true });
// 160 m² over 2 floors: an 11.5 x 7 m footprint, shop default materials
const design = { length: 11.5, width: 7, floors: 2, floorHeight: 2.8, roofType: 'gable', roofPitch: 30, wall: 'lamb', wallColor: '#f1ede4', roofMat: 'metal', roofColor: '#3a3d42', trimColor: '#f3f0ea', doorColor: '#3b2a20', frameColor: '#3c4146', frameMat: 'pvc',
  extras: { chimney: true, porch: true, garage: false, balcony: false, solar: false, pool: false, fence: process.env.FENCE !== '0', trees: true, shutters: false }, season: process.env.SEASON || 'summer', ground: 'lawn', time: +(process.env.HOUSE_TIME || 17), style: 'modern', floorMat: 'oak_herring', tileMat: 'tile_white', paint: '#ecebe7', basement: false, basementHeight: 2.5 };
const looks = { foundation: { id: 'monolith', set: 'concrete', color: '#ffffff' }, slab: { id: 'oak_herring', set: 'oak_herring', color: '#ffffff' }, walls: { id: 'lamb', set: 'lamb', color: design.wallColor },
  open: { id: 'pvc', color: design.frameColor, rough: .45, metal: 0 }, frame: { id: 'timber', set: 'oak', color: '#f0d6ac' }, elec: { id: 'vvg', color: '#e8731c', rough: .6 },
  rafters: { id: 'pine', set: 'oak', color: '#f3dcb4' }, cover: { id: 'metal', set: 'metal', color: design.roofColor } };
// name: [mode, level, az, pol, zoom]
const SHOTS = JSON.parse(process.env.SHOTS || 'null') || {};
const W = +process.env.W || 1080, H = +process.env.H || 1920;
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'] });
const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
page.on('pageerror', e => console.error('PAGE ERROR', e.message));
await page.goto(origin + '/render', { waitUntil: 'load', timeout: 120000 });
await page.waitForFunction(() => typeof window.__bmgRender === 'function', null, { timeout: 120000 });
for (const [name, [mode, level, az, pol, zoom]] of Object.entries(SHOTS)) {
  const file = path.join(out, name + '.png'); if (fs.existsSync(file)) continue; const t0 = Date.now();
  const url = await page.evaluate(j => window.__bmgRender(j), { design, roof: 'gable', looks, view: { mode, level, az, pol, zoom }, w: W, h: H });
  fs.writeFileSync(file, Buffer.from(url.slice(22), 'base64')); console.log(name, ((Date.now() - t0) / 1000).toFixed(1) + 's');
}
await browser.close();
