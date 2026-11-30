'use client';
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { ErrorText } from '@/components/Bits';
import { useAuth, useLang, useT } from '@/components/Providers';
import { api, money } from '@/lib/api';
import { useFeatures } from '@/lib/features';

/** Builder cabinet: apply, share estimate links, see clients' orders and bonuses, withdraw to a card. */
export default function ProrabPage() {
  const t = useT();
  const lang = useLang();
  const { me } = useAuth();
  const features = useFeatures();
  const [data, setData] = useState<any>(null);
  const [orders, setOrders] = useState<any[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async () => {
    const d = await api('/api/v1/prorab/me');
    setData(d);
    if (d.profile) setOrders(await api('/api/v1/prorab/orders'));
  }, []);
  useEffect(() => {
    if (features.prorab && me?.role === 'client') load().catch((e) => setErr(e.error));
  }, [features.prorab, me, load]);

  if (!features.prorab) return <><h1>{t('prorab.title')}</h1><p className="muted">{t('prorab.soon')}</p></>;
  const rules = data?.rules;
  return (
    <>
      <h1>{t('prorab.title')}</h1>
      <p className="lead">{t('prorab.hero')}</p>
      <ol className="card small" style={{ marginTop: 16 }}>
        <li>{t('prorab.how1')}</li>
        <li>{t('prorab.how2')}</li>
        <li>{t('prorab.how3', { days: rules?.hold_days ?? 14 })}</li>
        <li>{t('prorab.how4', { min: money(rules?.payout_min ?? 100000, lang) })}</li>
      </ol>
      {!me && <p style={{ marginTop: 16 }}><Link className="btn" href={`/${lang}/login`}>{t('nav.login')}</Link></p>}
      <ErrorText code={err} />
      {data && <ProfileForm t={t} profile={data.profile} onSaved={load} />}
      {data?.profile?.status === 'approved' && <Cabinet t={t} lang={lang} data={data} orders={orders} reload={load} />}
    </>
  );
}

function ProfileForm({ t, profile, onSaved }: any) {
  const [f, setF] = useState({ name: profile?.name || '', city: profile?.city || 'Tashkent', about: profile?.about || '',
    card_number: '', card_holder: profile?.card_holder || '' });
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  async function save() {
    setErr(null); setOk(false);
    try { await api('/api/v1/prorab/me', { body: f }); setOk(true); onSaved(); } catch (e: any) { setErr(e.error); }
  }
  const field = (k: keyof typeof f, ph?: string) => (
    <div className="field" key={k}><label htmlFor={`pf-${k}`}>{t(`prorab.f.${k === 'card_number' ? 'card' : k === 'card_holder' ? 'holder' : k}`)}</label>
      <input id={`pf-${k}`} value={f[k]} placeholder={ph} inputMode={k === 'card_number' ? 'numeric' : undefined}
        onChange={(e) => setF({ ...f, [k]: e.target.value })} /></div>);
  return (
    <div className="card" style={{ marginTop: 16 }}>
      <h2>{t('prorab.apply_title')}</h2>
      {profile && <p><span className={`tag ${profile.status === 'approved' ? 'ok' : profile.status === 'blocked' ? 'bad' : ''}`}>
        {t(`prorab.status.${profile.status}`)}</span></p>}
      <div className="adm-form">
        {field('name')}{field('city')}{field('about')}
        {field('card_number', profile?.card || '')}{field('card_holder')}
      </div>
      <button className="btn" onClick={save}>{profile ? t('prorab.save') : t('prorab.apply')}</button>
      {ok && <span className="muted small" style={{ marginLeft: 8 }}>✓</span>}
      <ErrorText code={err} />
    </div>
  );
}

