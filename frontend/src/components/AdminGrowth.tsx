'use client';
import { useCallback, useEffect, useState } from 'react';
import { ErrorText } from '@/components/Bits';
import { useLang } from '@/components/Providers';
import { api, money } from '@/lib/api';

/** Admin tabs for the growth features: builders (prorabs), their payouts, and the price index basket. */
function useList(url: string) {
  const [rows, setRows] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api(url).then(setRows).catch((e) => setErr(e.error)), [url]);
  useEffect(() => { load(); }, [load]);
  return { rows, err, load, setErr };
}

export function ProrabsAdmin({ t }: any) {
  const lang = useLang();
  const { rows, err, load, setErr } = useList('/admin-api/prorabs');
  async function set(id: number, status: string) {
    setErr(null);
    try { await api(`/admin-api/prorabs/${id}`, { method: 'PUT', body: { status } }); load(); } catch (e: any) { setErr(e.error); }
  }
  if (!rows) return <ErrorText code={err} />;
  const sh = rows.share_30d;
  return (
    <div className="card table-wrap"><ErrorText code={err} />
      {!rows.on && <p className="notice">{t('admin.prorab.off')}</p>}
      <p><b>{t('admin.prorab.share', { via: sh.via_prorab, total: sh.orders, percent: sh.percent })}</b></p>
      {rows.prorabs.length === 0 ? <p className="muted">{t('admin.prorab.none')}</p> : (
        <table><tbody>{rows.prorabs.map((p: any) => (
          <tr key={p.id}>
            <td><b>{p.name}</b><div className="muted small">{p.city} · {p.phone}</div>{p.about && <div className="small">{p.about}</div>}</td>
            <td><span className={`tag ${p.status === 'approved' ? 'ok' : p.status === 'blocked' ? 'bad' : ''}`}>{t(`prorab.status.${p.status}`)}</span>
              {p.launch_partner && <div className="muted small">{t('admin.prorab.launch')}</div>}
              {p.rate_percent && <div className="small">{p.rate_percent}%</div>}</td>
            <td className="small">{t('prorab.orders')}: {p.orders}<br />{t('prorab.earned')}: {money(p.credited, lang)}<br />{t('prorab.balance')}: {money(p.balance, lang)}</td>
            <td className="actions" style={{ margin: 0 }}>
              {p.status !== 'approved' && <button className="btn small" onClick={() => set(p.id, 'approved')}>{t('admin.prorab.approve')}</button>}
              {p.status !== 'blocked' && <button className="btn ghost small" onClick={() => confirm(t('admin.prorab.block') + '?') && set(p.id, 'blocked')}>{t('admin.prorab.block')}</button>}</td>
          </tr>))}</tbody></table>)}
    </div>
  );
}

export function ProrabPayoutsAdmin({ t }: any) {
  const lang = useLang();
  const { rows, err, load, setErr } = useList('/admin-api/prorab-payouts?status=requested');
  async function decide(id: number, paid: boolean) {
    setErr(null);
    try { await api(`/admin-api/prorab-payouts/${id}`, { body: { paid } }); load(); } catch (e: any) { setErr(e.error); }
  }
  return (
    <div className="card table-wrap"><ErrorText code={err} />
      {rows?.length === 0 && <p className="muted">{t('admin.payout.none')}</p>}
      <table><tbody>{rows?.map((x: any) => (
        <tr key={x.id}><td><b>{x.prorab}</b><div className="muted small">{new Date(x.created_at).toLocaleString()}</div></td>
          <td className="price">{money(x.amount, lang)}</td>
          <td className="small"><code>{x.card_number}</code><div>{x.card_holder}</div></td>
          <td className="actions" style={{ margin: 0 }}>
            <button className="btn small" onClick={() => confirm(`${money(x.amount, lang)} → ${x.card_number}?`) && decide(x.id, true)}>{t('admin.payout.paid_btn')}</button>
            <button className="btn ghost small" onClick={() => decide(x.id, false)}>{t('admin.payout.reject_btn')}</button></td></tr>))}</tbody></table>
    </div>
  );
}

