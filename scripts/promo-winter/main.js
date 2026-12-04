import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { clamp, prog, lerp, eo3, eo5, eob, eio, rng } from './util.js';
import { buildCity, buildSite, updateSite, SITE } from './world.js';
import { buildSnow, updateSnow, drawForeground, drawPuffs } from './snow.js';
import { buildMaterial, setGroupOpacity, buildBasket, buildParticles, updateParticles } from './objects.js';
import { updateHP, platesReady } from './hp.js';
import { logoSvg, updateHead, updateSub, setSubs, updatePhone, updateIcons, updatePay } from './dom.js';
const $ = id => document.getElementById(id);
const W = 1080, H = 1920, FPS = 30, FRAMES = 900;

/* ---------- world renderer (city + site) ---------- */
const r3 = new THREE.WebGLRenderer({ canvas: $('gl3d'), antialias: true, preserveDrawingBuffer: true });
r3.setPixelRatio(1); r3.setSize(W, H, false); r3.toneMapping = THREE.AgXToneMapping; r3.toneMappingExposure = 1.1;
r3.shadowMap.enabled = true; r3.shadowMap.type = THREE.PCFSoftShadowMap;
const world = new THREE.Scene(); world.background = new THREE.Color(0x05080f); world.fog = new THREE.FogExp2(0x0a1222, .0016);
const pm = new THREE.PMREMGenerator(r3); world.environment = pm.fromScene(new RoomEnvironment(), .04).texture; world.environmentIntensity = .25;
const cam = new THREE.PerspectiveCamera(40, W / H, .1, 6000);
world.add(new THREE.HemisphereLight(0x1d2c52, 0x3a4458, .45));
const moon = new THREE.DirectionalLight(0x9fb6e8, .9); moon.castShadow = true; moon.shadow.mapSize.set(2048, 2048);
Object.assign(moon.shadow.camera, { left: -45, right: 45, top: 45, bottom: -45, near: 1, far: 200 }); moon.shadow.bias = -.0005; world.add(moon, moon.target);
const city = buildCity(), site = buildSite(), snow = buildSnow(); world.add(city, site, snow);
const PLOT = new THREE.Vector3(18, 2, 16).add(SITE);

/* ---------- fx renderer (materials, basket) on top of the house ---------- */
const rf = new THREE.WebGLRenderer({ canvas: $('glfx'), alpha: true, antialias: true, preserveDrawingBuffer: true });
rf.setPixelRatio(1); rf.setSize(W, H, false); rf.toneMapping = THREE.ACESFilmicToneMapping; rf.toneMappingExposure = 1.15;
const fx = new THREE.Scene(); const fcam = new THREE.PerspectiveCamera(40, W / H, .1, 100); fcam.position.set(0, 3.3, 9.4); fcam.lookAt(0, 1, 0); fcam.updateMatrixWorld(true);
fx.add(new THREE.AmbientLight(0x7f9bff, .9)); const fdl = new THREE.DirectionalLight(0xfff1dc, 2.2); fdl.position.set(3, 6, 5); fx.add(fdl);
const fp1 = new THREE.PointLight(0x00A3FF, 70, 0, 2); fp1.position.set(-3.5, 2.5, 3.5); fx.add(fp1);
const fp2 = new THREE.PointLight(0xffa64d, 0, 0, 2); fp2.position.set(0, 0, 2); fx.add(fp2);
const KINDS = ['block', 'cement', 'insul', 'roof'], mats = KINDS.map(k => { const g = buildMaterial(k); fx.add(g); return g; });
const TARGET = [[150, 1400], [930, 1410], [150, 1180], [930, 1190]], FLY = [11.45, 11.75, 12.05, 12.35], ABS = [12.9, 13.7, 14.5, 15.3];   // each material dives into the house as its stage drops in
const basketPivot = new THREE.Group(), basket = buildBasket(); basketPivot.add(basket); basketPivot.rotation.x = .42; fx.add(basketPivot);
const parts = buildParticles(); fx.add(parts);
const ray = new THREE.Raycaster();
function s2w(px, py, zp = 0) { ray.setFromCamera(new THREE.Vector2(px / W * 2 - 1, 1 - py / H * 2), fcam); const o = ray.ray.origin, d = ray.ray.direction, k = (zp - o.z) / d.z; return new THREE.Vector3(o.x + d.x * k, o.y + d.y * k, zp); }

