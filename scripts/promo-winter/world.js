/* The 3D world: snowy Tashkent at night (blocks, TV tower, domes, street lights) and the construction site on its edge
 * (fence, tower crane with a floodlight, cabin, the "ДО ВЕСНЫ" sign, a man in a jacket). Everything is built in code. */
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { rng, clamp, prog, eo3 } from './util.js';

const std = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: .85, metalness: 0, ...o });
function snowTex() {
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'); const r = rng(3);
  g.fillStyle = '#c9d3e2'; g.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 2600; i++) { const v = 170 + r() * 70; g.fillStyle = `rgba(${v},${v + 8},${v + 22},${.25 + r() * .4})`; g.fillRect(r() * 256, r() * 256, 1 + r() * 3, 1 + r() * 3); }
  for (let i = 0; i < 260; i++) { g.fillStyle = 'rgba(255,255,255,.9)'; g.fillRect(r() * 256, r() * 256, 1, 1); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(60, 60); return t;
}
const SNOW = std(0x9aa7bd, { roughness: .82, map: snowTex(), emissive: 0x060b16 });

/* windows texture: dark facade, a grid of windows, some lit warm */
function facadeTex(seed) {
  const c = document.createElement('canvas'); c.width = 128; c.height = 256; const g = c.getContext('2d'); const r = rng(seed);
  g.fillStyle = '#141820'; g.fillRect(0, 0, 128, 256);
  for (let y = 6; y < 256; y += 16) for (let x = 6; x < 128; x += 14) {
    const lit = r() < .32; g.fillStyle = lit ? (r() < .7 ? '#ffc977' : '#ffe2b0') : '#1d2533'; g.fillRect(x, y, 8, 10);
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}
export function snowflakeTexture(size = 128) {
  const c = document.createElement('canvas'); c.width = c.height = size; const g = c.getContext('2d'); const h = size / 2;
  const rad = g.createRadialGradient(h, h, 0, h, h, h); rad.addColorStop(0, 'rgba(255,255,255,.35)'); rad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = rad; g.fillRect(0, 0, size, size);
  g.strokeStyle = 'rgba(245,250,255,.95)'; g.lineCap = 'round'; g.translate(h, h);
  for (let k = 0; k < 6; k++) { g.save(); g.rotate(k * Math.PI / 3); g.lineWidth = size * .035;
    g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -h * .86); g.stroke(); g.lineWidth = size * .022;
    for (const f of [.35, .55, .72]) { const L = h * (.32 - f * .2); g.beginPath(); g.moveTo(0, -h * f); g.lineTo(L * .8, -h * f - L * .7); g.moveTo(0, -h * f); g.lineTo(-L * .8, -h * f - L * .7); g.stroke(); }
    g.restore(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
function dot(size = 64) {
  const c = document.createElement('canvas'); c.width = c.height = size; const g = c.getContext('2d'); const h = size / 2;
  const r = g.createRadialGradient(h, h, 0, h, h, h); r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(.25, 'rgba(255,255,255,.5)'); r.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = r; g.fillRect(0, 0, size, size); return new THREE.CanvasTexture(c);
}
const DOT = dot();
function glowPoints(pos, color, size) {
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  return new THREE.Points(g, new THREE.PointsMaterial({ map: DOT, color, size, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true }));
}

/* ---------- city ---------- */
export function buildCity() {
  const city = new THREE.Group(); city.userData.vz = 'Ташкент'; const r = rng(7);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(9000, 9000), SNOW); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; city.add(ground);
  const texs = [1, 2, 3, 4].map(facadeTex); const lamps = [];
  const roadMat = std(0x2a313d, { roughness: .6 });
  for (let i = -9; i <= 9; i++) { // avenues with dirty snow
    const a = new THREE.Mesh(new THREE.PlaneGeometry(14, 2400), roadMat); a.rotation.x = -Math.PI / 2; a.position.set(i * 110, .05, -300); city.add(a);
    const b = a.clone(); b.rotation.z = Math.PI / 2; b.position.set(0, .05, -300 + i * 110); city.add(b);
    for (let k = -11; k <= 11; k++) lamps.push(i * 110 + 9, 8, -300 + k * 55, -300 + k * 55 + 0, 8, -300 + i * 110 + 9);
  }
  for (let bx = -9; bx < 9; bx++) for (let bz = -11; bz < 9; bz++) {
    const cx = bx * 110 + 55, cz = -300 + bz * 110 + 55; if (Math.hypot(cx, cz + 260) < 90) continue;   // leave a square for the tower
    const n = 1 + Math.floor(r() * 3);
    for (let k = 0; k < n; k++) {
      const panel = r() < .55, w = panel ? 50 + r() * 30 : 14 + r() * 12, d = panel ? 14 + r() * 6 : 12 + r() * 8, h = panel ? 14 + Math.floor(r() * 6) * 3 : 4 + r() * 4;
      const geo = new THREE.BoxGeometry(w, h, d); const uv = geo.attributes.uv;
      for (let q = 0; q < uv.count; q++) uv.setXY(q, uv.getX(q) * w / 16, uv.getY(q) * h / 24);
      const t = texs[Math.floor(r() * 4)];
      const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x9aa3b5, map: t, emissiveMap: t, emissive: 0xffffff, emissiveIntensity: .9 + r() * .5, roughness: .9 }));
      const x = cx + (r() - .5) * (80 - w * .6), z = cz + (k - (n - 1) / 2) * 34 + (r() - .5) * 6;
      m.position.set(x, h / 2, z); m.rotation.y = r() < .2 ? Math.PI / 2 : 0; city.add(m);
      const roof = new THREE.Mesh(new THREE.BoxGeometry(w + .6, .7, d + .6), SNOW); roof.position.set(x, h + .3, z); roof.rotation.y = m.rotation.y; city.add(roof);
    }
  }
  city.add(glowPoints(lamps, 0xffb466, 11));
  // sky dome: city glow on the horizon fading to night
  const sc = document.createElement('canvas'); sc.width = 4; sc.height = 256; const sg = sc.getContext('2d'); const gr = sg.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#02040a'); gr.addColorStop(.3, '#0a1430'); gr.addColorStop(.44, '#1c2a52'); gr.addColorStop(.49, '#33355a'); gr.addColorStop(.505, '#262c46'); gr.addColorStop(1, '#262c46'); sg.fillStyle = gr; sg.fillRect(0, 0, 4, 256);
  const st = new THREE.CanvasTexture(sc); st.colorSpace = THREE.SRGBColorSpace;
  const sky = new THREE.Mesh(new THREE.SphereGeometry(2600, 48, 32), new THREE.MeshBasicMaterial({ map: st, side: THREE.BackSide, fog: false }));   // closed dome: no visible edge
  city.add(sky);
  // horizon haze: an open ring that takes the fog colour at its base and fades upward, so ground and sky meet without a line
  const hc = document.createElement('canvas'); hc.width = 4; hc.height = 128; const hg = hc.getContext('2d'); const hgr = hg.createLinearGradient(0, 0, 0, 128);
  hgr.addColorStop(0, '#000'); hgr.addColorStop(.75, '#888'); hgr.addColorStop(1, '#fff'); hg.fillStyle = hgr; hg.fillRect(0, 0, 4, 128);
  const haze = new THREE.Mesh(new THREE.CylinderGeometry(2000, 2000, 420, 64, 1, true), new THREE.MeshBasicMaterial({ color: 0xffffff, alphaMap: new THREE.CanvasTexture(hc), transparent: true, side: THREE.BackSide, depthWrite: false }));
  haze.position.y = 200; city.add(haze);
  // long-exposure car light trails on a few avenues (white towards, red away)
  const trail = (c, o) => new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false });
  for (const i of [-4, -2, -1, 1, 3, 5]) for (const [dx, c] of [[-3, 0xfff1d6], [3, 0xff3a2e]]) {
    const a = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 2400), trail(c, .55)); a.rotation.x = -Math.PI / 2; a.position.set(i * 110 + dx, .3, -300); city.add(a);
    const b = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 2400), trail(c, .45)); b.rotation.x = -Math.PI / 2; b.rotation.z = Math.PI / 2; b.position.set(0, .3, -300 + (i + .5 | 0) * 110 + dx); city.add(b);
  }
  // a cluster of tall towers by the TV tower gives the skyline its rhythm (lit crowns, warm windows)
  for (let k = 0; k < 9; k++) {
    const a = .9 + k * .55, rr = 150 + (k % 3) * 70, x = Math.cos(a) * rr, z = -260 + Math.sin(a) * rr * .7, h = 55 + ((k * 37) % 40), w = 18 + (k % 2) * 8;
    const geo = new THREE.BoxGeometry(w, h, w); const uv = geo.attributes.uv; for (let q = 0; q < uv.count; q++) uv.setXY(q, uv.getX(q) * w / 16, uv.getY(q) * h / 24);
    const tx = texs[k % 4]; const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x8a94a8, map: tx, emissiveMap: tx, emissive: 0xffffff, emissiveIntensity: 1.2, roughness: .5, metalness: .4 }));
    m.position.set(x, h / 2, z); city.add(m);
    const crown = new THREE.Mesh(new THREE.BoxGeometry(w + .4, 2, w + .4), new THREE.MeshBasicMaterial({ color: k % 3 ? 0x58b8ff : 0xffc27a })); crown.position.set(x, h - 2, z); city.add(crown);
    const rs = new THREE.Mesh(new THREE.BoxGeometry(w + .8, .8, w + .8), SNOW); rs.position.set(x, h + .4, z); city.add(rs);
  }
  // TV tower: tripod, shaft, pod, spire with red lights
  const tower = new THREE.Group(); tower.userData.vz = 'Телебашня'; tower.position.set(0, 0, -260);
  const steel = std(0x8d96a6, { metalness: 1, roughness: .45 });
  for (let k = 0; k < 3; k++) { const a = k * Math.PI * 2 / 3, leg = new THREE.Mesh(new THREE.CylinderGeometry(1.4, 2.6, 112, 12), steel);   // legs meet the shaft at 100 m and stand on a plinth
    leg.position.set(Math.cos(a) * 16, 55, Math.sin(a) * 16); leg.rotation.set(-Math.sin(a) * .245, 0, Math.cos(a) * .245); tower.add(leg); }
  const plinth = new THREE.Mesh(new THREE.CylinderGeometry(36, 38, 3, 48), std(0x6c7586, { roughness: .8 })); plinth.position.y = 1.5; tower.add(plinth);
  const pSnow = new THREE.Mesh(new THREE.CylinderGeometry(36.2, 36.2, .4, 48), SNOW); pSnow.position.y = 3.1; tower.add(pSnow);
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 4.5, 190, 24), steel); shaft.position.y = 175; tower.add(shaft);
  const pod = new THREE.Mesh(new THREE.CylinderGeometry(13, 11, 14, 48), std(0x5d6e8c, { metalness: 1, roughness: .3, emissive: 0x2a4a88, emissiveIntensity: .6 })); pod.position.y = 220; tower.add(pod);
  const podLit = new THREE.Mesh(new THREE.CylinderGeometry(13.2, 13.2, 3, 48, 1, true), new THREE.MeshBasicMaterial({ color: 0x58b8ff })); podLit.position.y = 222; tower.add(podLit);
  const spire = new THREE.Mesh(new THREE.CylinderGeometry(.4, 2, 110, 12), std(0xd9dde6, { metalness: 1, roughness: .4 })); spire.position.y = 325; tower.add(spire);
  const red = []; for (const y of [120, 200, 270, 330, 378]) red.push(0, y, 4);
  const reds = glowPoints(red, 0xff3344, 16); tower.add(reds); tower.userData.reds = reds; city.add(tower); city.userData.tower = tower;
  // blue domes (mosque) with minarets
  const tile = std(0x1f6fd1, { roughness: .35, metalness: 0, emissive: 0x0a2a66 });
  [[-180, -420], [240, -120]].forEach(([x, z], i) => {
    const base = new THREE.Mesh(new THREE.BoxGeometry(46, 16, 46), std(0xc9b48f)); base.position.set(x, 8, z); city.add(base);
    const dome = new THREE.Mesh(new THREE.SphereGeometry(16, 48, 24, 0, Math.PI * 2, 0, Math.PI / 2), tile); dome.position.set(x, 16, z); dome.scale.y = 1.25; city.add(dome);
    const cap = new THREE.Mesh(new THREE.SphereGeometry(16.3, 48, 12, 0, Math.PI * 2, 0, .5), SNOW); cap.position.set(x, 16, z); cap.scale.y = 1.25; city.add(cap);
    for (const s of [-1, 1]) { const mn = new THREE.Mesh(new THREE.CylinderGeometry(2.2, 2.8, 52, 24), std(0xcdb995)); mn.position.set(x + s * 30, 26, z + 20); city.add(mn);
      const mt = new THREE.Mesh(new THREE.ConeGeometry(3, 7, 24), tile); mt.position.set(x + s * 30, 55, z + 20); city.add(mt); }
  });
  return city;
}

