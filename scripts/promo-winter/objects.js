import * as THREE from 'three';
import { clamp, prog, eo3, eob, bounce, lerp, rng } from './util.js';

const EDGE = 0x00A3FF;
const mat = (c, e = 0x03163f, o = {}) => new THREE.MeshStandardMaterial({ color: c, metalness: .55, roughness: .38, emissive: e, transparent: true, ...o });
function piece(geo, color, edge = EDGE, emissive) {
  const m = new THREE.Mesh(geo, mat(color, emissive));
  const l = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 20), new THREE.LineBasicMaterial({ color: edge, transparent: true }));
  m.add(l); m.userData.lines = l; return m;
}
function setOpacity(m, o) { m.material.opacity = o * (m.userData.base ?? 1); if (m.userData.lines) m.userData.lines.material.opacity = o; }

/* ---------- House ---------- */
export function buildHouse() {
  const g = new THREE.Group(); const W = 2.2, D = 1.7, H = .9, T = .1;
  const items = [];
  const add = (mesh, pos, start, dur = .5, rot = [0, 0, 0], from) => {
    mesh.position.set(...pos); mesh.rotation.set(...rot);
    const r = rng(items.length * 97 + 3);
    items.push({ mesh, pos: new THREE.Vector3(...pos), rot, start, dur, off: from ? new THREE.Vector3(...from) : new THREE.Vector3((r() - .5) * 5, 2 + r() * 3, (r() - .5) * 5) });
    g.add(mesh); return mesh;
  };
  const wall = 0x153f94, slab = 0x0d3a8c, roof = 0x0c46d6;
  add(piece(new THREE.BoxGeometry(W + .3, .12, D + .3), slab), [0, .06, 0], .15, .55);
  const walls = (y, s) => {
    add(piece(new THREE.BoxGeometry(W, H, T), wall), [0, y, D / 2], s, .5);
    add(piece(new THREE.BoxGeometry(W, H, T), wall), [0, y, -D / 2], s + .12, .5);
    add(piece(new THREE.BoxGeometry(T, H, D - T), wall), [W / 2, y, 0], s + .24, .5);
    add(piece(new THREE.BoxGeometry(T, H, D - T), wall), [-W / 2, y, 0], s + .36, .5);
  };
  walls(.12 + H / 2, .7);
  add(piece(new THREE.BoxGeometry(W + .14, .1, D + .14), slab), [0, .12 + H + .05, 0], 1.3, .45);
  walls(.22 + H + H / 2, 1.5);
  const ry = .22 + 2 * H, rise = .72, half = D / 2 + .16, sl = Math.hypot(half, rise), ang = Math.atan2(rise, half);
  const rf = () => new THREE.BoxGeometry(W + .34, .07, sl);
  add(piece(rf(), roof, 0x6fd0ff, 0x001e66), [0, ry + rise / 2 + .02, half / 2], 2.05, .5, [ang, 0, 0]);
  add(piece(rf(), roof, 0x6fd0ff, 0x001e66), [0, ry + rise / 2 + .02, -half / 2], 2.2, .5, [-ang, 0, 0]);
  const tri = new THREE.Shape(); tri.moveTo(-D / 2, 0); tri.lineTo(D / 2, 0); tri.lineTo(0, rise); tri.closePath();
  for (const sx of [1, -1]) add(piece(new THREE.ExtrudeGeometry(tri, { depth: .08, bevelEnabled: false }), wall), [sx * (W / 2 - .02) + (sx > 0 ? 0 : -.08), ry, 0], 2.35 + (sx < 0) * .1, .45, [0, Math.PI / 2, 0]);
  // windows & door glow
  const wins = [];
  const win = (x, y, s) => { const m = piece(new THREE.BoxGeometry(.4, .4, .03), 0x39b6ff, 0xbfeaff, 0x1c8cff); m.userData.base = 1; wins.push(m); add(m, [x, y, D / 2 + .06], s, .35); };
  win(-.62, .12 + H / 2 + .05, 2.5); win(.62, .12 + H / 2 + .05, 2.58); win(-.62, .22 + H + H / 2, 2.66); win(0, .22 + H + H / 2, 2.72); win(.62, .22 + H + H / 2, 2.78);
  const door = piece(new THREE.BoxGeometry(.34, .62, .03), 0x1a6cff, 0xbfeaff, 0x0a3fcf); wins.push(door); add(door, [0, .12 + .31, D / 2 + .06], 2.55, .35);
  // ground ring + grid
  const ring = new THREE.Mesh(new THREE.RingGeometry(2.15, 2.2, 96), new THREE.MeshBasicMaterial({ color: 0x1b6bff, transparent: true, side: THREE.DoubleSide })); ring.rotation.x = -Math.PI / 2; ring.position.y = .005; g.add(ring);
  const grid = new THREE.GridHelper(4.4, 22, 0x0047ff, 0x0b2a73); grid.material.transparent = true; grid.material.opacity = .45; g.add(grid);
  g.userData = { items, wins, ring, grid };
  return g;
}
/** t0 = time house begins assembling; glow 0..1 boosts windows */
export function updateHouse(g, t, t0, glow = 0) {
  const { items, wins, ring, grid } = g.userData;
  const rp = clamp((t - t0) / .6);
  ring.material.opacity = rp * .9; grid.material.opacity = rp * .45; ring.scale.setScalar(.6 + .4 * eo3(rp));
  for (const it of items) {
    const p = clamp((t - t0 - it.start) / it.dur), e = eo3(p), s = Math.max(.001, eob(p));
    it.mesh.visible = p > 0;
    it.mesh.position.copy(it.pos).addScaledVector(it.off, 1 - e);
    it.mesh.rotation.set(it.rot[0] + (1 - e) * 1.6, it.rot[1] + (1 - e) * 2.2, it.rot[2]);
    it.mesh.scale.setScalar(.2 + .8 * Math.min(1.08, s));
    setOpacity(it.mesh, clamp(p * 2.2));
  }
  for (const w of wins) w.material.emissiveIntensity = 1 + glow * 2.2;
}

