import Link from 'next/link';
import { Change, Method } from '@/components/PriceIndexBits';
import { Lang } from '@/i18n';
import { serverApi } from '@/lib/api';
import { pageMeta } from '@/lib/seo';
import { fmt, serverT } from '@/lib/server';

export const dynamic = 'force-dynamic';

type P = { params: Promise<{ lang: Lang }>; searchParams: Promise<{ city?: string }> };

const load = (lang: string, city?: string) =>
  serverApi<any>(`/api/v1/price-index?lang=${lang}${city ? `&city=${encodeURIComponent(city.slice(0, 80))}` : ''}`);

export async function generateMetadata({ params, searchParams }: P) {
  const { lang } = await params;
  const { city } = await searchParams;
  const t = serverT(lang);
  const d = await load(lang, city);
  return pageMeta(lang, '/index', t('index.title'), t('index.lead'), !d);
}

/** BMG price index: every basket item for one city, with the weekly and monthly change. */
export default async function IndexPage({ params, searchParams }: P) {
  const { lang } = await params;
  const { city } = await searchParams;
  const t = serverT(lang);
  const d = await load(lang, city);
  if (!d) return <><h1>{t('index.title')}</h1><p className="muted">{t('index.soon')}</p></>;
  const updated = d.items.map((i: any) => i.now.date).sort().pop();
  const jsonLd = {
    '@context': 'https://schema.org', '@type': 'Dataset', name: t('index.title'), description: t('index.lead'),
    creator: { '@type': 'Organization', name: 'BMG — Build Market Group' }, spatialCoverage: d.city,
    variableMeasured: d.items.map((i: any) => i.name), dateModified: updated,
  };
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }} />
      <h1>{t('index.title')}</h1>
      <p className="lead">{t('index.lead')}</p>
      {d.cities.length > 1 && <div className="tabs" aria-label={t('index.city')}>{d.cities.map((c: string) => (
        <Link key={c} className={`btn small ${c === d.city ? '' : 'ghost'}`} href={`/${lang}/index?city=${encodeURIComponent(c)}`}>{c}</Link>))}</div>}
      <h2 style={{ marginTop: 24 }}>{d.city}{updated && <span className="muted small"> · {t('index.updated', { date: updated })}</span>}</h2>
      {d.items.length === 0 ? <p className="muted">{t('index.none')}</p> : (
        <div className="card table-wrap"><table>
          <thead><tr><th>{t('index.item')}</th><th>{t('index.median')}</th><th>{t('index.range')}</th><th>{t('index.change7')}</th><th>{t('index.change30')}</th><th>{t('index.sellers')}</th></tr></thead>
          <tbody>{d.items.map((i: any) => (
            <tr key={i.slug}><td><Link href={`/${lang}/index/${i.slug}?city=${encodeURIComponent(d.city)}`}>{i.name}</Link></td>
              <td><b>{fmt(i.now.median, lang)}</b></td><td className="small">{fmt(i.now.p25, lang)} – {fmt(i.now.p75, lang)}</td>
              <td><Change v={i.change_7d} /></td><td><Change v={i.change_30d} /></td><td>{i.now.sellers}</td></tr>))}</tbody>
        </table></div>)}
      <Method t={t} n={d.min_sellers} />
    </>
  );
}
