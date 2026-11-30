'use client';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import HouseConfigurator, { FLOORS } from '@/components/HouseConfigurator';
import ProjectDescribe, { type Fields } from '@/components/ProjectDescribe';
import RoomsEditor from '@/components/RoomsEditor';
import ComplexEditor from '@/components/ComplexEditor';
import ShareEstimate from '@/components/ShareEstimate';
import { CountUp, Disclaimer, ErrorText, notifyCart } from '@/components/Bits';
import Icon from '@/components/Icon';
import { useAuth, useLang, useT } from '@/components/Providers';
import { api, downloadFile, money } from '@/lib/api';
import { objectTypes, useFeatures } from '@/lib/features';
import { LOCALE } from '@/i18n';
import { track } from '@/lib/track';
import { clearPending, loginUrl, peekPending, savePending } from '@/lib/pending';
import { clamp, DEFAULT_DESIGN, Design, designFromArea, geometryPayload, LIMITS, loadDesign, ROOFS, saveDesign } from '@/lib/house/design';
import { basementRooms, ComplexMix, complexTotals, DEFAULT_MIX, defaultRooms, LIVING, newRoom, Room, ROOM_TYPES, RoomType } from '@/lib/house/program';

const ZONES = ['walls', 'floor', 'ceiling', 'roof', 'structure'];
const zonesFor = (type: string) => ZONES.filter((z) => type !== 'apartment' || (z !== 'roof' && z !== 'structure'));
const BASES = ['envelope', 'partitions', 'finish', 'paint', 'wall_tile', 'floor', 'roof', 'strip_m', 'slab', 'raft', 'basement_wall', 'basement_floor', 'waterproof', 'window', 'doors_int', 'doors_ext', 'attic'];
type Form = { type: string; rooms: string; city: string };
type Prog = { rooms: Room[]; mix: ComplexMix };

/** What the server gets. A JK is sized by its apartment mix; a house or flat by the 3D plan, room by room. */
function payloadOf(form: Form, d: Design, p: Prog) {
  if (form.type === 'complex') {
    const c = complexTotals(p.mix);
    const mix = { ...p.mix, basement: d.basement ? { height: clamp(d.basementHeight, 2.4, 4.5) } : undefined };
    return { ...form, rooms: String(c.rooms), floors: p.mix.floors, floor_height: d.floorHeight, area: c.gross.toFixed(2), program: mix };
  }
  const geo = geometryPayload(d, form.type);
  const bsm = form.type === 'house' && d.basement;
  const rooms = p.rooms.filter((r) => bsm || r.floor > 0).map((r) => ({ ...r, floor: form.type === 'apartment' ? 1 : Math.min(r.floor, geo.floors) }));
  const n = rooms.filter((r) => LIVING.includes(r.type)).length;
  const basement = bsm ? { basement: { height: clamp(d.basementHeight, 2, 3.5) } } : {};
  return { ...form, ...geo, rooms: rooms.length ? String(n) : form.rooms, area: (d.length * d.width * geo.floors).toFixed(2),
    program: rooms.length || bsm ? { rooms, ...basement } : {} };
}
const roomsValid = (p: Prog, type: string) => type === 'complex' || p.rooms.every((r) => r.length >= 0.8 && r.length <= 30 && r.width >= 0.8 && r.width <= 30);

/** The 3D design an AI description implies: plan size first, else the area, then height and roof. */
function designFromFields(fl: Fields, type: string, d: Design): Design {
  const [lo, hi] = FLOORS[type] || FLOORS.house;
  let out = { ...d };
  if (fl.length && fl.width) {
    const L = clamp(fl.length, LIMITS.length[0], LIMITS.length[1]), W = clamp(fl.width, LIMITS.width[0], LIMITS.width[1]);
    out = { ...out, length: L, width: W, floors: fl.floors ?? (fl.area ? Math.round(fl.area / (L * W)) || 1 : d.floors) };
  } else if (fl.area !== null) out = designFromArea(fl.area, type === 'apartment' ? 1 : fl.floors ?? d.floors, out);
  else if (fl.floors !== null) out = { ...out, floors: fl.floors };
  if (fl.floor_height) out.floorHeight = clamp(fl.floor_height, LIMITS.floorHeight[0], LIMITS.floorHeight[1]);
  if (fl.roof_type && (ROOFS as string[]).includes(fl.roof_type)) out.roofType = fl.roof_type as Design['roofType'];
  if (fl.roof_pitch) out.roofPitch = clamp(fl.roof_pitch, LIMITS.roofPitch[0], LIMITS.roofPitch[1]);
  out.floors = clamp(Math.round(out.floors), lo, hi);
  return out;
}
const typicalRooms = (type: string, n: number, d: Design) => {
  const floors = type === 'apartment' ? 1 : d.floors;
  const out = defaultRooms(type, n, d.length * d.width * floors * (type === 'apartment' ? 1 : 0.85), floors);
  return type === 'house' && d.basement ? [...out, ...basementRooms(d.length * d.width * 0.85)] : out;
};

