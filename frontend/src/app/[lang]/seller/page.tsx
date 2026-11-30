'use client';
import { useCallback, useEffect, useState } from 'react';
import { ErrorText, RequireAuth } from '@/components/Bits';
import ImportWizard from '@/components/ImportWizard';
import { useLang, useT } from '@/components/Providers';
import { api, money } from '@/lib/api';

export default function SellerPage() {
  return <RequireAuth role="seller"><Cabinet /></RequireAuth>;
}

function Cabinet() {
  const t = useT();
  const [me, setMe] = useState<any>(null);
  const [tab, setTab] = useState('import');
  useEffect(() => { api('/api/v1/sellers/me').then(setMe).catch(() => {}); }, []);
  if (!me) return <p className="muted">…</p>;
  // Self-registered seller sees no cabinet until staff approves
  if (me.status !== 'approved') {
    return <div className="card"><h1>{t('seller.cabinet')}</h1>
      <p>{me.status === 'blocked' ? t('seller.blocked') : t('seller.pending')}</p></div>;
  }
  const tabs = ['import', 'offers', 'delivery', 'files', 'orders', 'invoices', 'analytics', 'profile'];
  return (
    <>
      <h1>{t('seller.cabinet')}</h1>
      <div className="tabs">{tabs.map((x) =>
        <button key={x} className={`btn ${tab === x ? 'on' : ''}`} onClick={() => setTab(x)}>{t(`seller.tab.${x}`)}</button>)}</div>
      {tab === 'import' && <Import />}
      {tab === 'offers' && <Offers />}
      {tab === 'delivery' && <Delivery />}
      {tab === 'files' && <Files />}
      {tab === 'orders' && <Orders />}
      {tab === 'invoices' && <Invoices />}
      {tab === 'analytics' && <Analytics />}
      {tab === 'profile' && <Profile me={me} onSaved={setMe} />}
    </>
  );
}

/** Data for the seller's own e-invoice to the client: BMG assembles it, the seller checks, confirms and signs it
 * at the e-invoice operator. Sellers never see BMG's tax accounting. */
function Invoices() {
  const t = useT();
  const lang = useLang();
  const [rows, setRows] = useState<any[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api('/api/v1/sellers/me/invoices').then(setRows).catch((e) => setErr(e.error)), []);
  useEffect(() => { load(); }, [load]);
  async function confirmDoc(id: number) {
    setErr(null);
    try { await api(`/api/v1/sellers/me/invoices/${id}/confirm`, { body: {} }); load(); } catch (e: any) { setErr(e.error); }
  }
  return (
    <div className="card table-wrap"><p className="muted small">{t('seller.inv.hint')}</p><ErrorText code={err} />
      {rows && rows.length === 0 && <p className="muted">{t('seller.inv.none')}</p>}
      {rows && rows.length > 0 && <table><thead><tr><th>{t('acc.number')}</th><th>{t('order.number')}</th><th>{t('seller.inv.buyer')}</th><th>{t('acc.base')}</th><th>{t('acc.vat')}</th><th>{t('acc.total')}</th><th /></tr></thead>
        <tbody>{rows.map((d) => (
          <tr key={d.id}><td>{d.number}<div className="muted small">{d.date}</div></td><td>#{d.order_id}</td>
            <td>{d.client?.type === 'legal' ? `${d.client.name} · ${d.client.inn}` : t('seller.inv.individual')}</td>
            <td>{money(d.base, lang)}</td><td>{money(d.vat, lang)} ({d.vat_rate}%)</td><td><b>{money(d.total, lang)}</b></td>
            <td>{d.status === 'draft' ? <button className="btn small" onClick={() => confirmDoc(d.id)}>{t('seller.inv.confirm')}</button>
              : <span className={`tag ${d.status === 'posted' ? 'ok' : 'bad'}`}>{t(`acc.doc.${d.status}`)}</span>}</td></tr>))}</tbody></table>}
    </div>
  );
}

function Import() {
  return <ImportWizard base="/api/v1/sellers/me/imports" />;
}

