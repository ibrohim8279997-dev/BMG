/* Snow: a 3D volume of flakes around the camera (wrapped, so it never runs out) and a 2D foreground layer of big,
 * out-of-focus flakes in front of everything. Both are pure functions of time; `slow` stretches time for slow motion. */
import * as THREE from 'three';
import { rng, clamp } from './util.js';
import { snowflakeTexture } from './world.js';

export function buildSnow(n = 9000) {
  const r = rng(77), pos = new Float32Array(n * 3), seed = [];
  for (let i = 0; i < n; i++) seed.push({ x: r(), y: r(), z: r(), s: .5 + r(), ph: r() * 6.28, v: .7 + r() * .6 });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const mat = new THREE.PointsMaterial({ map: snowflakeTexture(64), color: 0xeaf2ff, size: .09, transparent: true, depthWrite: false, opacity: .9, sizeAttenuation: true });
  const p = new THREE.Points(g, mat); p.frustumCulled = false; p.userData = { seed, box: 26 }; p.userData.vz = 'Снег';
  return p;
}
/** wt = world time of the snow (slow motion runs it slower), cam = camera, scale = metres per box, density 0..1 */
export function updateSnow(p, wt, cam, scale, density, wind = 0) {
  const { seed } = p.userData, B = 26 * scale, a = p.geometry.attributes.position, n = seed.length, live = Math.floor(n * clamp(density));
  const cx = cam.position.x, cy = cam.position.y, cz = cam.position.z;
  for (let i = 0; i < n; i++) {
    if (i >= live) { a.setXYZ(i, 0, -1e5, 0); continue; }
    const q = seed[i], fall = wt * 1.1 * q.v * scale;
    const x = q.x * B + Math.sin(wt * .7 + q.ph) * .4 * scale + wind * wt * scale, y = q.y * B - fall, z = q.z * B + Math.cos(wt * .5 + q.ph) * .3 * scale;
    const wx = cx + (((x - cx) % B) + B * 1.5) % B - B / 2, wy = cy + (((y - cy) % B) + B * 1.5) % B - B / 2, wz = cz + (((z - cz) % B) + B * 1.5) % B - B / 2;
    a.setXYZ(i, wx, wy, wz);
  }
  a.needsUpdate = true; p.material.size = .09 * scale;
}

/* ---------- foreground flakes (2D canvas) ---------- */
const FL = (() => { const c = document.createElement('canvas'); const t = snowflakeTexture(256); c.width = c.height = 256; return t.image; })();
const R = rng(5); const BIG = Array.from({ length: 18 }, () => ({ x: R(), y: R(), s: 40 + R() * 140, v: .5 + R() * .8, rot: R() * 6.28, rv: (R() - .5) * .8, ph: R() * 6.28, blur: R() }));
export function drawForeground(ctx, wt, amount, warm = 0, toBlue = 0) {
  ctx.clearRect(0, 0, 1080, 1920); if (amount <= 0) return;
  BIG.forEach((f, i) => {
    const y = ((f.y * 2300 + wt * 160 * f.v) % 2300) - 190, x = f.x * 1080 + Math.sin(wt * .6 + f.ph) * 60;
    const blurPx = f.blur * 14, s = f.s;
    ctx.save(); ctx.globalAlpha = amount * (.35 + .5 * (1 - f.blur)); ctx.filter = `blur(${blurPx.toFixed(1)}px)${toBlue ? ` hue-rotate(0deg) saturate(${1 + toBlue * 4})` : ''}`;
    ctx.translate(x, y); ctx.rotate(f.rot + wt * f.rv); ctx.drawImage(FL, -s / 2, -s / 2, s, s);
    if (toBlue > 0) { ctx.globalCompositeOperation = 'source-atop'; ctx.fillStyle = `rgba(0,140,255,${toBlue})`; ctx.fillRect(-s / 2, -s / 2, s, s); }
    ctx.restore();
  });
}
