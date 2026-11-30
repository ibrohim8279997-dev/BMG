'use client';
import { useParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Disclaimer } from '@/components/Bits';
import { useLang, useT } from '@/components/Providers';
import { api, money } from '@/lib/api';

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
    </>
  );
}