function Offers() {
  const t = useT();
  const lang = useLang();
  const [rows, setRows] = useState<any[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api('/api/v1/sellers/me/offers').then(setRows).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  async function save(o: any, field: string, v: string) {
    setErr(null);
    try { await api(`/api/v1/sellers/me/offers/${o.id}`, { method: 'PATCH', body: { [field]: v } }); load(); } catch (e: any) { setErr(e.error); }
  }
  const days = (o: any) => Math.floor((Date.now() - new Date(o.confirmed_at).getTime()) / 86400000);
  const stale = rows.filter((o) => o.active && days(o) >= 5).length;
  async function confirmAll() {
    setErr(null);
    try { await api('/api/v1/sellers/me/offers/confirm', { method: 'POST', body: {} }); load(); } catch (e: any) { setErr(e.error); }
  }
  return (
    <div className="card table-wrap">
      <ErrorText code={err} />
      {rows.length > 0 && <div className={stale ? 'notice' : 'muted small'} style={{ marginBottom: 12 }}>
        {stale ? t('offers.stale_warn').replace('{n}', String(stale)) : t('offers.fresh_hint')}{' '}
        <button className="btn small" onClick={confirmAll}>👌 {t('offers.confirm_all')}</button></div>}
      {rows.length === 0 ? <p className="muted">{t('offers.empty')}</p> : (
        <table><thead><tr><th>{t('calc.material')}</th><th>{t('product.price')}</th><th>{t('product.stock')}</th><th>{t('offers.cost')}</th><th /></tr></thead>
          <tbody>{rows.map((o) => (
            <tr key={o.id}><td>{o.product}<div className="muted small">{o.category} · <span className={days(o) >= 5 ? 'error' : ''}>{t('offers.age').replace('{n}', String(days(o)))}</span></div></td>
              {['price', 'stock', 'cost_price'].map((f) => (
                <td key={f}><input style={{ minWidth: 90 }} defaultValue={o[f] ?? ''} onBlur={(e) => e.target.value !== (o[f] ?? '') && save(o, f, e.target.value)} aria-label={f} /></td>))}
              <td><button className="btn ghost small" onClick={async () => { await api(`/api/v1/sellers/me/offers/${o.id}`, { method: 'PATCH', body: { active: !o.active } }); load(); }}>{o.active ? t('offers.on') : t('offers.off')}</button></td></tr>))}
          </tbody></table>)}
    </div>
  );
}

function Delivery() {
  const t = useT();
  const lang = useLang();
  const [rows, setRows] = useState<any[]>([]);
  const [f, setF] = useState({ region: '', cost: '0', restrictions: '' });
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api('/api/v1/sellers/me/delivery-rules').then(setRows).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  async function add() {
    setErr(null);
    try { await api('/api/v1/sellers/me/delivery-rules', { body: f }); setF({ region: '', cost: '0', restrictions: '' }); load(); }
    catch (e: any) { setErr(e.error); }
  }
  return (
    <div className="card">
      <p className="muted small">{t('delivery.hint')}</p>
      <div className="row">
        <div><label htmlFor="rg">{t('delivery.region')}</label><input id="rg" value={f.region} onChange={(e) => setF({ ...f, region: e.target.value })} /></div>
        <div><label htmlFor="rc">{t('delivery.cost')}</label><input id="rc" type="number" min="0" value={f.cost} onChange={(e) => setF({ ...f, cost: e.target.value })} /></div>
        <div><label htmlFor="rr">{t('delivery.restrictions')}</label><input id="rr" value={f.restrictions} onChange={(e) => setF({ ...f, restrictions: e.target.value })} /></div>
        <div style={{ flex: '0 0 auto' }}><button className="btn" disabled={!f.region.trim()} onClick={add}>{t('add')}</button></div>
      </div>
      <ErrorText code={err} />
      <table><tbody>{rows.map((r) => (
        <tr key={r.id}><td>{r.region}</td><td>{money(r.cost, lang)}</td><td className="muted">{r.restrictions}</td>
          <td><button className="btn ghost small" onClick={async () => { await api(`/api/v1/sellers/me/delivery-rules/${r.id}`, { method: 'DELETE' }); load(); }}>✕</button></td></tr>))}</tbody></table>
    </div>
  );
}

function Files() {
  const t = useT();
  const [rows, setRows] = useState<any[]>([]);
  const [kind, setKind] = useState('document');
  const [title, setTitle] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api('/api/v1/sellers/me/files').then(setRows).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  async function upload(file: File) {
    setErr(null);
    const fd = new FormData(); fd.append('file', file); fd.append('kind', kind); fd.append('title', title);
    try { await api('/api/v1/sellers/me/files', { form: fd }); setTitle(''); load(); } catch (e: any) { setErr(e.error); }
  }
  return (
    <div className="card">
      <p className="muted small">{t('files.hint')}</p>
      <div className="row">
        <div><label htmlFor="fk">{t('files.kind')}</label><select id="fk" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="document">{t('files.document')}</option><option value="photo">{t('files.photo')}</option></select></div>
        <div><label htmlFor="ft">{t('files.title')}</label><input id="ft" maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div><label htmlFor="ff">{t('files.file')}</label>
          <input id="ff" type="file" accept={kind === 'photo' ? '.jpg,.jpeg,.png,.webp' : '.pdf,.docx'} onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} /></div>
      </div>
      <ErrorText code={err} />
      <table><tbody>{rows.map((r) => (
        <tr key={r.id}><td>{t(`files.${r.kind}`)}</td><td>{r.title}</td><td>{r.type}</td><td>{Math.round(r.size / 1024)} KB</td>
          <td><button className="btn ghost small" onClick={async () => { await api(`/api/v1/sellers/me/files/${r.id}`, { method: 'DELETE' }); load(); }}>✕</button></td></tr>))}</tbody></table>
    </div>
  );
}

