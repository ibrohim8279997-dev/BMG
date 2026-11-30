/** Floor plans from what the visitor entered: their rooms (type, floor, length x width) for a house or a flat, and the
 *  apartment mix for a residential complex (sections, a corridor and a stair / lift core per section, flats per floor,
 *  each with its typical rooms). Pure geometry, no three.js: interior.ts furnishes and draws the result. */
import { apartmentRooms, areaOf, type ComplexMix, type Room as InRoom, type RoomType } from '../program';
import { furnishRooms, type FloorPlan, type Kind, type Rect, type Room, type Seg } from './interior';
import { WALL_T, type Grid } from './shell';

/** Labels drawn on the floor plan (translated by the page). */
export type Names = { room: Partial<Record<RoomType, string>>; free: string; core: string; corridor: string; apt: string; unit: string; m: string; dec: string };
export type Program = { rooms?: InRoom[]; mix?: ComplexMix; names?: Names };

const KIND: Record<RoomType, Kind> = {
  living: 'living', bedroom: 'bed', kids: 'kids', office: 'study', kitchen: 'kitchen', bathroom: 'bath', toilet: 'toilet',
  hall: 'hall', dressing: 'dressing', utility: 'utility', storage: 'storage', garage: 'garage',
};
type Box = { x0: number; z0: number; x1: number; z1: number };
const EPS = 1e-6, GAP = 0.85;
let dec = ',';
const num = (v: number) => (Math.round(v * 10) / 10).toString().replace('.', dec);

/** Squarified treemap: every item gets a rectangle of its share of the area, as close to square as the row allows. */
export function treemap<T>(items: { v: T; a: number }[], R: Box): { v: T; r: Box }[] {
  const total = items.reduce((s, x) => s + Math.max(0, x.a), 0), out: { v: T; r: Box }[] = [];
  if (total <= 0) return out;
  const k = ((R.x1 - R.x0) * (R.z1 - R.z0)) / total;
  let rest = items.filter((x) => x.a > 0).map((x) => ({ v: x.v, a: x.a * k })).sort((a, b) => b.a - a.a);
  const box = { ...R };
  const worst = (row: { a: number }[], w: number) => {
    const s = row.reduce((t, x) => t + x.a, 0), mx = Math.max(...row.map((x) => x.a)), mn = Math.min(...row.map((x) => x.a));
    return Math.max((w * w * mx) / (s * s), (s * s) / (w * w * mn));
  };
  while (rest.length) {
    const bw = box.x1 - box.x0, bd = box.z1 - box.z0, wide = bw >= bd, w = Math.min(bw, bd);
    let n = 1;
    while (n < rest.length && worst(rest.slice(0, n + 1), w) <= worst(rest.slice(0, n), w)) n++;
    const row = rest.slice(0, n); rest = rest.slice(n);
    const s = row.reduce((t, x) => t + x.a, 0), last = !rest.length;
    if (wide) {   // a column on the left, items stacked along z
      const t = last ? bw : s / bd; let z = box.z0;
      row.forEach((it, i) => { const z1 = i === row.length - 1 ? box.z1 : z + it.a / t; out.push({ v: it.v, r: { x0: box.x0, x1: box.x0 + t, z0: z, z1 } }); z = z1; });
      box.x0 += t;
    } else {   // a row at the back, items side by side along x
      const t = last ? bd : s / bw; let x = box.x0;
      row.forEach((it, i) => { const x1 = i === row.length - 1 ? box.x1 : x + it.a / t; out.push({ v: it.v, r: { x0: x, x1, z0: box.z0, z1: box.z0 + t } }); x = x1; });
      box.z0 += t;
    }
  }
  return out;
}

/** Moves inner partition lines off the window openings (1.2 m windows centred on the grid), so no wall cuts a window. */
function snap(rooms: Box[], g: Grid, B: Box) {
  const move = (v: number, cs: number[], lo: number, hi: number) => {
    for (const c of cs) if (Math.abs(v - c) < 0.75) { const a = c - 0.75, b = c + 0.75, to = v < c ? a : b; return to > lo + 0.9 && to < hi - 0.9 ? to : v < c ? b : a; }
    return v;
  };
  const xs = new Set<number>(), zs = new Set<number>();
  rooms.forEach((r) => { [r.x0, r.x1].forEach((x) => { if (x > B.x0 + EPS && x < B.x1 - EPS) xs.add(x); }); [r.z0, r.z1].forEach((z) => { if (z > B.z0 + EPS && z < B.z1 - EPS) zs.add(z); }); });
  const mx = new Map([...xs].map((x) => [x, move(x, g.xs, B.x0, B.x1)])), mz = new Map([...zs].map((z) => [z, move(z, g.zs, B.z0, B.z1)]));
  rooms.forEach((r) => { r.x0 = mx.get(r.x0) ?? r.x0; r.x1 = mx.get(r.x1) ?? r.x1; r.z0 = mz.get(r.z0) ?? r.z0; r.z1 = mz.get(r.z1) ?? r.z1; });
}

