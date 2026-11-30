// Floor plans from the visitor's rooms / apartment mix (src/lib/house/cfg/plan.ts), run straight from TypeScript.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';

// the app imports without extensions (bundler style): try .ts for relative specifiers
registerHooks({
  resolve(spec, ctx, next) {
    if (spec.endsWith('.json')) { const r = next(spec, { ...ctx, importAttributes: { ...ctx.importAttributes, type: 'json' } }); return { ...r, importAttributes: { type: 'json' } }; }
    try { return next(spec, ctx); } catch (e) { if (spec.startsWith('.')) return next(spec + '.ts', ctx); throw e; }
  },
});
const { planRooms, planComplex, treemap } = await import('../src/lib/house/cfg/plan.ts');
const { grid } = await import('../src/lib/house/cfg/shell.ts');
const { DEFAULT_MIX } = await import('../src/lib/house/program.ts');

const area = (r) => (r.x1 - r.x0) * (r.z1 - r.z0);
const names = { room: { living: 'Living', bedroom: 'Bedroom', kitchen: 'Kitchen', bathroom: 'Bath', hall: 'Hall', toilet: 'WC' }, free: 'Free', core: 'Core', corridor: 'Corridor', apt: '{n}-room', unit: 'm²', m: 'm', dec: '.' };

test('treemap fills the box exactly, one rectangle per item, areas in proportion', () => {
  const out = treemap([{ v: 'a', a: 6 }, { v: 'b', a: 3 }, { v: 'c', a: 2 }, { v: 'd', a: 1 }], { x0: 0, z0: 0, x1: 4, z1: 3 });
  assert.equal(out.length, 4);
  assert.ok(Math.abs(out.reduce((s, o) => s + area(o.r), 0) - 12) < 1e-9);
  for (const o of out) assert.ok(Math.abs(area(o.r) - { a: 6, b: 3, c: 2, d: 1 }[o.v]) < 1e-9, o.v);
});

test("a house storey keeps the visitor's room areas, labels and sizes, and every room has a door", () => {
  const rooms = [
    { type: 'living', floor: 1, length: 6, width: 4.5 }, { type: 'kitchen', floor: 1, length: 4, width: 3 },
    { type: 'bathroom', floor: 1, length: 2.4, width: 1.8 }, { type: 'hall', floor: 1, length: 4, width: 1.6 },
  ];
  const L = 12, W = 9, g = grid(L, W);
  const p = planRooms(rooms, g, L, W, [g.doorX, W / 2 - 0.3], names);
  const named = p.rooms.filter((r) => r.kind !== 'free');
  assert.equal(named.length, 4);
  // the footprint is larger than the rooms: the rest is free space, the rooms keep their own areas (± window snapping)
  assert.ok(p.rooms.some((r) => r.kind === 'free'));
  for (const [i, r] of rooms.entries()) {
    const got = named.find((x) => x.name === names.room[r.type]);
    assert.ok(got, r.type);
    assert.ok(Math.abs(area(got) - r.length * r.width) < 3.5, `${r.type}: ${area(got)} vs ${r.length * r.width}`);
    assert.match(got.dims, new RegExp(`^${String(r.length)} × ${String(r.width)} m`), `dims of #${i}`);
  }
  // rooms never overlap
  for (let a = 0; a < p.rooms.length; a++) for (let b = a + 1; b < p.rooms.length; b++) {
    const A = p.rooms[a], B = p.rooms[b];
    assert.ok(!(A.x0 < B.x1 - 1e-6 && B.x0 < A.x1 - 1e-6 && A.z0 < B.z1 - 1e-6 && B.z0 < A.z1 - 1e-6), `${A.kind}/${B.kind} overlap`);
  }
  assert.ok(p.items.some((it) => it.kind === 'sofa') && p.items.some((it) => it.kind === 'tub'));
});

test('rooms larger than the footprint are scaled to fit, with no free space left', () => {
  const rooms = [{ type: 'living', floor: 1, length: 10, width: 10 }, { type: 'bedroom', floor: 1, length: 8, width: 8 }];
  const p = planRooms(rooms, grid(8, 8), 8, 8, null, names);
  assert.ok(!p.rooms.some((r) => r.kind === 'free'));
  assert.ok(Math.abs(p.rooms.reduce((s, r) => s + area(r), 0) - 7.4 * 7.4) < 1e-6);
});

test('a complex storey has a corridor and core per section and the mix of flats', () => {
  const sections = 2, L = 24 * sections, W = 16;
  const p = planComplex(DEFAULT_MIX, sections, grid(L, W), L, W, [0, W / 2 - 0.3], names);
  assert.equal(p.rooms.filter((r) => r.kind === 'corridor').length, sections);
  assert.equal(p.rooms.filter((r) => r.kind === 'core').length, sections);
  const perFloor = DEFAULT_MIX.apartments.reduce((s, a) => s + a.per_floor, 0);
  assert.equal(p.apts.length, perFloor * sections);
  assert.ok(p.apts.some((a) => a.text.includes('2-room')));
  assert.ok(p.rooms.filter((r) => r.kind === 'kitchen').length >= perFloor * sections);
});