function Orders() {
  const t = useT();
  const [rows, setRows] = useState<any[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api('/api/v1/sellers/me/orders').then(setRows).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  async function act(id: number, action: string, body: any = {}) {
    setErr(null);
    try { await api(`/api/v1/sellers/me/orders/${id}/${action}`, { method: 'POST', body }); load(); } catch (e: any) { setErr(e.error); }
  }
  const lang = useLang();
  const d = (o: any) => o.delivery || {};
  return (
    <div className="grid">{rows.length === 0 && <p className="muted">{t('orders.empty')}</p>}
      {rows.map((o) => (
        <div className="card" key={o.id}><h3>#{o.id} <span className="tag">{t(`stage.${o.stage}`)}</span></h3>
          {o.delivery_by === 'bmg' && <p className="notice small">🛵 {t('orders.courier_pickup')}</p>}
          {o.stage === 'new' && o.accept_by && <p className="notice small">⏰ {t('stage.accept_by')} {new Date(o.accept_by).toLocaleString(lang, { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' })}</p>}
          <p className="small">📍 {o.city}, {d(o).address}{d(o).landmark ? ` (${d(o).landmark})` : ''}{d(o).floor != null ? ` · ${d(o).floor} ${t('addr.floor').toLowerCase()}` : ''}{d(o).unloading ? ` · ${t('addr.unloading')}` : ''}</p>
          {d(o).lat && <p className="small"><a href={`https://yandex.uz/maps/?pt=${d(o).lng},${d(o).lat}&z=17&l=map`} target="_blank" rel="noopener noreferrer">🗺 {t('addr.open_map')}</a></p>}
          <p className="muted small">🗓 {d(o).delivery_date || t('addr.asap')}{d(o).delivery_slot ? ` · ${t(`addr.slot_${d(o).delivery_slot}`)}` : ''}{d(o).contact_phone ? ` · 📞 ${d(o).contact_phone}` : ''} · {t(`order.mode_${o.payment_mode}`)}</p>
          {d(o).comment && <p className="small">💬 {d(o).comment}</p>}
          <ul>{o.items.map((i: any) => <li key={i.id}>{i.name} × {Number(i.qty)} {i.fulfilled && '✓'}</li>)}</ul>
          {o.reject_reason && <p className="muted small">{t(`reject.${o.reject_reason}`)}</p>}
          {o.status === 'paid' && <div className="actions">
            {o.stage === 'new' && <button className="btn small" onClick={() => act(o.id, 'accept')}>✅ {t('orders.accept')}</button>}
            {['new', 'accepted'].includes(o.stage) && <button className="btn small ghost" onClick={() => act(o.id, 'ship')}>🚚 {t('orders.ship')}</button>}
            {['new', 'accepted', 'shipping'].includes(o.stage) && <button className="btn small ghost" onClick={() => act(o.id, 'fulfill')}>📦 {t('orders.fulfill')}</button>}
            {['new', 'accepted'].includes(o.stage) && <>
              <button className="btn small ghost" onClick={() => confirm(t('orders.reject_confirm')) && act(o.id, 'reject', { reason: 'out_of_stock' })}>❌ {t('reject.out_of_stock')}</button>
              <button className="btn small ghost" onClick={() => confirm(t('orders.reject_confirm')) && act(o.id, 'reject', { reason: 'cannot_deliver' })}>❌ {t('reject.cannot_deliver')}</button></>}
          </div>}</div>))}
      <ErrorText code={err} />
    </div>
  );
}

function Analytics() {
  const t = useT();
  const lang = useLang();
  const [a, setA] = useState<any>(null);
  const [amount, setAmount] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  useEffect(() => { api('/api/v1/sellers/me/analytics').then(setA).catch(() => {}); }, []);
  async function payout() {
    setErr(null); setOk(false);
    try { await api('/api/v1/sellers/me/payouts', { body: { amount } }); setOk(true); } catch (e: any) { setErr(e.error); }
  }
  if (!a) return <p className="muted">…</p>;
  return (
    <div className="card">
      <p className="notice">{t('analytics.internal')}</p>
      <div className="grid">
        <div><span className="muted">{t('analytics.orders')}</span><div className="price">{a.orders}</div></div>
        <div><span className="muted">{t('analytics.revenue')}</span><div className="price">{money(a.revenue, lang)}</div></div>
        <div><span className="muted">{t('analytics.commission')}</span><div className="price">{money(a.commission, lang)}</div></div>
        {a.margin !== undefined ? <div><span className="muted">{t('analytics.margin')}</span><div className="price">{money(a.margin, lang)}</div></div>
          : <div className="muted small">{t('analytics.no_cost')}</div>}
        <div><span className="muted">{t('analytics.payable')}</span><div className="price">{money(a.payable_balance, lang)}</div></div>
      </div>
      <h3>{t('analytics.top')}</h3>
      <table><tbody>{a.top.map((x: any) => <tr key={x.name}><td>{x.name}</td><td>{money(x.revenue, lang)}</td></tr>)}</tbody></table>
      <h3>{t('analytics.payout')}</h3>
      <div className="row"><div><input type="number" min="1" value={amount} onChange={(e) => setAmount(e.target.value)} aria-label={t('wallet.amount')} /></div>
        <div style={{ flex: '0 0 auto' }}><button className="btn" disabled={!amount} onClick={payout}>{t('analytics.request_payout')}</button></div></div>
      {ok && <p className="ok">{t('analytics.payout_sent')}</p>}<ErrorText code={err} />
      <MarketPosition />
    </div>
  );
}

/** The seller's indexed prices against the published BMG index median (shown only while the index is on). */
function MarketPosition() {
  const t = useT();
  const lang = useLang();
  const [rows, setRows] = useState<any[] | null>(null);
  useEffect(() => { api(`/api/v1/seller/price-position?lang=${lang}`).then(setRows).catch(() => setRows(null)); }, [lang]);
  if (rows === null) return null;
  return (
    <>
      <h3>{t('seller.index_title')}</h3>
      <p className="muted small">{t('seller.index_hint')}</p>
      {rows.length === 0 ? <p className="muted small">{t('seller.index_none')}</p> : (
        <table><thead><tr><th>{t('index.item')}</th><th>{t('index.city')}</th><th>{t('seller.index_mine')}</th><th>{t('index.median')}</th><th>%</th></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={`${r.slug}-${r.city}`}><td>{r.item}</td><td>{r.city}</td><td>{money(r.my_price, lang)}</td><td>{money(r.median, lang)}</td>
              <td><span className={`tag ${Number(r.diff_percent) > 0 ? 'bad' : 'ok'}`}>{Number(r.diff_percent) > 0 ? '+' : ''}{r.diff_percent}%</span></td></tr>))}</tbody></table>)}
    </>
  );
}

function Profile({ me, onSaved }: { me: any; onSaved: (m: any) => void }) {
  const t = useT();
  const [f, setF] = useState({ company_name: me.company_name, description: me.description, contact_phone: me.contact_phone,
    inn: me.inn || '', bank_account: me.bank_account || '', bank_mfo: me.bank_mfo || '', bank_name: me.bank_name || '' });
  const bank: [keyof typeof f, number][] = [['inn', 9], ['bank_account', 24], ['bank_mfo', 5], ['bank_name', 120]];
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  async function save() {
    setErr(null); setOk(false);
    try { onSaved(await api('/api/v1/sellers/me', { method: 'PATCH', body: f })); setOk(true); } catch (e: any) { setErr(e.error); }
  }
  return (
    <div className="card">
      <div className="field"><label htmlFor="cn">{t('login.company')}</label><input id="cn" value={f.company_name} onChange={(e) => setF({ ...f, company_name: e.target.value })} /></div>
      <div className="field"><label htmlFor="cp">{t('seller.contact_phone')}</label><input id="cp" value={f.contact_phone} onChange={(e) => setF({ ...f, contact_phone: e.target.value })} /></div>
      <div className="field"><label htmlFor="cd">{t('seller.description')}</label><textarea id="cd" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></div>
      <h3>{t('seller.bank')}</h3>
      <p className="muted small">{t('seller.bank_note')}</p>
      <div className="row">{bank.map(([k, n]) => (
        <div key={k}><label htmlFor={`b-${k}`}>{t(`seller.${k}`)}</label>
          <input id={`b-${k}`} maxLength={n} inputMode={k === 'bank_name' ? 'text' : 'numeric'} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></div>))}</div>
      <p className="muted small">{t('seller.commission')}: {me.commission_percent}%</p>
      <button className="btn" onClick={save}>{t('save')}</button>{ok && <span className="ok"> ✓</span>}<ErrorText code={err} />
    </div>
  );
}