type Edge = { a: number; b: number; seg: Seg; len: number };
/** Shared walls between neighbouring rectangles. */
function edges(rs: Box[]): Edge[] {
  const out: Edge[] = [];
  for (let a = 0; a < rs.length; a++) for (let b = a + 1; b < rs.length; b++) {
    const A = rs[a], Bx = rs[b];
    for (const [x, P, Q] of [[A.x1, A, Bx], [A.x0, Bx, A]] as const) if (Math.abs(P.x1 - Q.x0) < 1e-3) {
      const z0 = Math.max(P.z0, Q.z0), z1 = Math.min(P.z1, Q.z1); if (z1 - z0 > 0.05) out.push({ a, b, seg: [x, z0, x, z1], len: z1 - z0 });
    }
    for (const [z, P, Q] of [[A.z1, A, Bx], [A.z0, Bx, A]] as const) if (Math.abs(P.z1 - Q.z0) < 1e-3) {
      const x0 = Math.max(P.x0, Q.x0), x1 = Math.min(P.x1, Q.x1); if (x1 - x0 > 0.05) out.push({ a, b, seg: [x0, z, x1, z], len: x1 - x0 });
    }
  }
  return out;
}
/** Splits a wall segment around a door gap (or keeps it whole). Doors sit near a corner, as built: furniture keeps the long wall. */
function withDoor(s: Seg, door: boolean, reserve: Rect[]): Seg[] {
  const [x1, z1, x2, z2] = s, alongX = z1 === z2, len = alongX ? x2 - x1 : z2 - z1;
  if (!door || len < GAP + 0.2) return [s];
  const to = alongX ? x2 : z2, c = len > 2.2 ? to - 0.15 - GAP / 2 : to - len / 2, g0 = c - GAP / 2, g1 = c + GAP / 2;
  reserve.push(alongX ? [g0 - 0.15, z1 - 0.7, g1 + 0.15, z1 + 0.7] : [x1 - 0.7, g0 - 0.15, x1 + 0.7, g1 + 0.15]);
  const out: Seg[] = [];
  if (alongX) { if (g0 - x1 > 0.05) out.push([x1, z1, g0, z1]); if (x2 - g1 > 0.05) out.push([g1, z1, x2, z1]); }
  else { if (g0 - z1 > 0.05) out.push([x1, z1, x1, g0]); if (z2 - g1 > 0.05) out.push([x1, g1, x1, z2]); }
  return out;
}
/** Doors along a spanning tree grown from `start`, halls and living rooms first: every room is reachable, no door is spare. */
function doorTree(rooms: Room[], es: Edge[], start: number) {
  const hub = (i: number) => ['hall', 'living', 'studio', 'corridor', 'free'].includes(rooms[i].kind);
  const seen = new Set([start]), doors = new Set<Edge>(), queue = [start];
  while (queue.length) {
    queue.sort((a, b) => Number(hub(b)) - Number(hub(a)));
    const i = queue.shift()!;
    for (const e of es.filter((x) => (x.a === i || x.b === i) && x.len >= GAP + 0.2).sort((p, q) => q.len - p.len)) {
      const j = e.a === i ? e.b : e.a; if (seen.has(j)) continue;
      seen.add(j); doors.add(e); queue.push(j);
    }
  }
  return doors;
}

