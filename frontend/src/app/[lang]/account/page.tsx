'use client';
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { ErrorText, RequireAuth } from '@/components/Bits';
import ReviewForm from '@/components/ReviewForm';
import SavedCards from '@/components/SavedCards';
import PushToggle from '@/components/PushToggle';
import { useLang, useT } from '@/components/Providers';
import { api, money } from '@/lib/api';
import { useFeatures } from '@/lib/features';

export default function AccountPage() {
  return <RequireAuth role="client"><Account /></RequireAuth>;
}

function Account() {
  const t = useT();
  const lang = useLang();
  const [tab, setTab] = useState('wallet');
  const [wallet, setWallet] = useState<any>(null);
  const [orders, setOrders] = useState<any[]>([]);
  const [amount, setAmount] = useState('100000');
  const [text, setText] = useState('');
  const [orderId, setOrderId] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const load = useCallback(async () => {
    setWallet(await api('/api/v1/wallet')); setOrders(await api('/api/v1/orders'));
  }, []);
  useEffect(() => { load().catch(() => {}); }, [load]);

  async function topup() {
    setErr(null);
    try { const r = await api('/api/v1/wallet/topup', { body: { amount } }); window.location.href = r.pay_url; }
    catch (e: any) { setErr(e.error); }
  }
  async function complain() {
    setErr(null); setSent(false);
    try { await api('/api/v1/complaints', { body: { text, ...(orderId ? { order_id: orderId } : {}) } }); setSent(true); setText(''); }
    catch (e: any) { setErr(e.error); }
  }
  const features = useFeatures();
  const [months, setMonths] = useState('6');
  async function installment(id: number) {
    setErr(null);
    try { const r = await api(`/api/v1/orders/${id}/installment`, { body: { months: Number(months), lang } }); window.location.href = r.redirect_url; }
    catch (e: any) { setErr(e.error); }
  }
  async function act(id: number, action: 'pay' | 'cancel' | 'confirm-receipt') {
    setErr(null);
    try { await api(`/api/v1/orders/${id}/${action}`, { method: 'POST', body: {} }); await load(); } catch (e: any) { setErr(e.error); }
  }
  // online orders: the seller is paid only after the client confirms the delivered goods arrived
  const awaitingReceipt = (o: any) => o.payment_mode === 'full' && o.items.some((i: any) => i.fulfilled && !i.received);
  return (
    <>
      <h1>{t('nav.account')}</h1>
      <div className="tabs">{['wallet', 'orders', 'reviews', 'complaint'].map((x) =>
        <button key={x} className={`btn ${tab === x ? 'on' : ''}`} onClick={() => setTab(x)}>{t(`account.${x}`)}</button>)}
        {features.prorab && <Link className="btn ghost" href={`/${lang}/prorab`}>🧱 {t('nav.prorab')}</Link>}</div>
      {tab === 'wallet' && wallet && (
        <div className="card">
          <p>{t('wallet.balance')}: <span className="price">{money(wallet.balance, lang)}</span></p>
          <p className="muted small">{t('wallet.note')}</p>
          <div className="row"><div><label htmlFor="am">{t('wallet.amount')}</label>
            <input id="am" type="number" min="1000" step="1000" value={amount} onChange={(e) => setAmount(e.target.value)} /></div>
            <div style={{ flex: '0 0 auto' }}><button className="btn" onClick={topup}>{t('wallet.topup_click')}</button></div></div>
          <ErrorText code={err} />
          <div className="table-wrap"><table><tbody>{wallet.entries.map((e: any, i: number) =>
            <tr key={i}><td>{new Date(e.at).toLocaleString(lang)}</td><td>{t(`ledger.${e.kind}`)}</td><td>{money(e.amount, lang)}</td></tr>)}</tbody></table></div>
        </div>
      )}
      {tab === 'wallet' && wallet && <SavedCards amount={amount} orders={orders} onChange={() => load().catch(() => {})} />}
      {tab === 'orders' && <PushToggle />}
      {tab === 'orders' && (
        <div className="grid">{orders.length === 0 && <p className="muted">{t('orders.empty')}</p>}
          {orders.map((o) => (
            <div className="card" key={o.id}>
              <h3>#{o.id} <span className="tag">{t(`stage.${o.stage}`)}</span></h3>
              {o.delivery?.address && <p className="muted small">📍 {o.city}, {o.delivery.address}{o.delivery.delivery_date ? ` · 🗓 ${o.delivery.delivery_date}` : ''}</p>}
              {o.parts.map((p: any) => (
                <div key={p.seller_id} className="small" style={{ marginTop: 6 }}>
                  <strong>{p.seller}</strong> <span className="tag">{t(`stage.${p.stage}`)}</span>
                  {p.delivery_by === 'bmg' && <span className="muted"> · 🛵 {t('order.bmg_courier')}</span>}
                  {p.stage === 'new' && p.accept_by && <span className="muted"> · {t('stage.accept_by')} {new Date(p.accept_by).toLocaleTimeString(lang, { hour: '2-digit', minute: '2-digit' })}</span>}
                  {p.reject_reason && <span className="muted"> · {t(`reject.${p.reject_reason}`)}</span>}
                  <ul>{o.items.filter((i: any) => i.seller_id === p.seller_id).map((i: any) => <li key={i.id}>{i.name} × {Number(i.qty)}</li>)}</ul>
                </div>))}
              <div className="price">{money(o.total, lang)}</div>
              {Number(o.refunded) > 0 && <p className="ok small">↩ {t('order.refunded')}: {money(o.refunded, lang)}</p>}
              {o.status === 'pending_payment' && <div className="actions">
                <button className="btn small" onClick={() => act(o.id, 'pay')}>{t('order.pay')} ({money(o.amount_due_online, lang)})</button>
                {features.installments && o.payment_mode === 'full' && <>
                  <select aria-label={t('inst.months')} value={months} onChange={(e) => setMonths(e.target.value)}>
                    {['3', '6', '9', '12'].map((m) => <option key={m} value={m}>{t('inst.n_months', { n: m })}</option>)}</select>
                  <button className="btn small ghost" onClick={() => installment(o.id)}>{t('inst.pay')}</button></>}
                <button className="btn small ghost" onClick={() => act(o.id, 'cancel')}>{t('order.cancel')}</button></div>}
              {o.status !== 'cancelled' && awaitingReceipt(o) && <>
                <p className="muted small">{t('order.receipt_hint')}</p>
                <button className="btn small" onClick={() => act(o.id, 'confirm-receipt')}>{t('order.confirm_receipt')}</button></>}
            </div>))}
          <ErrorText code={err} />
        </div>
      )}
      {tab === 'reviews' && <ReviewForm />}
      {tab === 'complaint' && (
        <div className="card">
          <div className="field"><label htmlFor="ct">{t('complaint.text')}</label><textarea id="ct" maxLength={3000} value={text} onChange={(e) => setText(e.target.value)} /></div>
          <div className="field"><label htmlFor="oi">{t('complaint.order')}</label><input id="oi" inputMode="numeric" value={orderId} onChange={(e) => setOrderId(e.target.value)} /></div>
          <button className="btn" disabled={!text.trim()} onClick={complain}>{t('complaint.send')}</button>
          {sent && <p className="ok">{t('complaint.sent')}</p>}<ErrorText code={err} />
        </div>
      )}
    </>
  );
}
