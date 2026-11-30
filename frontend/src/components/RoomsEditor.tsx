'use client';
import { useT } from './Providers';
import { areaOf, basementRooms, defaultRooms, LIVING, newRoom, Room, ROOM_TYPES, RoomType } from '@/lib/house/program';

type Props = {
  rooms: Room[]; onChange: (r: Room[]) => void; floors: number; apt: boolean; disabled?: boolean;
  plan: { length: number; width: number }; onFitPlan: (area: number) => void;
  basement: boolean; basementHeight: number; onBasement: (on: boolean, height?: number) => void;
};
const r1 = (v: number) => Math.round(v * 10) / 10;

/** House / apartment rooms: each one with its type, floor and size. Same editor on laptop, tablet and phone
 *  (a table that turns into cards on narrow screens). Sizes drive floors, walls, tiles, windows and doors. */
export default function RoomsEditor({ rooms, onChange, floors, apt, disabled, plan, onFitPlan, basement, basementHeight, onBasement }: Props) {
  const t = useT();
  const set = (i: number, p: Partial<Room>) => onChange(rooms.map((r, j) => (j === i ? { ...r, ...p } : r)));
  const num = (v: string) => { const x = parseFloat(v.replace(',', '.')); return Number.isFinite(x) ? x : 0; };
  const foot = plan.length * plan.width;
  const levels = [...(basement ? [0] : []), ...Array.from({ length: floors }, (_, i) => i + 1)];   // 0 = basement
  const levelName = (f: number) => (f === 0 ? t('cfg.basement') : t('cfg.floor_n').replace('{n}', String(f)));
  const perFloor = levels.map((f) => ({ f, a: rooms.filter((r) => r.floor === f).reduce((a, r) => a + areaOf(r), 0) }));
  const over = apt ? [] : perFloor.filter((x) => x.a > foot * 0.95);
  const multi = !apt && levels.length > 1;
  const living = rooms.filter((r) => LIVING.includes(r.type)).length;
  const total = rooms.reduce((a, r) => a + areaOf(r), 0);
  const typical = () => {
    const up = defaultRooms(apt ? 'apartment' : 'house', Math.max(1, living || 3), foot * floors * (apt ? 1 : 0.85), floors);
    onChange(basement ? [...up, ...basementRooms(foot * 0.85)] : up);
  };
  return (
    <div className="card rooms-ed" style={{ marginTop: 16 }}>
      <h2 className="sub">{t('prog.rooms_title')}</h2>
      <p className="muted small" style={{ marginTop: 0 }}>{t(apt ? 'prog.rooms_hint_apt' : 'prog.rooms_hint_house')}</p>
      {!apt && (
        <div className="basement-row">
          <label className="check"><input type="checkbox" checked={basement} disabled={disabled} onChange={(e) => onBasement(e.target.checked)} />{t('prog.basement')}</label>
          {basement && <label className="dim"><small>{t('prog.basement_h')}</small>
            <input type="number" inputMode="decimal" step="0.1" min="2" max="3.5" value={basementHeight} disabled={disabled}
              onChange={(e) => onBasement(true, Math.min(3.5, Math.max(2, num(e.target.value) || 2.5)))} /></label>}
        </div>
      )}
      <div className="room-add" aria-label={t('prog.add_room')}>
        {ROOM_TYPES.map((k) => <button key={k} type="button" className="chip" disabled={disabled}
          onClick={() => onChange([...rooms, newRoom(k, Math.min(floors, Math.max(1, rooms.at(-1)?.floor || 1)))])}>+ {t(`room.${k}`)}</button>)}
      </div>
      {rooms.length === 0 ? <p className="muted">{t('prog.no_rooms')}</p> : (
        <div className="room-list" role="table">
          <div className={`room-row head${multi ? '' : ' one'}`} role="row">
            <span>{t('prog.room')}</span>{multi && <span>{t('prog.floor')}</span>}<span>{t('prog.length')}</span><span>{t('prog.width')}</span><span>{t('prog.area')}</span><span />
          </div>
          {rooms.map((r, i) => (
            <div className={`room-row${multi ? '' : ' one'}${r.floor === 0 ? ' under' : ''}`} role="row" key={i}>
              <select aria-label={t('prog.room')} value={r.type} disabled={disabled} onChange={(e) => set(i, { type: e.target.value as RoomType })}>
                {ROOM_TYPES.map((k) => <option key={k} value={k}>{t(`room.${k}`)}</option>)}</select>
              {multi && (
                <select aria-label={t('prog.floor')} value={r.floor} disabled={disabled} onChange={(e) => set(i, { floor: Number(e.target.value) })}>
                  {levels.map((f) => <option key={f} value={f}>{levelName(f)}</option>)}</select>)}
              <label className="dim"><small>{t('prog.length')}</small>
                <input type="number" inputMode="decimal" step="0.1" min="0.8" max="30" value={r.length} disabled={disabled} onChange={(e) => set(i, { length: num(e.target.value) })} /></label>
              <label className="dim"><small>{t('prog.width')}</small>
                <input type="number" inputMode="decimal" step="0.1" min="0.8" max="30" value={r.width} disabled={disabled} onChange={(e) => set(i, { width: num(e.target.value) })} /></label>
              <b className="num">{r1(areaOf(r))} m²</b>
              <button type="button" className="btn ghost small x" aria-label={t('prog.remove')} disabled={disabled} onClick={() => onChange(rooms.filter((_, j) => j !== i))}>×</button>
            </div>
          ))}
        </div>
      )}
      <p className="small rooms-sum">
        <b>{t('prog.summary').replace('{n}', String(living)).replace('{s}', String(rooms.length)).replace('{a}', String(r1(total)))}</b>
        {!apt && perFloor.map(({ f, a }) => <span key={f} className="muted"> · {levelName(f)}: {r1(a)} / {r1(foot)} m²</span>)}
      </p>
      {over.length > 0 && (
        <div className="notice">{t('prog.over_plan').replace('{f}', over.map((x) => levelName(x.f)).join(', '))}
          <button type="button" className="btn small" disabled={disabled} style={{ marginLeft: 8 }} onClick={() => onFitPlan(Math.max(...perFloor.map((x) => x.a)) / 0.85)}>{t('prog.fit_plan')}</button></div>
      )}
      <div className="actions" style={{ marginTop: 8 }}>
        <button type="button" className="btn ghost small" disabled={disabled} onClick={typical}>{t('prog.typical')}</button>
        {rooms.length > 0 && <button type="button" className="btn ghost small" disabled={disabled} onClick={() => onChange([])}>{t('prog.clear')}</button>}
      </div>
    </div>
  );
}