$('logo-top').innerHTML = logoSvg('t') + '<b>BMG</b>';
$('logo-big').innerHTML = logoSvg('b') + '<b>BMG</b><small>Build Market Group</small>';
const fg = $('fg').getContext('2d'), grain = $('grain').getContext('2d'), gimg = grain.createImageData(540, 960);

/* ---------- camera path ---------- */
const V = (x, y, z) => new THREE.Vector3(x, y, z), S = (x, y, z) => V(x, y, z).add(SITE);
const cityPos = new THREE.CatmullRomCurve3([V(-170, 175, 640), V(-90, 135, 340), V(10, 112, 90), V(70, 104, -70)]);
const cityLook = new THREE.CatmullRomCurve3([V(0, 205, -260), V(0, 200, -260), V(10, 190, -260), V(40, 170, -320)]);
const sitePos = new THREE.CatmullRomCurve3([S(-11, 13, 47), S(-4, 8.5, 39), S(2.0, 4.2, 32), S(3.6, 2.1, 26.6)]);
const AZ0 = .7, POL = 1.2, DIST = 40;
const orbit = (az, d = DIST) => PLOT.clone().add(V(Math.sin(POL) * Math.sin(az), Math.cos(POL), Math.sin(POL) * Math.cos(az)).multiplyScalar(d));
const FRAME3 = orbit(AZ0);
/** world time of snow: slow motion 1.2-3.6 s runs at 12% */
const snowTime = t => t < 1.2 ? t : t < 3.6 ? 1.2 + (t - 1.2) * .12 : 1.488 + (t - 3.6);
let shakeAmt = 0;

function placeCamera(t, az) {
  let pos, look, mm = 35, roll = 0;
  if (t < 4) {
    const p = eio(prog(t, 0, 4.1)); pos = cityPos.getPointAt(p); look = cityLook.getPointAt(p); mm = lerp(26, 32, p); roll = Math.sin(p * Math.PI) * -.09;
  } else if (t < 8.7) {
    const p = eo3(prog(t, 4, 8.2)); pos = sitePos.getPointAt(p); look = S(-16, 30, -14).lerp(S(6, lerp(1, 1.7, p), 18), eio(prog(t, 4.45, 5.9)));   // opens on the lone crane, tilts down to the sign mm = lerp(30, 40, p); roll = (1 - p) * .06;
  } else if (t < 20) {
    const p = eio(prog(t, 8.7, 10.4)); const from = sitePos.getPointAt(1);
    pos = from.clone().lerp(FRAME3, p); look = S(6, 1.7, 18).lerp(PLOT, eio(prog(t, 8.9, 10.2))); mm = lerp(50, 35, p);
    if (t > 10.4) { const k = eio(prog(t, 10.4, 19.9)); pos = orbit(AZ0, DIST * (1 - .08 * k)); }
    if (t > 19.4) { const k = eio(prog(t, 19.4, 20.3)); pos.y += k * 22; look = PLOT.clone().add(V(0, k * 60, 0)); }
  } else if (t < 26) {
    const k = eio(prog(t, 19.4, 20.3)); pos = orbit(AZ0, DIST * .92); pos.y += 22 * k + (t - 20) * .8; look = PLOT.clone().add(V(Math.sin(t * .2) * 4, 60, 0)); mm = 35;
  } else { pos = orbit(az, DIST * (1.02 - .04 * prog(t, 26, 30))); look = PLOT.clone(); mm = 35; }
  cam.position.copy(pos); cam.setFocalLength(mm); cam.lookAt(look);
  if (shakeAmt > 0) { const sr = rng(Math.floor(t * 60)); cam.position.add(V((sr() - .5) * shakeAmt, (sr() - .5) * shakeAmt, 0)); }
  cam.rotateZ(roll); cam.updateMatrixWorld(true);
}

