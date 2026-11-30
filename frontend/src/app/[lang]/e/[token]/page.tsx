'use client';
import { useParams, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Disclaimer, ErrorText } from '@/components/Bits';
import { useAuth, useLang, useT } from '@/components/Providers';
import { api, money } from '@/lib/api';
import { useFeatures } from '@/lib/features';
import { loginUrl } from '@/lib/pending';

/** A builder's estimate opened by the client: final prices only (markup inside), no sellers, read-only. */
export default function SharedEstimate() {
  const t = useT();
  const lang = useLang();
  const { token } = useParams<{ token: string }>();
  const [res, setRes] = useState<any>(null);
  const [missing, setMissing] = useState(false);
  useEffect(() => {
    api(`/api/v1/estimates/${encodeURIComponent(token)}`).then(setRes).catch(() => setMissing(true));
  }, [token]);
  if (missing) return <><h1>{t('share.view_title')}</h1><p className="muted">{t('share.not_found')}</p></>;
  if (!res) return <p className="muted">…</p>;
  const name = (ln: any) => ln.category_names?.[lang] || ln.category_names?.ru;
  return (
    <>
      <h1>{res.title || t('share.view_title')}</h1>
      <p className="muted">{t(`type.${res.object.type}`)} · {res.object.area} m² · {res.object.city}</p>
      <Disclaimer />
      <div className="card table-wrap" style={{ marginTop: 16 }}>
        <table>
          <thead><tr><th>{t('calc.material')}</th><th>{t('calc.qty')}</th><th>{t('product.price')}</th><th>{t('calc.total')}</th></tr></thead>
          <tbody>{res.lines.filter((ln: any) => ln.best).map((ln: any, i: number) => (
            <tr key={i}><td>{name(ln)}<div className="muted small">{ln.best.product}</div></td>
              <td>{ln.best.qty} {ln.best.unit}</td><td>{money(ln.best.unit_price, lang)}</td><td>{money(ln.best.line_total, lang)}</td></tr>))}</tbody>
        </table>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <p>{t('calc.goods')}: <strong>{money(res.goods_total, lang)}</strong> · {t('calc.delivery')}: {money(res.delivery_total, lang)}</p>
        <p className="price">{t('calc.total')}: {money(res.total, lang)}</p>
        <a className="btn" href={`/api/v1/estimates/${encodeURIComponent(token)}?file=pdf&lang=${lang}`}>{t('calc.export_pdf')}</a>
        <p className="muted small" style={{ marginTop: 8 }}>{t('share.live_note')}</p>
      </div>
      <OrderBox token={token} />
    </>
  );
}

/** Decision 2A: the client orders the estimate at the sellers' real prices; the builder earns a BMG bonus instead. */
function OrderBox({ token }: { token: string }) {
  const t = useT();
  const lang = useLang();
  const { me } = useAuth();
  const features = useFeatures();
  const router = useRouter();
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (!features.prorab || (me && me.role !== 'client')) return null;
  async function order() {
    setErr(null); setBusy(true);
    try {
      await api(`/api/v1/estimates/${encodeURIComponent(token)}/order`, { body: {} });
      router.push(`/${lang}/cart`);
    } catch (e: any) { setErr(e.error); setBusy(false); }
  }
  return (
    <div className="card" style={{ marginTop: 16 }}>
      <p className="muted small">{t('share.order_note')}</p>
      {me ? <button className="btn" disabled={busy} onClick={order}>{t('share.order_btn')}</button>
        : <a className="btn" href={loginUrl(lang, `/${lang}/e/${encodeURIComponent(token)}`)}>{t('share.order_login')}</a>}
      <ErrorText code={err} />
    </div>
  );
}