/** One storey of a house or flat from the visitor's rooms on it. `floor` is the program's floor (0 = basement). */
export function planRooms(list: InRoom[], g: Grid, L: number, W: number, entry: [number, number] | null, names?: Names): FloorPlan {
  const ix = L / 2 - WALL_T, iz = W / 2 - WALL_T, B: Box = { x0: -ix, z0: -iz, x1: ix, z1: iz };
  const inner = 4 * ix * iz, want = list.reduce((s, r) => s + areaOf(r), 0);
  const items: { v: InRoom | null; a: number }[] = list.map((r) => ({ v: r, a: areaOf(r) }));
  if (want < inner * 0.94) items.push({ v: null, a: inner - want });   // what the rooms leave over stays open (hall / free space)
  const placed = treemap(items, B), boxes = placed.map((p) => ({ ...p.r }));
  snap(boxes, g, B);
  const rooms: Room[] = placed.map((p, i) => {
    const r = p.v, b = boxes[i];
    if (!r) return { kind: 'free', ...b, name: names ? `${names.free} · ${num((b.x1 - b.x0) * (b.z1 - b.z0))} ${names.unit}` : undefined };
    return { kind: KIND[r.type] ?? 'study', ...b, name: names?.room[r.type], dims: names ? `${num(r.length)} × ${num(r.width)} ${names.m} · ${num(areaOf(r))} ${names.unit}` : undefined };
  });
  const es = edges(rooms), reserve: Rect[] = [];
  // the entrance: the room under the front door (ground floor), else the hall / living room, else the largest
  const pick = (k: Kind[]) => rooms.findIndex((r) => k.includes(r.kind));
  let start = entry ? rooms.findIndex((r) => entry[0] >= r.x0 && entry[0] <= r.x1 && entry[1] >= r.z0 - 0.5 && entry[1] <= r.z1 + 0.5) : -1;
  if (start < 0) start = Math.max(0, pick(['hall', 'free', 'living']));
  if (entry) reserve.push([entry[0] - 0.75, iz - 1.6, entry[0] + 0.75, iz]);
  const doors = doorTree(rooms, es, start), parts: Seg[] = [];
  es.forEach((e) => parts.push(...withDoor(e.seg, doors.has(e), reserve)));
  const f = furnishRooms(rooms, reserve), s = rooms[start];
  return { rooms, parts, ...f, segs: [...parts], spawn: [(s.x0 + s.x1) / 2, (s.z0 + s.z1) / 2], bounds: [B.x0, B.z0, B.x1, B.z1] };
}

/** One storey of a residential complex: per section a corridor along the building, a stair / lift core,
 *  and the mix's flats on both sides (one side when the building is shallow), each split into its typical rooms. */