/* ---------- frame ---------- */
const CUTS = [4.0, 26.0];
function whip(t) { for (const T of CUTS) { const d = t - T; const hw = T > 20 ? .13 : .2; if (Math.abs(d) < hw) { const k = 1 - Math.abs(d) / hw; return { k, tx: (d < 0 ? -1 : 1) * -380 * eo3(k) }; } } return { k: 0, tx: 0 }; }
export function renderFrame(n) {
  const t = n / FPS;
  const az = updateHP(t);
  shakeAmt = (t > 8.4 && t < 8.9 ? (1 - prog(t, 8.4, 8.9)) * .12 : 0) + (t > 16.4 && t < 16.7 ? (1 - prog(t, 16.4, 16.7)) * .25 : 0);
  placeCamera(t, az);
  const inCity = t < 4; city.visible = inCity; site.visible = !inCity;
  world.fog.density = inCity ? .0016 : .016; world.fog.color.set(inCity ? 0x262c46 : 0x1a2233); world.background.set(inCity ? 0x070c18 : 0x141b2a);
  moon.position.copy(inCity ? V(-400, 600, 300) : S(-30, 60, 40)); moon.target.position.copy(inCity ? V(0, 0, -200) : S(10, 0, 10));
  updateSite(site, t);
  const warm = site.userData.warm; warm.material.opacity = t > 16.35 ? .28 * eo3(prog(t, 16.35, 17.2)) : 0;
  site.userData.crane.userData.flood.intensity = 2600 * (1 - .5 * prog(t, 16.4, 17.5));
  city.userData.tower.userData.reds.material.opacity = .55 + .45 * (Math.sin(t * 5) > 0 ? 1 : 0);
  const density = inCity ? .55 : t < 10 ? lerp(.45, 1, prog(t, 4, 9)) : t < 20 ? .7 : t < 26 ? .55 : .8;
  updateSnow(snow, snowTime(t), cam, inCity ? 3 : 1, density, t < 10 ? .4 : .15);
  r3.toneMappingExposure = (t < .8 ? .15 + .9 * prog(t, 0, .8) * .3 : 1.1) + (t > .8 && t < 1.3 ? (1 - prog(t, .8, 1.3)) * 1.2 : 0);
  r3.render(world, cam);

  // ---- fx: flying materials, basket ----
  mats.forEach((g, i) => {
    const st = FLY[i], s4 = 23.2 + i * .14; let vis = (t >= st && t < ABS[i] + .3) || (t >= s4 && t < 26.1); g.visible = vis; if (!vis) return;
    let sx, sy, sc, o = 1; const spin = (t - st) * 1.4;
    if (t < 20) { const p = clamp((t - st) / .85), e = eo3(p), tg = TARGET[i];
      sx = lerp(540, tg[0], e); sy = lerp(760, tg[1], e) - Math.sin(Math.PI * p) * 300; const lt = Math.max(0, t - st - .85); sy -= Math.abs(Math.sin(lt * 8)) * Math.exp(-lt * 3.2) * 80;
      sy += Math.sin(t * 2.2 + i * 1.7) * 10 * prog(t, st + .9, st + 1.3);
      const d = eio(prog(t, ABS[i], ABS[i] + .3)); sx = lerp(sx, 540, d); sy = lerp(sy, 1000, d) - Math.sin(Math.PI * d) * 120;
      sc = .62 * eob(clamp(p * 1.4)) * (1 - .85 * d); o = 1 - prog(t, ABS[i] + .22, ABS[i] + .3); g.rotation.set(.35 + (1 - e) * 5, spin + (1 - e) * 6, (1 - e) * 2); }
    else { const p = clamp((t - s4) / .6), out = eio(prog(t, 25.7, 26.15)); sx = 540 + (i - 1.5) * 52; sy = lerp(300, 900 + (i % 2) * 18, p * p); sc = .42 * (1 - out); g.rotation.set(p * 4, p * 5 + i + basket.rotation.y, p); }
    g.position.copy(s2w(sx, sy, .9)); g.scale.setScalar(sc); setGroupOpacity(g, clamp(o));
  });
  const bv = t >= 23.0 && t < 26.2; basketPivot.visible = parts.visible = bv;
  if (bv) {
    const bs = 1.05 * eob(prog(t, 23.3, 23.75)) * (1 - eio(prog(t, 25.7, 26.15)));
    basketPivot.position.copy(s2w(540, 920, 0)); basketPivot.scale.setScalar(Math.max(bs, .001));
    basket.rotation.y = Math.PI * 2 * eio(prog(t, 24.25, 25.65)) + .3;
    const { lid, lidEdge, H: bh } = basket.userData; const lp = eob(prog(t, 23.9, 24.3));
    lid.visible = lidEdge.visible = t > 23.9; lid.position.y = bh / 2 + (1 - lp) * 1.6; lidEdge.position.y = lid.position.y; lid.scale.setScalar(.3 + .7 * lp); lidEdge.scale.setScalar(.3 + .7 * lp);
    parts.position.copy(basketPivot.position); parts.scale.setScalar(bs); updateParticles(parts, t, 23.3, 26.1);
  }
  fp2.intensity = t > 16.4 && t < 20 ? 60 : 0;
  rf.render(fx, fcam);

  // ---- 2D layers ----
  const flakeAmt = t < 26 ? 1 : 1, toBlue = prog(t, 27.4, 29.4);
  drawForeground(fg, snowTime(t) * 1.0, t < 4 ? 1 : t < 10 ? .75 : t < 26 ? .45 : .45 + .4 * prog(t, 26, 27), 0, toBlue);
  // the flake that closes the lens at 4.0 and the one that lands on the phone at 10.15
  drawHero(t); drawPuffs(fg, t, [13.18, 13.98, 14.78, 15.58]);
  if (t > 9.2 && t < 10.2) { cam.updateMatrixWorld(); site.updateMatrixWorld(); const wp = site.userData.sign.children[2].getWorldPosition(V(0, 0, 0)), d = wp.distanceTo(cam.position), sp = wp.clone().project(cam);   // snow kicked up where the sign slaps down
    drawPuffs(fg, t, [9.24], (sp.x + 1) / 2 * W, (1 - sp.y) / 2 * H, 5200 / d, 2.2); }
  updatePhone(t); updateIcons(t); updatePay(t); updateHead(t); updateSub(t);
  const w = whip(t), wd = $('world'); wd.style.filter = w.k ? `blur(${w.k * 30}px)` : 'none'; wd.style.opacity = t < .8 ? 0 : 1;                // black screen with falling flakes until the blue flash
  wd.style.transform = w.k ? `translateX(${w.tx}px) scale(${1 + 2.2 * w.k})` : 'none';
  const st = $('streak'); let so = 0, sx = 0, rot = 0;
  if (t > .7 && t < 1.4) { const p = prog(t, .75, 1.3); so = Math.sin(Math.PI * p); sx = lerp(-1500, 1500, eo3(p)); rot = -35; } else if (w.k) { so = w.k; sx = -w.tx * 1.6; rot = -22; }
  st.style.opacity = so; st.style.transform = `translateX(${sx}px) rotate(${rot}deg)`;
  // colour grade: cold -> warm windows -> brand blue -> warm + blue
  const tint = $('tint'); const warmK = prog(t, 16.4, 17.4) * (1 - prog(t, 19.6, 20.2)) + prog(t, 26, 27) * .6;
  tint.style.background = `linear-gradient(180deg, rgba(40,90,190,${.55 * (1 - warmK)}), rgba(255,150,60,${.45 * warmK}))`;
  $('logo-top').style.opacity = clamp(prog(t, 1.2, 1.7) * (1 - prog(t, 25.55, 25.85)));
  const lb = $('logo-big'), lp2 = eob(prog(t, 26.3, 27.4)), pulse = 1 + Math.sin((t - 27.4) * 5) * .025 * (t > 27.4);
  lb.style.opacity = prog(t, 26.3, 26.7); lb.style.transform = `scale(${(.3 + .7 * lp2) * pulse})`;
  const rg = $('rings'); if (!rg.children.length) for (let i = 0; i < 5; i++) rg.appendChild(document.createElement('i'));
  [...rg.children].forEach((e, i) => { const ph = (t - 26.8 - i * .55) / 2.6, on = t >= 26.8 && ph >= 0, q = on ? ph % 1 : 0, r = 140 + q * 760;
    e.style.opacity = on ? (1 - q) * .85 * (t < 29.6 ? 1 : 0) : 0; e.style.width = e.style.height = r * 2 + 'px'; e.style.left = 540 - r + 'px'; e.style.top = 600 - r + 'px'; });
  const cta = $('cta'), cp = eob(prog(t, 27.6, 28.2)); cta.style.opacity = clamp(cp * 2); cta.style.transform = `translateY(${(1 - cp) * 80}px) scale(${.8 + .2 * cp})`;
  const pu = Math.max(0, Math.sin((t - 28.2) * Math.PI * 110 / 60)) * (t > 28.2); $('ctab').style.transform = `scale(${1 + .08 * pu})`; $('ctab').style.textShadow = `0 0 ${10 + 30 * pu}px rgba(190,235,255,.9)`;   // pulse on the beat
  const zp = eio(prog(t, 29.35, 30)); $('stage').style.transformOrigin = '50% 1485px'; $('stage').style.transform = `scale(${1 + .1 * zp})`;
  $('flash').style.opacity = clamp((prog(t, 29.65, 29.8) - prog(t, 29.8, 30.0)) * .22) + (t > .78 && t < 1.3 ? prog(t, .78, .84) * (1 - prog(t, .84, 1.3)) * .95 : 0);
  // grain
  const gr = rng(n * 13 + 1), d = gimg.data; for (let i = 0; i < d.length; i += 4) { const v = gr() * 255; d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255; } grain.putImageData(gimg, 0, 0);
  return true;
}
const HERO = new Image(); HERO.src = (() => { const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d'); g.translate(256, 256); g.strokeStyle = '#f2f8ff'; g.lineCap = 'round';
  for (let k = 0; k < 6; k++) { g.save(); g.rotate(k * Math.PI / 3); g.lineWidth = 16; g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -230); g.stroke(); g.lineWidth = 10;
    for (const f of [.35, .55, .75]) { const L = 230 * (.34 - f * .22); g.beginPath(); g.moveTo(0, -230 * f); g.lineTo(L, -230 * f - L * .8); g.moveTo(0, -230 * f); g.lineTo(-L, -230 * f - L * .8); g.stroke(); } g.restore(); }
  return c.toDataURL(); })();
