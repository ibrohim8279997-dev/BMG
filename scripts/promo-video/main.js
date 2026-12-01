import * as THREE from 'three';
import { clamp, prog, lerp, eo3, eo5, eob, eio, rng } from './util.js';
import { buildHouse, updateHouse, buildMaterial, setGroupOpacity, buildBasket, buildParticles, updateParticles } from './objects.js';
import { updateHP, platesReady } from './hp.js';
import { logoSvg, updateHead, updateSub, updateS2, updatePhone, updatePay } from './dom.js';
const $ = id => document.getElementById(id);
const W = 1080, H = 1920;

const renderer = new THREE.WebGLRenderer({ canvas: $('gl'), alpha: true, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false); renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.15;
const scene = new THREE.Scene();
const cam = new THREE.PerspectiveCamera(40, W / H, .1, 100);
scene.add(new THREE.AmbientLight(0x7f9bff, .9));
const dl = new THREE.DirectionalLight(0xdfeaff, 2.2); dl.position.set(3, 6, 5); scene.add(dl);
const p1 = new THREE.PointLight(0x00A3FF, 70, 0, 2); p1.position.set(-3.5, 2.5, 3.5); scene.add(p1);
const p2 = new THREE.PointLight(0x2457ff, 60, 0, 2); p2.position.set(3.5, 1, -2.5); scene.add(p2);

const house = buildHouse(); scene.add(house);
const basketPivot = new THREE.Group(); const basket = buildBasket(); basketPivot.add(basket); basketPivot.rotation.x = .42; scene.add(basketPivot);
const parts = buildParticles(); scene.add(parts);
const KINDS = ['block', 'cement', 'rebar', 'roof'];
const mats = KINDS.map(k => { const g = buildMaterial(k); scene.add(g); return g; });
const TARGET = [[200, 1390], [880, 1400], [220, 1250], [860, 1250]];
const FLY = [16.0, 16.55, 17.1, 17.65];

/* screen px -> world point on plane z = zp */
const ray = new THREE.Raycaster();
function s2w(px, py, zp = 0) {
  ray.setFromCamera(new THREE.Vector2(px / W * 2 - 1, 1 - py / H * 2), cam);
  const o = ray.ray.origin, d = ray.ray.direction, k = (zp - o.z) / d.z; return new THREE.Vector3(o.x + d.x * k, o.y + d.y * k, zp);
}
/* ---------- static DOM ---------- */
$('logo-top').innerHTML = logoSvg('t') + '<b>BMG</b>';
$('logo-big').innerHTML = logoSvg('b') + '<b>BMG</b><small>Build Market Group</small>';

/* ---------- background (2D) ---------- */
const bg = $('bg').getContext('2d'); const rr = rng(21);
const P = Array.from({ length: 150 }, () => ({ x: rr() * W, y: rr() * H, s: .6 + rr() * 2.6, v: 20 + rr() * 70, ph: rr() * 6.28, c: rr() > .5 ? '120,200,255' : '40,110,255' }));
const BL = Array.from({ length: 6 }, (_, i) => ({ x: rr() * W, y: rr() * H, r: 300 + rr() * 320, sx: (rr() - .5) * 40, sy: (rr() - .5) * 40, ph: rr() * 6.28 }));
function drawBg(t, energy) {
  bg.globalCompositeOperation = 'source-over'; bg.fillStyle = '#000'; bg.fillRect(0, 0, W, H);
  bg.globalCompositeOperation = 'lighter';
  BL.forEach((b, i) => { const x = b.x + Math.sin(t * .4 + b.ph) * 120 + b.sx * t, y = b.y + Math.cos(t * .33 + b.ph) * 140 + b.sy * t; const xx = ((x % (W + 400)) + W + 400) % (W + 400) - 200, yy = ((y % (H + 400)) + H + 400) % (H + 400) - 200;
    const g = bg.createRadialGradient(xx, yy, 0, xx, yy, b.r); g.addColorStop(0, `rgba(${i % 2 ? '0,71,255' : '0,150,255'},${.16 + .1 * energy})`); g.addColorStop(1, 'rgba(0,40,200,0)'); bg.fillStyle = g; bg.fillRect(0, 0, W, H); });
  // perspective floor grid
  bg.strokeStyle = `rgba(0,120,255,${.10 + .08 * energy})`; bg.lineWidth = 2;
  for (let i = -8; i <= 8; i++) { bg.beginPath(); bg.moveTo(W / 2 + i * 60, 1200); bg.lineTo(W / 2 + i * 340, H + 50); bg.stroke(); }
  for (let j = 0; j < 9; j++) { const f = ((j + (t * .5) % 1) / 9), y = 1200 + Math.pow(f, 2.2) * 760; bg.beginPath(); bg.moveTo(0, y); bg.lineTo(W, y); bg.stroke(); }
  P.forEach(p => { const y = ((p.y - t * p.v) % H + H) % H; const a = (.35 + .5 * Math.sin(t * 2 + p.ph) ** 2) * (.6 + .5 * energy); bg.fillStyle = `rgba(${p.c},${a})`; bg.beginPath(); bg.arc(p.x + Math.sin(t + p.ph) * 14, y, p.s, 0, 7); bg.fill(); });
}

/* ---------- timeline helpers ---------- */
const SCENE_CUTS = [3.0, 8.0, 18.0, 24.0];
function whip(t) {
  let best = 0, tx = 0;
  for (const T of SCENE_CUTS) { const d = t - T; if (Math.abs(d) < .2) { const k = 1 - Math.abs(d) / .2; if (k > best) { best = k; tx = (d < 0 ? -1 : 1) * eo3(k) * 520 * (d < 0 ? 1 : -1) * -1; tx = (d < 0 ? -1 : 1) * 620 * eo3(k) * (d < 0 ? 1 : -1); } } }
  return { k: best, tx };
}
const ROT = { x: 0 };

export function seek(t) {
  const energy = clamp(.25 + t / 30 * .9);
  drawBg(t, energy);
  // camera: slow dolly per scene
  const sceneStart = t < 3 ? 0 : t < 8 ? 3 : t < 18 ? 8 : t < 24 ? 18 : 24, sceneEnd = [3, 8, 18, 24, 30][[0, 3, 8, 18, 24].indexOf(sceneStart)];
  const dolly = prog(t, sceneStart, sceneEnd); cam.position.set(Math.sin(t * .5) * .25, 3.3, 9.4 - 1.0 * (sceneStart === 24 ? 1 - dolly : dolly)); cam.lookAt(0, 1.0, 0); cam.updateMatrixWorld(true);

  // ---- house ----
  let hv = false, hs = 1, hy = 1150, rotY = 0, t0 = 0, glow = 0;
  if (t < 3.3) { hv = true; t0 = 0; hy = 1290; hs = .8 * (1 - eio(prog(t, 2.95, 3.3))); rotY = .5 + t * .9; }
  else if (t >= 8.0 && t < 18.5) { hv = true; t0 = 8.4; hy = 1545; hs = .5 * eob(prog(t, 8.0, 8.5)) * (1 - eio(prog(t, 18.0, 18.4))); rotY = .6 + (t - 8) * .55; glow = prog(t, 14, 17); }
  else if (t >= 24) { hv = true; t0 = -50; hy = 1470; hs = .72 * eob(prog(t, 24.0, 24.7)); rotY = .5 + (t - 24) * .6; glow = 1; }
  house.visible = false; updateHP(t);
  if (house.visible) { updateHouse(house, t, t0, glow); const w = s2w(540, hy, 0); house.position.copy(w); house.scale.setScalar(Math.max(hs, .001) * 1.0); house.rotation.y = rotY; }

  // ---- materials ----
  mats.forEach((g, i) => {
    const st = FLY[i], s4 = 18.45 + i * .22; const vis = t >= st && t < 20.7; g.visible = vis; if (!vis) return;
    const tg = TARGET[i]; let sx, sy, sc, o = 1; const spin = (t - st) * 1.4;
    if (t < s4) { const p = clamp((t - st) / .85), e = eo3(p); const a = [540, 800];
      sx = lerp(a[0], tg[0], e); sy = lerp(a[1], tg[1], e) - Math.sin(Math.PI * p) * 260; const lt = Math.max(0, t - st - .85); sy -= Math.abs(Math.sin(lt * 8)) * Math.exp(-lt * 3.2) * 80 + Math.sin(t * 2.2 + i) * 6;
      sc = .62 * eob(clamp(p * 1.4)); g.rotation.set(.35 + (1 - e) * 5, spin + (1 - e) * 6, (1 - e) * 2); }
    else { const p = clamp((t - s4) / .85), e = eo3(p); const from = tg; sx = lerp(from[0], 540 + (i - 1.5) * 38, e); sy = lerp(from[1], 960, e * e) - Math.sin(Math.PI * Math.min(1, p * 1.1)) * 380;
      sc = .62 * lerp(1, .55, e); g.rotation.set(.35 + p * 3, spin + p * 5, p * 1.2); }
    g.position.copy(s2w(sx, sy, .9)); g.scale.setScalar(sc); setGroupOpacity(g, clamp(o));
  });

  // ---- basket ----
  const bv = t >= 18.2 && t < 24.4; basketPivot.visible = bv; parts.visible = bv;
  if (bv) {
    const bs = 1.05 * eob(prog(t, 18.2, 18.8)) * (1 - eio(prog(t, 23.8, 24.3)));
    const hop = Math.abs(Math.sin(prog(t, 20.4, 20.9) * Math.PI)) * 40 * (t > 20.4 && t < 20.9);
    basketPivot.position.copy(s2w(540, 920 - hop, 0)); basketPivot.scale.setScalar(Math.max(bs, .001));
    basket.rotation.y = Math.PI * 2 * eio(prog(t, 20.9, 22.7)) + .3;
    const { lid, lidEdge, H: bh } = basket.userData; const lp = eob(prog(t, 20.3, 20.85));
    lid.visible = lidEdge.visible = t > 20.3; lid.position.y = bh / 2 + (1 - lp) * 1.6; lidEdge.position.y = lid.position.y; lid.scale.setScalar(.3 + .7 * lp); lidEdge.scale.setScalar(.3 + .7 * lp);
    parts.position.copy(basketPivot.position); parts.scale.setScalar(bs); updateParticles(parts, t, 19.0, 24.2);
  }

  // ---- lights react ----
  p1.intensity = 70 + 30 * Math.sin(t * 2) + (t > 24 ? 40 : 0); p2.intensity = 60 + 20 * Math.cos(t * 1.7);
  renderer.render(scene, cam);

  // ---- DOM ----
  updateS2(t); updatePhone(t); updatePay(t); updateHead(t); updateSub(t);
  const w = whip(t); const world = $('world'); world.style.filter = w.k ? `blur(${w.k * 34}px)` : 'none'; world.style.transform = w.k ? `translateX(${w.tx}px) scaleX(${1 + w.k * .08})` : 'none';
  // diagonal streak at 0.05-0.7, and a flat one on each cut
  const st = $('streak'); let so = 0, sx = 0, rot = 0;
  if (t < .8) { const p = prog(t, .05, .7); so = Math.sin(Math.PI * p) * (p > 0 && p < 1); sx = lerp(-1500, 1500, eo3(p)); rot = -35; }
  else if (w.k) { so = w.k * .85; sx = 0; rot = 0; }
  st.style.opacity = so; st.style.transform = `translateX(${sx}px) rotate(${rot}deg)`;
  // logos
  $('logo-top').style.opacity = clamp(prog(t, .5, 1.0) * (1 - prog(t, 24.0, 24.4)));
  const lb = $('logo-big'), lp2 = eob(prog(t, 24.3, 25.5)), pulse = 1 + Math.sin((t - 25.5) * 5) * .025 * (t > 25.5);
  lb.style.opacity = prog(t, 24.3, 24.7); lb.style.transform = `scale(${(.3 + .7 * lp2) * pulse})`; lb.style.filter = `brightness(${1 + .25 * Math.max(0, Math.sin((t - 25.5) * 5))})`;
  // rings from the logo (24.9 ->)
  const rg = $('rings'); if (!rg.children.length) for (let i = 0; i < 5; i++) rg.appendChild(document.createElement('i'));
  [...rg.children].forEach((e, i) => { const ph = ((t - 25.0 - i * .6) / 3.0); const on = t >= 25.0 && ph >= 0; const q = on ? ph % 1 : 0; const r = 160 + q * 760; e.style.opacity = on ? (1 - q) * .85 * (t < 29.5 ? 1 : 0) : 0; e.style.width = e.style.height = r * 2 + 'px'; e.style.left = 540 - r + 'px'; e.style.top = 730 - r + 'px'; });
  // CTA
  const cta = $('cta'), cp = eob(prog(t, 26.6, 27.3)); cta.style.opacity = clamp(cp * 2); cta.style.transform = `translateY(${(1 - cp) * 80}px) scale(${.8 + .2 * cp + .02 * Math.sin(t * 6) * (t > 27.3)})`;
  // final zoom + flash
  const zp = eio(prog(t, 29.45, 30)); $('stage').style.transform = `scale(${1 + .3 * zp})`;
  $('flash').style.opacity = clamp((prog(t, 29.7, 29.9) - prog(t, 29.9, 30.0)) * .9);
  return true;
}
platesReady().then(() => { window.seek = seek; window.__ready = true; });
