/** Room program of an object. Mirrors backend/apps/calculator/program.py: keep the defaults in step. */
export const ROOM_TYPES = ['living', 'bedroom', 'kids', 'office', 'kitchen', 'bathroom', 'toilet', 'hall', 'dressing', 'utility', 'storage', 'garage'] as const;
export type RoomType = (typeof ROOM_TYPES)[number];
export type Room = { type: RoomType; floor: number; length: number; width: number };
export type Apt = { rooms: number; area: number; per_floor: number };
export type ComplexMix = { sections: number; floors: number; common_pct: number; section_width: number; apartments: Apt[]; basement?: { height: number } };

export const LIVING: RoomType[] = ['living', 'bedroom', 'kids', 'office'];
/** Typical size of a new room of each type, m (length x width). */
export const ROOM_SIZE: Record<RoomType, [number, number]> = {
  living: [5.5, 4.2], bedroom: [4.2, 3.4], kids: [3.8, 3.2], office: [3.4, 2.8], kitchen: [4.0, 3.0],
  bathroom: [2.4, 1.8], toilet: [1.5, 1.0], hall: [4.0, 1.6], dressing: [2.0, 1.6], utility: [2.2, 1.8],
  storage: [4.0, 3.0], garage: [6.0, 3.6],
};
/** Typical basement (floor 0): hall by the stairs, boiler/utility room and storage. Same as program.basement_rooms. */
export function basementRooms(area: number): Room[] {
  return [room('hall', Math.max(4, 0.12 * area), 0), room('utility', Math.max(6, 0.2 * area), 0), room('storage', Math.max(6, area * 0.68 - 10), 0)];
}

const r2 = (v: number) => Math.round(v * 100) / 100;
const ASPECT = 1.3;
export function room(type: RoomType, area: number, floor = 1): Room {
  const w = Math.sqrt(Math.max(1, area) / ASPECT);
  return { type, floor, length: r2(w * ASPECT), width: r2(w) };
}
export const newRoom = (type: RoomType, floor = 1): Room => ({ type, floor, length: ROOM_SIZE[type][0], width: ROOM_SIZE[type][1] });
export const areaOf = (r: Room) => r.length * r.width;

/** A typical n-room flat of `area` m2 (0 = studio). */
export function apartmentRooms(n: number, area: number, floor = 1): Room[] {
  const fixed: [RoomType, number][] = [['kitchen', Math.min(Math.max(6, 0.13 * area), 16)], ['bathroom', n < 3 ? 3.6 : 5], ['hall', Math.max(3.5, 0.11 * area)]];
  if (n >= 2) fixed.push(['toilet', 1.6]);
  const rest = Math.max(8, area - fixed.reduce((a, [, x]) => a + x, 0));
  const kinds: RoomType[] = n ? ['living', ...Array<RoomType>(Math.max(0, n - 1)).fill('bedroom')] : ['living'];
  const weights = kinds.map((_, i) => (i === 0 ? 1.4 : 1));
  const sum = weights.reduce((a, b) => a + b, 0);
  return [...fixed.map(([k, a]) => room(k, a, floor)), ...kinds.map((k, i) => room(k, (rest * weights[i]) / sum, floor))];
}

/** Typical program from a room count and the net area (house: day zone downstairs, bedrooms upstairs). */
export function defaultRooms(type: string, roomsN: number, netArea: number, floors: number): Room[] {
  if (type === 'apartment' || floors <= 1) {
    const out = apartmentRooms(roomsN, netArea);
    if (type === 'house' && netArea > 90) out.push(room('utility', 4));
    return out;
  }
  const per = netArea / floors;
  const up: RoomType[][] = Array.from({ length: floors - 1 }, () => []);
  for (let i = 0; i < Math.max(0, roomsN - 1); i++) up[i % (floors - 1)].push('bedroom');
  const out = [room('kitchen', Math.max(9, 0.16 * per)), room('hall', Math.max(5, 0.12 * per)), room('toilet', 2), room('utility', 4)];
  out.push(room('living', Math.max(14, per - out.reduce((a, r) => a + areaOf(r), 0))));
  up.forEach((kinds, i) => {
    const f = i + 2, fixed = [room('hall', Math.max(5, 0.12 * per), f), room('bathroom', 5, f)];
    const rest = per - fixed.reduce((a, r) => a + areaOf(r), 0), list = kinds.length ? kinds : (['office'] as RoomType[]);
    out.push(...fixed, ...list.map((k) => room(k, Math.max(9, rest / list.length), f)));
  });
  return out;
}

export const DEFAULT_MIX: ComplexMix = {
  sections: 2, floors: 9, common_pct: 15, section_width: 16,
  apartments: [{ rooms: 1, area: 42, per_floor: 2 }, { rooms: 2, area: 62, per_floor: 3 }, { rooms: 3, area: 85, per_floor: 2 }],
};
export const APT_AREA = [30, 42, 62, 85, 110, 135, 160];

/** JK totals from the apartment mix (same formula as program.complex_totals on the server). */
export function complexTotals(p: ComplexMix) {
  const flats = p.apartments.reduce((a, x) => a + x.area * x.per_floor, 0);
  const floorArea = flats / (1 - p.common_pct / 100);
  const width = Math.min(p.section_width, Math.sqrt(floorArea));
  const perFloor = p.apartments.reduce((a, x) => a + x.per_floor, 0);
  return {
    floorArea, length: floorArea / width, width, gross: floorArea * p.floors * p.sections,
    apartments: perFloor * p.floors * p.sections, rooms: p.apartments.reduce((a, x) => a + x.rooms * x.per_floor, 0) * p.floors * p.sections,
  };
}