const FIELDS = ['slug', 'name_uz', 'name_ru', 'name_en', 'category_slug', 'grade', 'unit', 'keyword'];
const EMPTY = { id: 0, slug: '', name_uz: '', name_ru: '', name_en: '', category_slug: '', grade: '', unit: '', keyword: '', active: true, position: 0 };

export function PriceIndexAdmin({ t }: any) {
  const lang = useLang();
  const { rows, err, load, setErr } = useList('/admin-api/price-index/items');
  const [item, setItem] = useState<any>(null);
  const [post, setPost] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  async function run() {
    setErr(null); setBusy(true);
    try { await api('/admin-api/price-index/run', { body: {} }); load(); } catch (e: any) { setErr(e.error); } finally { setBusy(false); }
  }
  async function save() {
    setErr(null);
    try {
      await api(item.id ? `/admin-api/price-index/items/${item.id}` : '/admin-api/price-index/items', { method: item.id ? 'PUT' : 'POST', body: item });
      setItem(null); load();
    } catch (e: any) { setErr(e.error); }
  }
  async function makePost() {
    setErr(null);
    try { setPost(await api('/admin-api/price-index/post')); } catch (e: any) { setErr(e.error); }
  }
  if (!rows) return <ErrorText code={err} />;
  return (
    <div className="card"><ErrorText code={err} />
      <p><span className={`tag ${rows.public ? 'ok' : ''}`}>{rows.public ? t('admin.index.public_on') : t('admin.index.public_off')}</span>{' '}
        {rows.last_run && <span className="muted small">{t('admin.index.last_run', { date: rows.last_run.date, rows: rows.last_run.rows })}</span>}</p>
      <div className="actions">
        <button className="btn" disabled={busy} onClick={run}>{t('admin.index.run')}</button>
        <button className="btn ghost" onClick={makePost}>{t('admin.index.post')}</button>
        {!item && <button className="btn ghost" onClick={() => setItem({ ...EMPTY })}>{t('admin.index.add')}</button>}
      </div>
      {post && <div className="adm-form">{(['uz', 'ru'] as const).map((l) => (
        <div className="field" key={l}><label htmlFor={`post-${l}`}>{l}</label>
          <textarea id={`post-${l}`} rows={12} readOnly value={post.text[l]} onFocus={(e) => e.target.select()} /></div>))}</div>}
      {item && <div className="adm-form">
        {FIELDS.map((k) => <div className="field" key={k}><label htmlFor={`ix-${k}`}>{t(`admin.index.f.${k}`)}</label>
          <input id={`ix-${k}`} value={item[k]} onChange={(e) => setItem({ ...item, [k]: e.target.value })} /></div>)}
        <label className="check"><input type="checkbox" checked={item.active} onChange={(e) => setItem({ ...item, active: e.target.checked })} />{t('masters.active')}</label>
        <div className="actions"><button className="btn" onClick={save}>{t('save')}</button><button className="btn ghost" onClick={() => setItem(null)}>✕</button></div>
      </div>}
      <div className="table-wrap"><table>
        <thead><tr><th>{t('index.item')}</th><th>{t('admin.index.f.category_slug')}</th><th>{t('admin.index.products')}</th><th>{t('admin.index.last')}</th><th /></tr></thead>
        <tbody>{rows.items.map((x: any) => (
          <tr key={x.id} style={x.active ? undefined : { opacity: 0.5 }}>
            <td><b>{x[`name_${lang === 'oz' ? 'uz' : lang}`] || x.name_ru}</b><div className="muted small">{x.slug}</div></td>
            <td className="small">{x.category_slug}{x.grade && ` · ${x.grade}`}{x.unit && ` · ${x.unit}`}{x.keyword && ` · “${x.keyword}”`}</td>
            <td>{x.products}</td>
            <td className="small">{x.last ? <>{money(x.last.median, lang)}<div className="muted">{x.last.city} · {x.last.date} · {t('index.sellers')}: {x.last.sellers}</div></> : '—'}</td>
            <td><button className="btn ghost small" onClick={() => setItem({ ...x })}>{t('masters.edit')}</button></td></tr>))}</tbody></table></div>
    </div>
  );
}