export function planComplex(mix: ComplexMix, sections: number, g: Grid, L: number, W: number, entry: [number, number] | null, names?: Names): FloorPlan {
  const ix = L / 2 - WALL_T, iz = W / 2 - WALL_T, deep = 2 * iz >= 9, cw = 1.6, sec = (2 * ix) / Math.max(1, sections);
  const cz0 = deep ? -cw / 2 : iz - cw, cz1 = deep ? cw / 2 : iz;
  const rooms: Room[] = [], parts: Seg[] = [], reserve: Rect[] = [], apts: FloorPlan['apts'] = [];
  const flats = mix.apartments.flatMap((a) => Array.from({ length: Math.max(0, Math.round(a.per_floor)) }, () => a)).sort((a, b) => b.area - a.area);
  let no = 1;
  for (let s = 0; s < sections; s++) {
    const x0 = -ix + s * sec, x1 = x0 + sec, cx = (x0 + x1) / 2, core = Math.min(3, sec * 0.25);
    rooms.push({ kind: 'corridor', x0, x1, z0: cz0, z1: cz1, name: names?.corridor });
    const coreBox: Box = { x0: cx - core / 2, x1: cx + core / 2, z0: -iz, z1: cz0 };
    rooms.push({ kind: 'core', ...coreBox, name: names?.core });
    // flats to the two sides, the larger first to the emptier side
    const sides: { box: Box[]; list: typeof flats; area: number }[] = deep
      ? [{ box: [{ x0, x1: coreBox.x0, z0: -iz, z1: cz0 }, { x0: coreBox.x1, x1, z0: -iz, z1: cz0 }], list: [], area: 0 }, { box: [{ x0, x1, z0: cz1, z1: iz }], list: [], area: 0 }]
      : [{ box: [{ x0, x1: coreBox.x0, z0: -iz, z1: cz0 }, { x0: coreBox.x1, x1, z0: -iz, z1: cz0 }], list: [], area: 0 }];
    const cap = sides.map((sd) => sd.box.reduce((t, b) => t + (b.x1 - b.x0) * (b.z1 - b.z0), 0));
    for (const f of flats) { const sd = sides.reduce((m, x, i) => (x.area / cap[i] < m.area / cap[sides.indexOf(m)] ? x : m), sides[0]); sd.list.push(f); sd.area += f.area; }
    sides.forEach((sd) => {
      // split the side's flats over its strips (left / right of the core) by area, then cut each strip along x
      const strips = sd.box.map((b) => ({ b, list: [] as typeof flats, a: 0 })), cap2 = strips.map((t) => (t.b.x1 - t.b.x0) * (t.b.z1 - t.b.z0));
      sd.list.forEach((f) => { const t = strips.reduce((m, x, i) => (x.a / cap2[i] < m.a / cap2[strips.indexOf(m)] ? x : m), strips[0]); t.list.push(f); t.a += f.area; });
      strips.forEach(({ b, list, a }) => {
        let x = b.x0;
        list.forEach((f, i) => {
          const w = i === list.length - 1 ? b.x1 - x : ((b.x1 - b.x0) * f.area) / a, box: Box = { x0: x, x1: x + w, z0: b.z0, z1: b.z1 }; x += w;
          const atCorr = Math.abs(box.z1 - cz0) < EPS ? box.z1 : box.z0, n = no++;
          const sub = treemap(apartmentRooms(f.rooms, f.area).map((r) => ({ v: r, a: areaOf(r) })), box);
          const base = rooms.length;
          sub.forEach(({ v, r }) => rooms.push({ kind: KIND[v.type] ?? 'study', ...r, name: names?.room[v.type] }));
          const mine = rooms.slice(base), es = edges(mine);
          // entrance from the corridor into the flat's hall (or the room touching the corridor)
          const touch = mine.map((r, k) => ({ r, k })).filter(({ r }) => Math.abs(r.z0 - atCorr) < EPS || Math.abs(r.z1 - atCorr) < EPS);
          const ent = touch.find(({ r }) => r.kind === 'hall') ?? touch.sort((p, q) => (q.r.x1 - q.r.x0) - (p.r.x1 - p.r.x0))[0];
          const doors = doorTree(mine, es, ent ? ent.k : 0);
          es.forEach((e) => parts.push(...withDoor(e.seg, doors.has(e), reserve)));
          if (ent) parts.push(...withDoor([ent.r.x0, atCorr, ent.r.x1, atCorr], true, reserve));
          // party wall to the next flat (the strip's ends are the core, the fire wall or the facade)
          if (i < list.length - 1) parts.push([box.x1, box.z0, box.x1, box.z1]);
          const others = touch.filter((t) => t !== ent).map(({ r }) => [r.x0, atCorr, r.x1, atCorr] as Seg);
          parts.push(...others);
          if (names) apts.push({ x: (box.x0 + box.x1) / 2, z: atCorr + (atCorr === box.z1 ? -0.55 : 0.55), text: `№${n} · ${names.apt.replace('{n}', String(f.rooms || 1))} · ${num(f.area)} ${names.unit}` });
        });
      });
    });
    // core walls with a door onto the corridor; section fire wall
    parts.push([coreBox.x0, coreBox.z0, coreBox.x0, coreBox.z1], [coreBox.x1, coreBox.z0, coreBox.x1, coreBox.z1]);
    parts.push(...withDoor([coreBox.x0, cz0, coreBox.x1, cz0], true, reserve));
    if (s > 0) parts.push([x0, -iz, x0, cz0], ...(deep ? [[x0, cz1, x0, iz] as Seg] : []));
  }
  if (entry) reserve.push([entry[0] - 0.75, iz - 1.6, entry[0] + 0.75, iz]);
  const f = furnishRooms(rooms, reserve), c0 = rooms[0];
  return { rooms, parts, ...f, segs: [...parts], spawn: [(c0.x0 + c0.x1) / 2, (c0.z0 + c0.z1) / 2], bounds: [-ix, -iz, ix, iz], apts };
}

/** The plan of engine storey i (0 = ground floor), or null to fall back to the generated layout. */
export function planFor(p: Program | undefined, sections: number, g: Grid, i: number, L: number, W: number, basement = false): FloorPlan | null {
  if (!p) return null;
  dec = p.names?.dec ?? ',';
  const entry: [number, number] | null = !basement && i === 0 ? [g.doorX, W / 2 - WALL_T] : null;
  if (p.mix && !basement) return planComplex(p.mix, sections, g, L, W, entry, p.names);
  const mine = (p.rooms || []).filter((r) => (basement ? r.floor === 0 : r.floor === i + 1));
  return mine.length ? planRooms(mine, g, L, W, entry, p.names) : null;
}