function drawHero(t) {
  // 3.55-4.2: a flake drifts into the lens and covers it (city -> site); 9.3-10.2: one flake falls onto the phone screen
  if (t > 3.5 && t < 4.25) { const p = prog(t, 3.5, 4.0), q = prog(t, 4.0, 4.25), s = lerp(160, 2600, eo3(p) * eo3(p)) * (1 + q * .6);
    fg.save(); fg.globalAlpha = (1 - q) * .95; fg.filter = `blur(${lerp(2, 26, p)}px)`; fg.translate(lerp(380, 540, p), lerp(700, 960, p)); fg.rotate(t * .8); fg.drawImage(HERO, -s / 2, -s / 2, s, s); fg.restore(); }
  if (t > 9.2 && t < 10.3) { const p = eio(prog(t, 9.2, 10.15)), s = lerp(70, 120, p);
    fg.save(); fg.globalAlpha = 1 - prog(t, 10.15, 10.3); fg.filter = `drop-shadow(0 0 18px #9fd8ff) blur(${(1 - p) * 3}px)`; fg.translate(lerp(700, 540, p), lerp(-80, 760, p)); fg.rotate(t * 1.3); fg.drawImage(HERO, -s / 2, -s / 2, s, s); fg.restore(); }
}

export function setVoiceSubs(list) { setSubs(list); }
Promise.all([platesReady(), document.fonts.ready, HERO.decode()]).then(async () => {
  try { const r = await fetch('subs.json'); if (r.ok) setSubs(await r.json()); } catch { /* no subtitles yet */ }
  window.renderFrame = renderFrame; window.seek = t => renderFrame(t * FPS); window.__ready = true; window.sceneReady = true;
});