/* ---------- construction site (placed far from the city, at SITE) ---------- */
export const SITE = new THREE.Vector3(3000, 0, 0);
function signTex() {
  const c = document.createElement('canvas'); c.width = 512; c.height = 256; const g = c.getContext('2d');
  g.fillStyle = '#c3262e'; g.fillRect(0, 0, 512, 256); g.strokeStyle = '#f4f0e8'; g.lineWidth = 12; g.strokeRect(14, 14, 484, 228);
  g.fillStyle = '#f7f3ea'; g.font = '900 104px Inter, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('ДО ВЕСНЫ', 256, 132, 430);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
export function buildSite() {
  const s = new THREE.Group(); s.position.copy(SITE); const r = rng(31);
  const ground = new THREE.Mesh(new THREE.CircleGeometry(400, 64), SNOW); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; ground.userData.vz = 'Снег'; s.add(ground);
  // fence of corrugated boards, a little uneven
  const fenceMat = std(0x4a5d78, { metalness: 1, roughness: .55 });
  for (let i = 0; i < 44; i++) { const a = i / 44 * Math.PI * 2; if ((a > 1.1 && a < 1.5) || i % 9 === 4 || i % 13 === 7) continue;   // gaps: missing boards
    const rr = 28 + (r() - .5) * .9, lean = (r() - .5) * .09;
    const p = new THREE.Mesh(new THREE.BoxGeometry(3.9, 2.2 + r() * .1, .06), fenceMat); p.position.set(Math.cos(a) * rr, 1.1, Math.sin(a) * rr); p.rotation.set(lean, -a + Math.PI / 2 + (r() - .5) * .12, (r() - .5) * .03); p.castShadow = true; p.userData.vz = 'Забор'; s.add(p); (s.userData.fence ||= []).push(p);
    const cap = new THREE.Mesh(new THREE.BoxGeometry(3.9, .08, .2), SNOW); cap.position.set(p.position.x, 2.25, p.position.z); cap.rotation.copy(p.rotation); s.add(cap); }
  // tower crane
  const crane = new THREE.Group(); crane.userData.vz = 'Кран'; crane.position.set(-16, 0, -14);
  const yel = std(0xd9a21b, { metalness: 1, roughness: .5 });
  const H = 38;
  for (const [x, z] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const c = new THREE.Mesh(new THREE.BoxGeometry(.18, H, .18), yel); c.position.set(x * .9, H / 2, z * .9); crane.add(c); }
  for (let y = 0; y < H; y += 2.4) for (let k = 0; k < 4; k++) { const br = new THREE.Mesh(new THREE.CylinderGeometry(.05, .05, 2.6, 6), yel);
    const a = k * Math.PI / 2; br.position.set(Math.cos(a) * .9, y + 1.2, Math.sin(a) * .9); br.rotation.set(0, -a, .72 * (k % 2 ? 1 : -1)); br.rotateY(Math.PI / 2); crane.add(br); }
  const jib = new THREE.Mesh(new THREE.BoxGeometry(40, 1.1, 1.1), yel); jib.position.set(12, H + .6, 0); crane.add(jib);
  const cj = new THREE.Mesh(new THREE.BoxGeometry(12, .9, 1.4), yel); cj.position.set(-8, H + .5, 0); crane.add(cj);
  const cw = new THREE.Mesh(new RoundedBoxGeometry(3, 2.2, 2, 2, .1), std(0x6b7280)); cw.position.set(-12.5, H - .6, 0); crane.add(cw);
  const cab = new THREE.Mesh(new RoundedBoxGeometry(2.2, 2, 2.2, 2, .12), std(0xe9edf3, { emissive: 0x334466, emissiveIntensity: .3 })); cab.position.set(1.4, H - 1.2, 0); crane.add(cab);
  const top = new THREE.Mesh(new THREE.ConeGeometry(1.1, 6, 4), yel); top.position.y = H + 4; crane.add(top);
  const cable = new THREE.Mesh(new THREE.CylinderGeometry(.03, .03, 22, 6), std(0x222831)); cable.position.set(20, H - 11, 0); crane.add(cable);
  const hook = new THREE.Mesh(new RoundedBoxGeometry(.7, .9, .5, 2, .08), std(0xd9a21b)); hook.position.set(20, H - 22.5, 0); crane.add(hook); crane.userData.hook = hook; crane.userData.cable = cable;
  const snowJib = new THREE.Mesh(new THREE.BoxGeometry(40, .15, 1.15), SNOW); snowJib.position.set(12, H + 1.2, 0); crane.add(snowJib);
  // cold floodlight on the crane, aimed at the plot
  const flood = new THREE.SpotLight(0xbcd4ff, 2600, 120, .55, .6, 1.6); flood.position.set(1, H - 3, 1.5); flood.castShadow = true; flood.shadow.mapSize.set(1024, 1024);
  flood.target.position.set(18, 0, 16); crane.add(flood); crane.add(flood.target); crane.userData.flood = flood;
  const beam = new THREE.Mesh(new THREE.ConeGeometry(14, 38, 32, 1, true), new THREE.MeshBasicMaterial({ color: 0x7fb0ff, transparent: true, opacity: .05, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
  beam.position.set(9, H / 2 - 2, 8); beam.lookAt(new THREE.Vector3(1, H - 3, 1.5)); beam.rotateX(-Math.PI / 2); crane.add(beam);
  crane.add(glowPoints([1, H - 3, 1.5, 0, H + 7, 0, 32, H + .6, 0], 0xcfe3ff, 4));
  s.add(crane); s.userData.crane = crane;
  // site cabin with one warm window
  const cabin = new THREE.Mesh(new RoundedBoxGeometry(6, 2.6, 2.4, 2, .1), std(0x2d4a6b, { metalness: 1, roughness: .5 })); cabin.position.set(14, 1.3, -18); cabin.rotation.y = -.5; cabin.userData.vz = 'Бытовка'; s.add(cabin);
  const cRoof = new THREE.Mesh(new THREE.BoxGeometry(6.2, .25, 2.6), SNOW); cRoof.position.set(14, 2.72, -18); cRoof.rotation.y = -.5; s.add(cRoof);
  // pallets with snow, a pile of rebar
  for (let i = 0; i < 4; i++) { const p = new THREE.Mesh(new THREE.BoxGeometry(1.2, .9, 1), std(0x9fb0c8)); p.position.set(-6 + i * 1.5, .45, -20 + (r() - .5)); p.rotation.y = (r() - .5) * .3; s.add(p);
    const sn = new THREE.Mesh(new THREE.BoxGeometry(1.25, .12, 1.05), SNOW); sn.position.set(p.position.x, .96, p.position.z); sn.rotation.y = p.rotation.y; s.add(sn); }
  // the sign on a post, pivoting at its base (falls at 8.4 s)
  const sign = new THREE.Group(); sign.userData.vz = 'Табличка «ДО ВЕСНЫ»'; sign.position.set(6, 0, 18);
  for (const px of [-.55, .55]) { const post = new THREE.Mesh(new THREE.CylinderGeometry(.05, .06, 2.1, 16), std(0x5b6270, { metalness: 1, roughness: .5 })); post.position.set(px, 1.05, -.09); post.castShadow = true; sign.add(post); }
  const board = new THREE.Mesh(new RoundedBoxGeometry(1.6, .8, .05, 2, .015), [std(0xc3262e), std(0xc3262e), std(0xc3262e), std(0xc3262e), new THREE.MeshStandardMaterial({ map: signTex(), roughness: .6 }), std(0x8e1d23)]);
  board.position.y = 2.0; board.castShadow = true; sign.add(board);
  const bsn = new THREE.Mesh(new THREE.BoxGeometry(1.62, .06, .1), SNOW); bsn.position.y = 2.43; sign.add(bsn);
  s.add(sign); s.userData.sign = sign;
  // man in a puffer jacket, waving "later"
  const man = new THREE.Group(); man.userData.vz = 'Человек в куртке'; man.position.set(7.7, 0, 17.4); man.rotation.y = -.35;   // stands by the sign, in the close shot, facing us
  const jacket = std(0x1d2f4d, { roughness: .7 }), pants = std(0x1a1d24), skin = std(0xb8896b), hat = std(0x8a2a2f);
  const legL = new THREE.Mesh(new THREE.CapsuleGeometry(.11, .7, 6, 12), pants); legL.position.set(-.13, .48, 0); man.add(legL);
  const legR = legL.clone(); legR.position.x = .13; man.add(legR);
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(.27, .5, 8, 16), jacket); body.position.y = 1.22; body.scale.z = .8; man.add(body);
  const head = new THREE.Mesh(new THREE.SphereGeometry(.13, 32, 16), skin); head.position.y = 1.72; man.add(head);
  const cap = new THREE.Mesh(new THREE.SphereGeometry(.14, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), hat); cap.position.y = 1.74; man.add(cap);
  const armL = new THREE.Group(); armL.position.set(-.3, 1.45, 0); const al = new THREE.Mesh(new THREE.CapsuleGeometry(.08, .5, 6, 12), jacket); al.position.y = -.3; armL.add(al); armL.rotation.z = -.15; man.add(armL);
  const armR = new THREE.Group(); armR.position.set(.3, 1.45, 0); const ar = new THREE.Mesh(new THREE.CapsuleGeometry(.08, .5, 6, 12), jacket); ar.position.y = .3; armR.add(ar);
  const hand = new THREE.Mesh(new THREE.SphereGeometry(.07, 16, 12), skin); hand.position.y = .62; armR.add(hand); man.add(armR);
  const boot = std(0x2b2018, { roughness: .8 }), knit = std(0xd9c9a3, { roughness: .95 });
  for (const bx of [-.13, .13]) { const b = new THREE.Mesh(new THREE.CapsuleGeometry(.12, .12, 6, 12), boot); b.rotation.x = Math.PI / 2; b.position.set(bx, .1, .05); man.add(b); }
  const scarf = new THREE.Mesh(new THREE.TorusGeometry(.13, .05, 10, 24), hat); scarf.rotation.x = Math.PI / 2; scarf.position.y = 1.56; man.add(scarf);
  const tail = new THREE.Mesh(new THREE.BoxGeometry(.09, .32, .03), hat); tail.position.set(.08, 1.4, .2); tail.rotation.z = .15; man.add(tail);
  const hood = new THREE.Mesh(new THREE.TorusGeometry(.2, .07, 10, 24, Math.PI * 1.2), std(0x7a6a55, { roughness: 1 })); hood.position.set(0, 1.62, -.12); hood.rotation.set(Math.PI / 2 + .4, 0, -Math.PI * .1); man.add(hood);
  const pom = new THREE.Mesh(new THREE.SphereGeometry(.055, 16, 12), knit); pom.position.y = 1.89; man.add(pom);
  const band = new THREE.Mesh(new THREE.CylinderGeometry(.145, .145, .05, 32), knit); band.position.y = 1.76; man.add(band);
  hand.material = hat; const mL = new THREE.Mesh(new THREE.SphereGeometry(.075, 16, 12), hat); mL.position.y = -.62; armL.add(mL);
  const zip = new THREE.Mesh(new THREE.BoxGeometry(.015, .55, .01), std(0x9aa3b0, { metalness: 1, roughness: .3 })); zip.position.set(0, 1.2, .22); man.add(zip);
  for (const y of [1.0, 1.2, 1.4]) { const q = new THREE.Mesh(new THREE.TorusGeometry(.265, .012, 6, 32), jacket); q.rotation.x = Math.PI / 2; q.scale.set(1, .8, 1); q.position.y = y; man.add(q); }
  man.traverse(o => { if (o.isMesh) o.castShadow = true; }); man.userData.armR = armR; s.add(man); s.userData.man = man;
  // footprints leading to the man
  for (let i = 0; i < 16; i++) { const f = new THREE.Mesh(new THREE.CircleGeometry(.12, 16), std(0xb7c3d6)); f.rotation.x = -Math.PI / 2; f.position.set(7.7 + i * .45 + (i % 2) * .18, .02, 17.4 - i * .4); s.add(f); (s.userData.fence ||= []).push(f); }
  // warm glow ring for the house moment (snow "melts" around it)
  const wc = document.createElement('canvas'); wc.width = wc.height = 128; const wg = wc.getContext('2d'); const wr = wg.createRadialGradient(64, 64, 0, 64, 64, 64);
  wr.addColorStop(0, '#fff'); wr.addColorStop(.45, '#999'); wr.addColorStop(1, '#000'); wg.fillStyle = wr; wg.fillRect(0, 0, 128, 128);
  const warm = new THREE.Mesh(new THREE.CircleGeometry(12, 64), new THREE.MeshBasicMaterial({ color: 0xffa64d, alphaMap: new THREE.CanvasTexture(wc), transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
  warm.rotation.x = -Math.PI / 2; warm.position.set(18, .04, 16); s.add(warm); s.userData.warm = warm;
  return s;
}

/** sign fall (gravity, a bounce, settle) and the man's wave, from time t */
export function updateSite(s, t) {
  const sign = s.userData.sign, tf = 8.4;
  if (t < tf) sign.rotation.x = -Math.min(.06, Math.max(0, (t - 7.8)) * .1) + Math.sin(t * 7) * .004 * (t > 6);
  else { const k = t - tf; let a = .5 * 9.8 / 2.2 * k * k; if (a > Math.PI / 2) { const kk = k - Math.sqrt(Math.PI / 2 * 2 * 2.2 / 9.8); a = Math.PI / 2 - Math.abs(Math.sin(kk * 11)) * .18 * Math.exp(-kk * 5); } sign.rotation.x = -Math.min(Math.PI / 2, a); }
  const arm = s.userData.man.userData.armR; const w = prog(t, 5.6, 6.0) * (1 - prog(t, 8.0, 8.3));
  arm.rotation.z = -(.2 + 2.4 * eo3(w)) + Math.sin((t - 5.6) * 9) * .45 * w;   // dismissive wave
  arm.rotation.x = .2 * w;
  const late = t >= 12.9;                           // once the house stands: no fence through it, the man has gone home
  s.userData.fence.forEach(p => { p.visible = !late; }); s.userData.man.visible = !late;
  const crane = s.userData.crane; crane.userData.hook.position.x = 20 + Math.sin(t * .8) * .25;
}