/** Open to guests: the estimate is computed by the stateless preview endpoint. Login is asked only at "add to cart".
 *  Every device gets the same page and the same features; only the layout adapts (laptop / tablet / phone). */
export default function Calc() {
  const t = useT();
  const features = useFeatures();
  const lang = useLang();
  const router = useRouter();
  const { me, loading } = useAuth();
  const isClient = me?.role === 'client';
  const buyer = !me || isClient;                 // sellers and staff have their own cabinets
  const [f, setF] = useState<Form>({ type: 'house', rooms: '4', city: 'Tashkent' });
  const [design, setDesign] = useState<Design>(DEFAULT_DESIGN);
  const [prog, setProg] = useState<Prog>({ rooms: [], mix: DEFAULT_MIX });
  const [sig, setSig] = useState('');            // parameters the saved object was created with
  const [obj, setObj] = useState<any>(null);     // set = parameters are locked in (saved object for clients, {} for guests)
  const [resumed, setResumed] = useState(false);
  const [zones, setZones] = useState<string[]>(ZONES);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [added, setAdded] = useState(false);
  const [exporting, setExporting] = useState('');
  const estimateRef = useRef<HTMLElement>(null);
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const next = { ...f };
    for (const k of ['type', 'rooms', 'city'] as const) { const v = q.get(k); if (v) next[k] = v.slice(0, 80); }
    setF(next);
    const saved = loadDesign() || DEFAULT_DESIGN, area = Number(q.get('area'));
    const d = area > 0 ? designFromArea(area, Number(q.get('floors')) || 1, saved) : saved;
    setDesign(d);
    setProg({ rooms: typicalRooms(next.type, Number(next.rooms) || 3, d), mix: DEFAULT_MIX });
    const p = peekPending();   // back from login with a parked estimate: restore everything the guest had entered
    if (p?.kind === 'calc') {
      setF({ type: p.form.type, rooms: p.form.rooms, city: p.form.city }); if (p.design) setDesign(p.design);
      if (p.program) setProg(p.program);
      setZones(p.zones); setRes(p.res); setObj({}); setResumed(q.get('resume') === '1');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (resumed && !loading && me) { setResumed(false); if (isClient) addAll(); clearPending(); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resumed, loading, me]);
  useEffect(() => { saveDesign(design); }, [design]);
  useEffect(() => {   // keep the floor count inside what the chosen object type allows
    const [a, b] = FLOORS[f.type] || FLOORS.house;
    if (design.floors < a || design.floors > b) setDesign((d) => ({ ...d, floors: clamp(d.floors, a, b) }));
  }, [f.type, design.floors]);
  useEffect(() => {   // a JK is drawn from one section of its apartment mix
    if (f.type !== 'complex') return;
    const c = complexTotals(prog.mix);
    setDesign((d) => ({ ...d, length: clamp(Math.round(c.length * 10) / 10, 3, 60), width: clamp(Math.round(c.width * 10) / 10, 3, 60),
      floors: clamp(prog.mix.floors, ...(FLOORS.complex as [number, number])), roofType: 'flat' }));
  }, [f.type, prog.mix]);
  const payload = payloadOf(f, design, prog);
  const geo = geometryPayload(design, f.type);
  const toggle = (z: string) => setZones((cur) => (cur.includes(z) ? cur.filter((x) => x !== z) : [...cur, z]));
  const setType = (type: string) => {
    setF({ ...f, type });
    if (type !== 'complex' && (type === 'apartment') !== (f.type === 'apartment'))   // house <-> flat: a different typical layout
      setProg((p) => ({ ...p, rooms: typicalRooms(type, Math.max(1, p.rooms.filter((r) => LIVING.includes(r.type)).length || 3), design) }));
    if (type === 'complex') setDesign((d) => ({ ...d, floorHeight: Math.max(d.floorHeight, 3) }));   // typical JK floor-to-floor
    setZones(zonesFor(type));
  };
  /** Basement on/off (house and JK). A house basement gets typical rooms (hall, boiler room, storage) to edit. */
  const setBasement = (on: boolean, height = design.basementHeight) => {
    setDesign((d) => ({ ...d, basement: on, basementHeight: height }));
    if (f.type !== 'house') return;
    setProg((p) => {
      const rest = p.rooms.filter((r) => r.floor > 0);
      if (!on) return { ...p, rooms: rest };
      return p.rooms.some((r) => r.floor === 0) ? p : { ...p, rooms: [...rest, ...basementRooms(design.length * design.width * 0.85)] };
    });
  };
  useEffect(() => {   // the 3D settings panel can switch the basement too: keep the rooms in step
    if (f.type !== 'house') return;
    const has = prog.rooms.some((r) => r.floor === 0);
    if (design.basement !== has) setBasement(design.basement);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [design.basement]);
  const fitPlan = (area: number) => setDesign((d) => {
    const k = Math.sqrt(area / (d.length * d.width));
    return { ...d, length: clamp(Math.round(d.length * k * 10) / 10, 3, 60), width: clamp(Math.round(d.width * k * 10) / 10, 3, 60) };
  });

  /** Save (clients) or lock (guests) the object, then estimate it. Takes explicit values so the AI flow can run it in one go. */
  async function run(form: Form, d: Design, p: Prog, zs: string[]): Promise<boolean> {
    if (!roomsValid(p, form.type)) { setErr('invalid_rooms'); return false; }
    setBusy(true); setErr(null); setRes(null); setAdded(false);
    let ok = false;
    try {
      const body = payloadOf(form, d, p), s = JSON.stringify(body);
      let o = obj;
      if (isClient) { if (!o?.id || sig !== s) { o = await api('/api/v1/objects', { body }); setSig(s); } }
      else o = {};
      setObj(o);
      track('calc_started', { type: String(body?.type || '') });
      setRes(await (o.id ? api(`/api/v1/objects/${o.id}/calculate`, { body: { zones: zs } }) : api('/api/v1/calculate/preview', { body: { ...body, zones: zs } })));
      track('calc_done', { type: String(body?.type || '') });
      ok = true;
    } catch (e: any) { setErr(e.error); }
    setBusy(false);
    return ok;
  }
  async function create() {
    if (!roomsValid(prog, f.type)) { setErr('invalid_rooms'); return; }
    setBusy(true); setErr(null);
    try { setObj(isClient ? await api('/api/v1/objects', { body: payload }) : {}); setSig(JSON.stringify(payload)); } catch (e: any) { setErr(e.error); }
    setBusy(false);
  }
  const calc = () => run(f, design, prog, zones.filter((z) => zonesFor(f.type).includes(z)));
  /** AI description -> form, 3D design, rooms or apartment mix, zones -> estimate, in one go (same on every device). */
  async function describe(fl: Fields, zs: string[], program?: any) {
    const form: Form = { type: fl.type || f.type, rooms: fl.rooms !== null ? String(fl.rooms) : f.rooms, city: fl.city || f.city };
    let d = designFromFields(fl, form.type, design);
    let p: Prog = prog;
    if (form.type === 'complex' && program?.apartments?.length) p = { ...prog, mix: { ...DEFAULT_MIX, ...program } };
    else if (program?.rooms?.length) {
      const rooms: Room[] = program.rooms.filter((r: any) => (ROOM_TYPES as readonly string[]).includes(r.type)).map((r: any) => {
        const base = newRoom(r.type as RoomType, Math.max(1, r.floor || 1));
        return { ...base, length: r.length || base.length, width: r.width || base.width };
      });
      const floors = Math.max(...rooms.map((r) => r.floor));
      if (form.type === 'house' && floors > d.floors) d = { ...d, floors: clamp(floors, ...(FLOORS.house as [number, number])) };
      p = { ...prog, rooms };
    } else if (form.type !== 'complex') p = { ...prog, rooms: typicalRooms(form.type, Number(form.rooms) || 3, d) };
    if (form.type !== 'apartment' && program?.basement) {
      const h = Number(program.basement.height) || (form.type === 'complex' ? 3 : 2.5);
      d = { ...d, basement: true, basementHeight: h };
      if (form.type === 'house' && !p.rooms.some((r) => r.floor === 0)) p = { ...p, rooms: [...p.rooms, ...basementRooms(d.length * d.width * 0.85)] };
    }
    const z = (zs.length ? zs : ZONES).filter((x) => zonesFor(form.type).includes(x));
    setF(form); setDesign(d); setProg(p); setZones(z);
    const ok = await run(form, d, p, z);
    if (ok) requestAnimationFrame(() => estimateRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
    return ok;
  }
  async function addAll() {
    track('add_to_cart');
    if (!me) {   // guest: park the estimate, log in, come back and add it
      savePending({ kind: 'calc', form: f, design, zones, res, program: prog });
      return router.push(loginUrl(lang, `/${lang}/calculator?resume=1`));
    }
    setErr(null);
    try {   // one cart row per offer: the same product can serve several lines (e.g. paint for walls and ceiling)
      const sum = new Map<number, number>();
      for (const ln of res.lines) if (ln.best) sum.set(ln.best.offer_id, (sum.get(ln.best.offer_id) || 0) + Number(ln.best.qty));
      for (const [offer_id, qty] of sum) await api('/api/v1/cart', { body: { offer_id, qty: Math.round(qty * 100) / 100 } });
      setAdded(true); notifyCart();
    } catch (e: any) { setErr(e.error); }
  }
  /** The server recalculates the same object and builds the file, so the document matches the estimate on screen. */
  async function exportDoc(format: 'pdf' | 'docx') {
    setExporting(format); setErr(null);
    try { await downloadFile('/api/v1/calculate/export', { ...payload, zones: zones.filter((z) => zonesFor(f.type).includes(z)), lang, format }, `BMG-smeta.${format}`); }
    catch (e: any) { setErr(e.error); }
    setExporting('');
  }
  const exportButtons = (
    <div className="export-btns">
      <button type="button" className="btn" disabled={!!exporting} onClick={() => exportDoc('pdf')}><Icon name="file" size={16} /> {exporting === 'pdf' ? t('calc.working') : t('calc.export_pdf')}</button>
      <button type="button" className="btn ghost" disabled={!!exporting} onClick={() => exportDoc('docx')}><Icon name="file" size={16} /> {exporting === 'docx' ? t('calc.working') : t('calc.export_word')}</button>
    </div>
  );
  const shown = zonesFor(f.type).filter((z) => zones.includes(z));
  const lines = (z: string) => (res ? res.lines.filter((l: any) => l.zone === z) : []);
  const zoneSum = (z: string) => lines(z).reduce((a: number, l: any) => a + (l.best ? Number(l.best.line_total) : 0), 0);
  const note = (l: any) => (l.notes && l.notes[lang]) || l.note;
  const num = (v: string | number) => Number(v).toLocaleString(LOCALE[lang] || 'ru-RU', { maximumFractionDigits: 2 });
  const unit = (b: string) => (b === 'strip_m' ? 'm' : b.startsWith('doors_') ? t('calc.pcs') : 'm²');
  const g = res?.geometry;
  const jk = f.type === 'complex';
  return (
    <>
      <h1>{t('calc.title')}</h1>
      <Disclaimer />
      {!obj && buyer && !loading && <ProjectDescribe onApply={describe} />}
      <HouseConfigurator design={design} onChange={setDesign} type={f.type} zones={zones} onZone={toggle} rooms={prog.rooms} mix={prog.mix} />
      <div className="calc2">
        <div>
          <div className="card">
            <h2 className="sub">{t('calc.object')}</h2>
            <div className="row">
              <div><label htmlFor="ty">{t('calc.type')}</label>
                <select id="ty" value={f.type} onChange={(e) => setType(e.target.value)} disabled={!!obj}>
                  {objectTypes(features).map((x) => <option key={x} value={x}>{t(`type.${x}`)}</option>)}</select></div>
              <div><label htmlFor="ct">{t('calc.city')}</label><input id="ct" value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} disabled={!!obj} /></div>
            </div>
            <p className="calc-area"><span className="muted small">{t('calc.area')}</span> <b className="num">{payload.area}</b>
              <span className="muted small"> = {jk ? t('prog.jk.from_mix') : <>{design.length} × {design.width}{geo.floors > 1 ? ` × ${geo.floors}` : ''} · {t('studio.from_3d')}</>}</span></p>
            {!obj ? <div className="actions"><button className="btn" disabled={busy} onClick={create}>{t('calc.next')}</button></div>
                  : <div className="actions"><button className="btn ghost" onClick={() => { setObj(null); setRes(null); }}>{t('calc.change')}</button></div>}
          </div>
          {jk ? <ComplexEditor mix={prog.mix} onChange={(mix) => setProg({ ...prog, mix })} disabled={!!obj}
                  basement={design.basement} basementHeight={design.basementHeight} onBasement={setBasement} />
              : <RoomsEditor rooms={prog.rooms} onChange={(rooms) => setProg({ ...prog, rooms })} floors={geo.floors} apt={f.type === 'apartment'}
                  disabled={!!obj} plan={design} onFitPlan={fitPlan}
                  basement={f.type === 'house' && design.basement} basementHeight={design.basementHeight} onBasement={setBasement} />}
          {obj && (
            <div className="card" style={{ marginTop: 16 }}>
              <h2 className="sub">{t('calc.zones')}</h2>
              <p className="muted small" style={{ margin: '0 0 6px' }}>{t('calc.zone_hint')}</p>
              <div className="tabs">
                {zonesFor(f.type).map((z) => (
                  <label key={z} className="check"><input type="checkbox" checked={zones.includes(z)} onChange={() => toggle(z)} />{t(`zone.${z}`)}</label>
                ))}
              </div>
              <button className="btn block" disabled={busy || shown.length === 0} onClick={calc}>{busy ? t('calc.working') : res ? t('calc.recalc') : t('calc.calculate')}</button>
            </div>
          )}
          <ErrorText code={err} />
        </div>
        <aside className="card estimate" id="estimate" ref={estimateRef}>
          <h2 className="sub">{t('calc.estimate')}</h2>
          {!res ? <div className="empty"><Icon name="calc" size={20} /><p style={{ margin: 0 }}>{busy ? t('calc.working') : t('calc.estimate_empty')}</p></div> : (
            <>
              {res.large_object && <div className="notice">{t('calc.large')}</div>}
              <span className="muted small">{t('calc.total')} · {t('calc.approx')}</span>
              <div className="total"><CountUp value={Number(res.total)} format={(n) => money(n, lang)} /></div>
              <div className="export"><b className="small">{t('calc.export')}</b><p className="muted small">{t('calc.export_hint')}</p>{exportButtons}</div>
              <h4>{t('calc.breakdown')}</h4>
              {shown.filter((z) => lines(z).length).map((z, i) => (
                <div className="brk stg" style={{ ['--i' as any]: i }} key={z}><div><b>{t(`zone.${z}`)}</b>
                  <small>{lines(z).map((l: any) => l.category_names[lang]).filter((x: string, j: number, a: string[]) => a.indexOf(x) === j).join(', ')}</small></div>
                  <b>{money(zoneSum(z), lang)}</b></div>
              ))}
              <div className="brk"><span>{t('calc.goods')}</span><b>{money(res.goods_total, lang)}</b></div>
              <div className="brk"><span>{t('calc.delivery')}</span><b>{money(res.delivery_total, lang)}</b></div>
              <Disclaimer />
              <button className="btn block" onClick={addAll} disabled={added}>{added ? <><Icon name="check" /> {t('cart.added')}</> : <><Icon name="cart" /> {t('calc.add_all')}</>}</button>
            </>
          )}
        </aside>
      </div>
      {g && (
        <div className="card bases" style={{ marginTop: 16 }}>
          <h2 className="sub">{t('calc.bases')}</h2>
          <p className="muted small" style={{ marginTop: 0 }}>{t('calc.bases_hint')}</p>
          {g.warnings?.map((w: any) => <div key={w.floor} className="notice">{t('prog.over_plan').replace('{f}', String(w.floor))} ({num(w.rooms_area)} / {num(w.plan_area)} m²)</div>)}
          <dl>
            <div><dt>{t(jk ? 'prog.jk.section' : 'calc.plan')}</dt><dd>{num(g.width)} × {num(g.length)} m · {g.floors} × {num(g.height)} m</dd></div>
            {jk ? <>
              <div><dt>{t('prog.jk.sections')}</dt><dd>{g.sections}</dd></div>
              <div><dt>{t('prog.jk.apartments')}</dt><dd>{num(g.apartments)}</dd></div>
              <div><dt>{t('prog.jk.common')}</dt><dd>{num(g.common_area)} m²</dd></div>
            </> : <div><dt>{t('calc.spaces')}</dt><dd>{g.rooms} / {g.spaces}{g.generated ? ` · ${t('prog.generated')}` : ''}</dd></div>}
            {g.basement && <div><dt>{t('prog.basement_h')}</dt><dd>{num(g.basement_height)} m · {num(g.basement_area)} m²</dd></div>}
            {BASES.filter((b) => Number(g.bases[b]) > 0).map((b) => <div key={b}><dt>{t(`calc.basis.${b}`)}</dt><dd>{num(g.bases[b])} {unit(b)}</dd></div>)}
          </dl>
        </div>
      )}
      {res && <div className="export-bar"><span className="muted small">{t('calc.export_hint')}</span>{exportButtons}</div>}
      {res && <ShareEstimate payload={payload} zones={zones.filter((z) => zonesFor(f.type).includes(z))} />}
      {res?.labour && res.labour.lines.length > 0 && (
        <div className="card" style={{ marginTop: 16 }}>
          <h3>🛠 {t('labour.title')}</h3>
          <p className="muted small">{t('labour.hint')}</p>
          <table><tbody>{res.labour.lines.map((l: any) => (
            <tr key={l.work}><td>{t(`work.${l.work}`)}</td><td className="n">{num(l.qty)} {l.unit === 'pcs' ? t('calc.pcs') : l.unit === 'm3' ? 'm³' : 'm²'}</td>
              <td className="n">{l.price ? `${money(l.price, lang)}` : t('labour.no_masters')}</td><td className="n">{l.sum ? money(l.sum, lang) : '—'}</td></tr>))}</tbody></table>
          <p className="price">{t('labour.total')}: {money(res.labour.total, lang)}</p>
          <a className="btn small ghost" href={`/${lang}/masters`}>{t('labour.find')}</a>
        </div>)}
      {res && shown.filter((z) => lines(z).length).map((z) => (
        <div key={z} className="card" style={{ marginTop: 16 }}>
          <h2 className="sub">{t(`zone.${z}`)}</h2>
          <div className="table-wrap"><table className="calc-table">
            <thead><tr><th>{t('calc.material')}</th><th>{t('calc.qty')}</th><th>{t('calc.offer')}</th><th>{t('calc.sum')}</th></tr></thead>
            <tbody>{lines(z).map((l: any, i: number) => (
              <tr key={l.key || i} className="stg" style={{ ['--i' as any]: i }}>
                <td data-label={t('calc.material')}><b>{l.category_names[lang]}</b>{note(l) && <div className="muted small">{note(l)}</div>}
                  {l.basis_area && <div className="formula small">{t(`calc.basis.${l.basis}`)}: {num(l.basis_area)} {unit(l.basis)} × {l.per_m2} = {num(l.need)} {l.need_unit}</div>}
                  {l.norm_reviewed ? (l.norm_source === 'standard' && <div className="tag ok">{t('calc.norm_std')}</div>) : <div className="tag">{t('calc.norm_ai')}</div>}</td>
                <td data-label={t('calc.qty')}><b>{num(l.qty)} {l.unit}</b>{l.need_unit && l.unit !== l.need_unit && <div className="muted small">{t('calc.need')}: {num(l.need)} {l.need_unit}</div>}</td>
                <td data-label={t('calc.offer')}>{l.best ? <>{l.best.product}<div className="muted small">{l.best.seller} · {money(l.best.unit_price, lang)}
                  {l.best.unit_mismatch && <> · <Icon name="warn" size={13} /> {t('calc.unit_mismatch')}</>}
                  {l.best.assumed_pack && <> · {t('calc.assumed_pack').replace('{n}', `${num(l.best.assumed_pack)} ${l.need_unit}`)}</>}</div></> : <span className="muted">{t('calc.no_offer')}</span>}</td>
                <td data-label={t('calc.sum')}>{l.best ? money(l.best.line_total, lang) : '—'}</td>
              </tr>))}</tbody>
          </table></div>
        </div>
      ))}
    </>
  );
}
