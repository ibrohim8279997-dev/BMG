'use client';
import { useT } from './Providers';
import { APT_AREA, ComplexMix, complexTotals } from '@/lib/house/program';

const r0 = (v: number) => Math.round(v).toLocaleString('ru-RU').replace(/ /g, ' ');

/** Residential complex (JK): sections, floors and the apartment mix. The estimate is computed from these apartments,
 *  room by room, plus common corridors and the monolithic frame; it does not use the 3D house size. */
type Props = { mix: ComplexMix; onChange: (m: ComplexMix) => void; disabled?: boolean;
  basement: boolean; basementHeight: number; onBasement: (on: boolean, height?: number) => void };
export default function ComplexEditor({ mix, onChange, disabled, basement, basementHeight, onBasement }: Props) {
  const t = useT();
  const set = (p: Partial<ComplexMix>) => onChange({ ...mix, ...p });
  const setApt = (i: number, p: Partial<ComplexMix['apartments'][number]>) => set({ apartments: mix.apartments.map((a, j) => (j === i ? { ...a, ...p } : a)) });
  const int = (v: string, lo: number, hi: number) => Math.min(hi, Math.max(lo, Math.round(Number(v) || 0)));
  const c = complexTotals(mix);
  const field = (k: 'sections' | 'floors' | 'common_pct' | 'section_width', lo: number, hi: number) => (
    <div><label htmlFor={`jk-${k}`}>{t(`prog.jk.${k}`)}</label>
      <input id={`jk-${k}`} type="number" inputMode="numeric" min={lo} max={hi} value={mix[k]} disabled={disabled}
        onChange={(e) => set({ [k]: int(e.target.value, lo, hi) })} /></div>
  );
  return (
    <div className="card rooms-ed" style={{ marginTop: 16 }}>
      <h2 className="sub">{t('prog.jk_title')}</h2>
      <p className="muted small" style={{ marginTop: 0 }}>{t('prog.jk_hint')}</p>
      <div className="row">{field('sections', 1, 30)}{field('floors', 2, 50)}{field('common_pct', 5, 35)}{field('section_width', 10, 30)}</div>
      <div className="basement-row">
        <label className="check"><input type="checkbox" checked={basement} disabled={disabled} onChange={(e) => onBasement(e.target.checked)} />{t('prog.jk_basement')}</label>
        {basement && <label className="dim"><small>{t('prog.basement_h')}</small>
          <input type="number" inputMode="decimal" step="0.1" min="2.4" max="4.5" value={basementHeight} disabled={disabled}
            onChange={(e) => onBasement(true, Math.min(4.5, Math.max(2.4, Number(e.target.value) || 3)))} /></label>}
      </div>
      <div className="room-list" role="table" style={{ marginTop: 12 }}>
        <div className="room-row apt head" role="row"><span>{t('prog.jk.type')}</span><span>{t('prog.area')}</span><span>{t('prog.jk.per_floor')}</span><span>{t('prog.jk.total')}</span><span /></div>
        {mix.apartments.map((a, i) => (
          <div className="room-row apt" role="row" key={i}>
            <select aria-label={t('prog.jk.type')} value={a.rooms} disabled={disabled} onChange={(e) => { const n = Number(e.target.value); setApt(i, { rooms: n, area: APT_AREA[n] }); }}>
              {APT_AREA.map((_, n) => <option key={n} value={n}>{n === 0 ? t('prog.jk.studio') : t('prog.jk.n_rooms').replace('{n}', String(n))}</option>)}</select>
            <label className="dim"><small>{t('prog.area')}</small>
              <input type="number" inputMode="decimal" min="18" max="400" value={a.area} disabled={disabled} onChange={(e) => setApt(i, { area: Number(e.target.value) || 0 })} /></label>
            <label className="dim"><small>{t('prog.jk.per_floor')}</small>
              <input type="number" inputMode="numeric" min="0" max="30" value={a.per_floor} disabled={disabled} onChange={(e) => setApt(i, { per_floor: int(e.target.value, 0, 30) })} /></label>
            <b className="num">{a.per_floor * mix.floors * mix.sections}</b>
            <button type="button" className="btn ghost small x" aria-label={t('prog.remove')} disabled={disabled || mix.apartments.length < 2}
              onClick={() => set({ apartments: mix.apartments.filter((_, j) => j !== i) })}>×</button>
          </div>
        ))}
      </div>
      <div className="actions" style={{ marginTop: 8 }}>
        <button type="button" className="btn ghost small" disabled={disabled || mix.apartments.length >= 10}
          onClick={() => set({ apartments: [...mix.apartments, { rooms: 2, area: APT_AREA[2], per_floor: 1 }] })}>+ {t('prog.jk.add')}</button>
      </div>
      <dl className="jk-sum">
        <div><dt>{t('prog.jk.apartments')}</dt><dd>{r0(c.apartments)}</dd></div>
        <div><dt>{t('prog.jk.rooms')}</dt><dd>{r0(c.rooms)}</dd></div>
        <div><dt>{t('prog.jk.gross')}</dt><dd>{r0(c.gross)} m²</dd></div>
        <div><dt>{t('prog.jk.section')}</dt><dd>{Math.round(c.length * 10) / 10} × {Math.round(c.width * 10) / 10} m</dd></div>
      </dl>
    </div>
  );
}