function Cabinet({ t, lang, data, orders, reload }: any) {
  const p = data.profile;
  const r = data.rules;
  const [amount, setAmount] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [copied, setCopied] = useState<number | null>(null);
  async function payout() {
    setErr(null);
    try { await api('/api/v1/prorab/payout', { body: { amount: amount || data.balance } }); setAmount(''); reload(); }
    catch (e: any) { setErr(e.error); }
  }
  function copy(s: any) {
    navigator.clipboard?.writeText(`${window.location.origin}/${lang}/e/${s.token}`);
    setCopied(s.id); setTimeout(() => setCopied(null), 1500);
  }
  return (
    <>
      <div className="card" style={{ marginTop: 16 }}>
        <p><b>{t('prorab.rate', { percent: p.rate_percent })}</b></p>
        {p.launch_partner && <p className="muted small">{t('prorab.launch', { until: r.launch_until })}</p>}
        <p className="muted small">{t('prorab.tariff', { percent: r.tariff_fee_percent, n: r.tariff_min_orders })}</p>
        <p className="muted small">{t('prorab.markup_note')}</p>
        <div className="grid" style={{ marginTop: 12 }}>
          <div><div className="muted small">{t('prorab.balance')}</div><div className="price">{money(data.balance, lang)}</div></div>
          <div><div className="muted small">{t('prorab.pending')}</div><div>{money(data.pending, lang)}</div></div>
          <div><div className="muted small">{t('prorab.earned')}</div><div>{money(data.earned, lang)}</div></div>
          <div><div className="muted small">{t('prorab.orders_count')}</div><div>{data.orders}</div></div>
        </div>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <h2>{t('prorab.payout_title')}</h2>
        {data.payout_requested ? <p className="muted">{t('prorab.payout_requested')}</p> : <>
          <div className="row"><div><label htmlFor="pa">{t('prorab.payout_amount')}</label>
            <input id="pa" type="number" min={0} value={amount} placeholder={data.balance} onChange={(e) => setAmount(e.target.value)} /></div></div>
          <button className="btn" onClick={payout}>{t('prorab.payout_btn')}</button>
          <p className="muted small">{t('prorab.how4', { min: money(r.payout_min, lang) })}</p></>}
        <ErrorText code={err} />
      </div>

      <div className="card table-wrap" style={{ marginTop: 16 }}>
        <h2>{t('prorab.links_title')}</h2>
        <Link className="btn ghost small" href={`/${lang}/calculator`}>{t('prorab.new_link')}</Link>
        {data.shares.length === 0 ? <p className="muted">{t('prorab.links_none')}</p> : (
          <table><thead><tr><th>{t('share.name')}</th><th>{t('prorab.views')}</th><th>{t('prorab.referrals')}</th><th>{t('prorab.orders')}</th><th /></tr></thead>
            <tbody>{data.shares.map((s: any) => (
              <tr key={s.id}><td>{s.title || `#${s.id}`}</td><td>{s.views}</td><td>{s.referrals}</td><td>{s.orders}</td>
                <td><button className="btn ghost small" onClick={() => copy(s)}>{copied === s.id ? t('prorab.copied') : t('prorab.copy')}</button></td></tr>))}</tbody></table>)}
      </div>

      <div className="card table-wrap" style={{ marginTop: 16 }}>
        <h2>{t('prorab.orders_title')}</h2>
        {orders.length === 0 ? <p className="muted">{t('prorab.orders_none')}</p> : (
          <table><thead><tr><th>{t('prorab.order_no')}</th><th>{t('index.city')}</th><th>{t('prorab.goods')}</th><th>{t('prorab.bonus')}</th></tr></thead>
            <tbody>{orders.map((o: any) => (
              <tr key={o.number}><td>{o.number}<div className="muted small">{new Date(o.created_at).toLocaleDateString()} · {t(`status.${o.order_status}`)}</div></td>
                <td>{o.city}</td><td>{money(o.goods_total, lang)}</td>
                <td>{money(o.amount, lang)} ({o.percent}%)<div className="muted small">{t(`prorab.bonus.${o.status}`)}</div></td></tr>))}</tbody></table>)}
      </div>
    </>
  );
}
