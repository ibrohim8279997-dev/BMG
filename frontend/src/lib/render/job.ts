/** A server render request: the design, the part looks, the rooms / flats and the view. Shared by the browser (builds it)
 *  and the render route (validates it at the boundary: everything is re-built from known values, nothing is passed through). */
import { PART_TYPES, type Opt, type PartType } from '../house/cfg/catalog';
import type { Names, Program } from '../house/cfg/plan';
import {
  EXTRAS, FLOOR_MATS, FRAME_MATS, GROUNDS, ROOF_MATS, ROOFS, SEASONS, STYLES, TILE_MATS, WALL_MATS, type Design, type Roof,
} from '../house/design';
import { ROOM_TYPES, type ComplexMix, type Room } from '../house/program';

export type RenderView = { mode: 'exterior' | 'cutaway'; level: string; az: number; pol: number; zoom: number };
export type RenderJob = { design: Design; roof: Roof; looks: Record<PartType, Opt>; prog?: Program; view: RenderView; w: number; h: number };

type Any = Record<string, unknown>;
const obj = (x: unknown): Any | null => (x && typeof x === 'object' && !Array.isArray(x) ? (x as Any) : null);
const n = (x: unknown, lo: number, hi: number, def?: number) => {
  const v = typeof x === 'number' && Number.isFinite(x) ? x : def;
  if (v === undefined || v < lo || v > hi) throw new Error('range');
  return Math.round(v * 1000) / 1000;
};
const int = (x: unknown, lo: number, hi: number) => Math.round(n(x, lo, hi));
const TAU = Math.PI * 2, r2 = (v: number) => Math.round(v * 100) / 100;   // views a hair apart share one cached image
const one = <T extends string>(x: unknown, list: readonly T[]) => { if (!list.includes(x as T)) throw new Error('enum'); return x as T; };
const hex = (x: unknown) => { if (typeof x !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(x)) throw new Error('color'); return x.toLowerCase(); };
const word = (x: unknown) => { if (typeof x !== 'string' || !/^[a-z0-9_]{1,40}$/.test(x)) throw new Error('id'); return x; };
const text = (x: unknown) => { if (typeof x !== 'string' || x.length > 60) throw new Error('text'); return x; };

function design(x: unknown): Design {
  const d = obj(x); if (!d) throw new Error('design');
  const ex = obj(d.extras) ?? {};
  return {
    length: n(d.length, 3, 60), width: n(d.width, 3, 60), floors: int(d.floors, 1, 16), floorHeight: n(d.floorHeight, 2.4, 6),
    roofType: one(d.roofType, ROOFS), roofPitch: n(d.roofPitch, 0, 60),
    wall: one(d.wall, WALL_MATS), wallColor: hex(d.wallColor), roofMat: one(d.roofMat, ROOF_MATS), roofColor: hex(d.roofColor),
    trimColor: hex(d.trimColor), doorColor: hex(d.doorColor), frameColor: hex(d.frameColor), frameMat: one(d.frameMat, FRAME_MATS),
    extras: Object.fromEntries(EXTRAS.map((k) => [k, ex[k] === true])) as Design['extras'],
    season: one(d.season, SEASONS), ground: one(d.ground, GROUNDS), time: n(d.time, 0, 24),
    style: one(d.style, STYLES), floorMat: one(d.floorMat, FLOOR_MATS), tileMat: one(d.tileMat, TILE_MATS), paint: hex(d.paint),
    basement: d.basement === true, basementHeight: n(d.basementHeight, 0, 5, 0),
  };
}
function opt(x: unknown): Opt {
  const o = obj(x); if (!o) throw new Error('look');
  return { id: word(o.id), color: hex(o.color), ...(o.set !== undefined ? { set: word(o.set) } : {}),
    ...(o.rough !== undefined ? { rough: n(o.rough, 0, 1) } : {}), ...(o.metal !== undefined ? { metal: n(o.metal, 0, 1) } : {}) };
}
function rooms(x: unknown): Room[] {
  if (!Array.isArray(x) || x.length > 80) throw new Error('rooms');
  return x.map((r) => { const o = obj(r) ?? {}; return { type: one(o.type, ROOM_TYPES), floor: int(o.floor, 0, 16), length: n(o.length, 0.8, 30), width: n(o.width, 0.8, 30) }; });
}
function mix(x: unknown): ComplexMix {
  const m = obj(x); if (!m || !Array.isArray(m.apartments) || m.apartments.length > 12) throw new Error('mix');
  return { sections: int(m.sections, 1, 10), floors: int(m.floors, 1, 16), common_pct: n(m.common_pct, 0, 60), section_width: n(m.section_width, 6, 40),
    apartments: m.apartments.map((a) => { const o = obj(a) ?? {}; return { rooms: int(o.rooms, 0, 6), area: n(o.area, 15, 400), per_floor: int(o.per_floor, 0, 20) }; }) };
}
function names(x: unknown): Names | undefined {
  const o = obj(x); if (!o) return undefined;
  const room = obj(o.room) ?? {};
  return { room: Object.fromEntries(ROOM_TYPES.filter((k) => room[k] !== undefined).map((k) => [k, text(room[k])])),
    free: text(o.free), core: text(o.core), corridor: text(o.corridor), apt: text(o.apt), unit: text(o.unit), m: text(o.m), dec: o.dec === '.' ? '.' : ',' };
}

/** The validated job, or null when anything is missing, unknown or out of range. */
export function parseJob(x: unknown): RenderJob | null {
  try {
    const j = obj(x); if (!j) return null;
    const lk = obj(j.looks); if (!lk) return null;
    const p = obj(j.prog), v = obj(j.view); if (!v) return null;
    const level = typeof v.level === 'string' && /^(|foundation|basement|roof|f\d{1,2})$/.test(v.level) ? v.level : '';
    return {
      design: design(j.design), roof: one(j.roof, ROOFS),
      looks: Object.fromEntries(PART_TYPES.map((k) => [k, opt(lk[k])])) as Record<PartType, Opt>,
      prog: p ? { ...(p.rooms !== undefined ? { rooms: rooms(p.rooms) } : {}), ...(p.mix !== undefined ? { mix: mix(p.mix) } : {}), names: names(p.names) } : undefined,
      view: { mode: v.mode === 'cutaway' ? 'cutaway' : 'exterior', level, az: r2(((n(v.az, -1e5, 1e5) % TAU) + TAU) % TAU), pol: r2(n(v.pol, 0.3, 1.5)), zoom: r2(n(v.zoom, 0.3, 1.8)) },
      w: int(j.w, 320, 2560), h: int(j.h, 240, 1600),
    };
  } catch { return null; }
}

/** Stable JSON (sorted keys): equal jobs give equal strings, so they share one cached image. */
export function canonical(x: unknown): string {
  if (Array.isArray(x)) return `[${x.map(canonical).join(',')}]`;
  if (x && typeof x === 'object') return `{${Object.keys(x).sort().filter((k) => (x as Any)[k] !== undefined).map((k) => `${JSON.stringify(k)}:${canonical((x as Any)[k])}`).join(',')}}`;
  return JSON.stringify(x);
}