/* ---------- Materials ---------- */
let _aer, _bag;
function aeratedTex() {                               // gas block: fine pores in warm grey-white
  if (_aer) return _aer; const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'); const r = rng(5);
  g.fillStyle = '#e4e2dc'; g.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 2600; i++) { const x = r() * 256, y = r() * 256, s = .6 + r() * 2.2; g.fillStyle = `rgba(${90 + r() * 40},${90 + r() * 40},${95 + r() * 40},${.25 + r() * .45})`; g.beginPath(); g.arc(x, y, s, 0, 7); g.fill(); }
  _aer = new THREE.CanvasTexture(c); _aer.colorSpace = THREE.SRGBColorSpace; return _aer;
}
function bagTex() {                                   // cement bag: kraft paper, blue band, label
  if (_bag) return _bag; const c = document.createElement('canvas'); c.width = 256; c.height = 384; const g = c.getContext('2d'); const r = rng(9);
  g.fillStyle = '#d9c7a3'; g.fillRect(0, 0, 256, 384); for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(120,95,60,${r() * .12})`; g.fillRect(r() * 256, r() * 384, 1 + r() * 3, 1); }
  g.fillStyle = '#0a47e8'; g.fillRect(0, 130, 256, 120); g.fillStyle = '#fff'; g.font = '900 46px Inter, sans-serif'; g.textAlign = 'center'; g.fillText('ЦЕМЕНТ', 128, 185, 230); g.font = '800 40px Inter, sans-serif'; g.fillText('М500', 128, 232);
  g.fillStyle = '#0a2a8a'; g.font = '900 34px Inter, sans-serif'; g.fillText('BMG', 128, 320);
  _bag = new THREE.CanvasTexture(c); _bag.colorSpace = THREE.SRGBColorSpace; return _bag;
}
export function buildMaterial(kind) {
  const g = new THREE.Group();
  if (kind === 'block') {                             // a small stack of four gas blocks with pores and mortar gaps
    const m = new THREE.MeshStandardMaterial({ map: aeratedTex(), color: 0xffffff, roughness: .95, emissive: 0x1b2a4a, emissiveIntensity: .35, transparent: true });
    for (let i = 0; i < 4; i++) { const b = new THREE.Mesh(new THREE.BoxGeometry(.46, .23, .5), m); b.position.set((i % 2 - .5) * .48, (Math.floor(i / 2) - .5) * .245, 0); g.add(b); }
  }
  if (kind === 'cement') {
    const bag = new THREE.Mesh(new THREE.CapsuleGeometry(.24, .5, 8, 24), new THREE.MeshStandardMaterial({ map: bagTex(), roughness: .85, emissive: 0x2a2010, emissiveIntensity: .4, transparent: true }));
    bag.scale.set(1.25, 1, .62); g.add(bag);
  }
  if (kind === 'rebar') {
    const cyl = new THREE.CylinderGeometry(.04, .04, 1.35, 10);
    for (let i = 0; i < 7; i++) { const m = new THREE.Mesh(cyl, mat(0x58b4ff, 0x0b3a88)); m.rotation.z = Math.PI / 2; m.position.set(0, ((i % 3) - 1) * .1 + (i > 2 ? .05 : -.05), (Math.floor(i / 3) - .5) * .12); g.add(m); }
    for (const x of [-.4, .4]) { const b = new THREE.Mesh(new THREE.BoxGeometry(.05, .34, .34), mat(0xffffff, 0x445577)); b.position.x = x; g.add(b); }
  }
  if (kind === 'insul') {   // mineral wool roll in yellow film
    const roll = new THREE.Mesh(new THREE.CylinderGeometry(.34, .34, .9, 48), mat(0xf2c94c, 0x5a3c00)); roll.rotation.z = Math.PI / 2; g.add(roll);
    for (const x of [-.32, .32]) { const b = new THREE.Mesh(new THREE.CylinderGeometry(.345, .345, .06, 48), mat(0x0a47e8, 0x0a2ea0)); b.rotation.z = Math.PI / 2; b.position.x = x; g.add(b); }
    const sp = new THREE.Mesh(new THREE.TorusGeometry(.2, .02, 8, 48), mat(0xfff1c2, 0x6a5000)); sp.rotation.y = Math.PI / 2; sp.position.x = .46; g.add(sp);
  }
  if (kind === 'roof') {
    g.add(piece(new THREE.BoxGeometry(1.25, .05, .9), 0x1a5bff, 0x9fdcff, 0x0a2fb5));
    for (let i = -5; i <= 5; i++) { const r = new THREE.Mesh(new THREE.BoxGeometry(.07, .08, .9), mat(0x3e82ff, 0x0f3ad0)); r.position.set(i * .11, .05, 0); g.add(r); }
  }
  g.userData.kind = kind; return g;
}
export function setGroupOpacity(g, o) { g.traverse(c => { if (c.material) c.material.opacity = o; }); }

/* ---------- Basket: a real shopping basket in brand blue (slats, rims, handle with grip, BMG plate, frosted lid) ---------- */
function plateTex() {
  const c = document.createElement('canvas'); c.width = 256; c.height = 128; const g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 256, 128); gr.addColorStop(0, '#0a3fd8'); gr.addColorStop(1, '#35bdff'); g.fillStyle = gr; g.fillRect(0, 0, 256, 128);
  g.strokeStyle = '#fff'; g.lineWidth = 6; g.strokeRect(6, 6, 244, 116);
  [[34, 70, 30], [52, 56, 44], [70, 42, 58]].forEach(([x, y, h]) => { g.fillStyle = '#bfeaff'; g.fillRect(x, y, 12, h); });
  g.fillStyle = '#fff'; g.font = '900 64px Inter, sans-serif'; g.textBaseline = 'middle'; g.fillText('BMG', 98, 68, 140);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
export function buildBasket() {
  const g = new THREE.Group(); const body = new THREE.Group(); g.add(body);
  const R1 = 1.05, R0 = .74, H = .9;
  const blue = new THREE.MeshPhysicalMaterial({ color: 0x0b3fb8, metalness: .15, roughness: .32, clearcoat: 1, clearcoatRoughness: .12, emissive: 0x041a5a });
  const metal = new THREE.MeshStandardMaterial({ color: 0xcfe4ff, metalness: 1, roughness: .28 });
  const bottom = new THREE.Mesh(new THREE.CylinderGeometry(R0, R0 - .03, .06, 48), blue); bottom.position.y = -H / 2; body.add(bottom);
  const N = 26, slatLen = Math.hypot(H, R1 - R0), tilt = Math.atan2(R1 - R0, H);
  for (let i = 0; i < N; i++) {                       // slats lean outward like a real basket wall
    const a = i / N * Math.PI * 2, r = (R0 + R1) / 2;
    const sl = new THREE.Mesh(new THREE.BoxGeometry(.075, slatLen, .035), blue);
    sl.position.set(Math.cos(a) * r, 0, Math.sin(a) * r); sl.rotation.y = -a + Math.PI / 2; sl.rotateX(tilt); body.add(sl);
  }
  for (const [f, th] of [[0, .035], [.5, .03], [1, .06]]) {  // bottom, middle and top rims
    const rim = new THREE.Mesh(new THREE.TorusGeometry(lerp(R0, R1, f), th, 12, 72), f === 1 ? metal : blue);
    rim.rotation.x = Math.PI / 2; rim.position.y = lerp(-H / 2, H / 2, f); body.add(rim);
  }
  const plate = new THREE.Mesh(new THREE.PlaneGeometry(.62, .31), new THREE.MeshStandardMaterial({ map: plateTex(), roughness: .35, emissive: 0xffffff, emissiveMap: plateTex(), emissiveIntensity: .35 }));
  plate.position.set(0, .05, (R0 + R1) / 2 + .04); plate.rotation.x = tilt; body.add(plate);
  const handle = new THREE.Mesh(new THREE.TorusGeometry(R1, .045, 14, 64, Math.PI), metal); handle.position.y = H / 2; body.add(handle);
  const grip = new THREE.Mesh(new THREE.CylinderGeometry(.075, .075, .55, 20), new THREE.MeshStandardMaterial({ color: 0x1b6bff, roughness: .6, emissive: 0x0a2a8a }));
  grip.rotation.z = Math.PI / 2; grip.position.y = H / 2 + R1; body.add(grip);
  const lid = new THREE.Mesh(new THREE.CylinderGeometry(R1 + .03, R1 + .03, .05, 64), new THREE.MeshPhysicalMaterial({ color: 0x8fd4ff, metalness: .1, roughness: .18, clearcoat: 1, transparent: true, opacity: .55, emissive: 0x0a3fd8, emissiveIntensity: .5 }));
  lid.position.y = H / 2; g.add(lid);
  const lidEdge = new THREE.Mesh(new THREE.TorusGeometry(R1 + .04, .03, 10, 72), new THREE.MeshStandardMaterial({ color: 0xbfeaff, emissive: 0x35bdff, emissiveIntensity: 1.4 }));
  lidEdge.rotation.x = Math.PI / 2; lidEdge.position.y = H / 2; g.add(lidEdge);
  g.userData = { body, lid, lidEdge, handle, H };
  return g;
}

/* ---------- Orbit particles ---------- */
export function buildParticles(n = 90) {
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  const dc = document.createElement('canvas'); dc.width = dc.height = 64; const dg = dc.getContext('2d'); const rg = dg.createRadialGradient(32, 32, 0, 32, 32, 32);
  rg.addColorStop(0, '#fff'); rg.addColorStop(.3, 'rgba(160,220,255,.9)'); rg.addColorStop(1, 'rgba(0,120,255,0)'); dg.fillStyle = rg; dg.fillRect(0, 0, 64, 64);
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({ map: new THREE.CanvasTexture(dc), color: 0x7fd6ff, size: .16, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }));
  const r = rng(11); pts.userData.seeds = Array.from({ length: n }, () => ({ a: r() * 6.28, rad: 1.5 + r() * 1.4, y: (r() - .5) * 2.4, sp: .6 + r() * 1.4 }));
  return pts;
}
export function updateParticles(p, t, a, b) {
  const pos = p.geometry.attributes.position; const s = p.userData.seeds;
  s.forEach((q, i) => { const ang = q.a + t * q.sp; pos.setXYZ(i, Math.cos(ang) * q.rad, q.y + Math.sin(t * 2 + i) * .15, Math.sin(ang) * q.rad); });
  pos.needsUpdate = true; p.material.opacity = prog(t, a, a + .5) * (1 - prog(t, b - .4, b));
}
export { bounce };
