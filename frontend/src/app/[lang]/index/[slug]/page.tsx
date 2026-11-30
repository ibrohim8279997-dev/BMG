import Link from 'next/link';
import { notFound } from 'next/navigation';
import { Change, Method, Trend } from '@/components/PriceIndexBits';
import { Lang } from '@/i18n';
import { seg, serverApi } from '@/lib/api';
import { pageMeta } from '@/lib/seo';
import { fmt, serverT } from '@/lib/server';

export const dynamic = 'force-dynamic';

type P = { params: Promise<{ lang: Lang; slug: string }>; searchParams: Promise<{ city?: string }> };

const load = (lang: string, slug: string, city?: string) =>
  serverApi<any>(`/api/v1/price-index/${seg(slug)}?lang=${lang}${city ? `&city=${encodeURIComponent(city.slice(0, 80))}` : ''}`);

export async function generateMetadata({ params, searchParams }: P) {
  const { lang, slug } = await params;
  const { city } = await searchParams;
  const d = await load(lang, slug, city);
  if (!d) return {};
  const t = serverT(lang);
  return pageMeta(lang, `/index/${slug}`, `${d.name} — ${t('index.title')}`, t('index.lead'), !d.now);
}

/** One basket item: 12-week trend in the chosen city and the latest median in every published city. */
export default async function IndexItemPage({ params, searchParams }: P) {
  const { lang, slug } = await params;
  const { city } = await searchParams;
  const t = serverT(lang);
  const d = await load(lang, slug, city);
  if (!d) notFound();
  return (
    <>
      <p className="crumb"><Link href={`/${lang}/index?city=${encodeURIComponent(d.city)}`}>{t('index.title')}</Link><span>/</span>{d.name}</p>
      <h1>{d.name} · {d.city}</h1>
      {!d.now ? <p className="muted">{t('index.none')}</p> : (
        <>
          <p className="price">{fmt(d.now.median, lang)} <Change v={d.change_7d} /> <span className="muted small">{t('index.change30')}: </span><Change v={d.change_30d} /></p>
          <p className="muted small">{t('index.range')}: {fmt(d.now.p25, lang)} – {fmt(d.now.p75, lang)} · {t('index.sellers')}: {d.now.sellers} · {t('index.updated', { date: d.now.date })}</p>
          <div className="card" style={{ marginTop: 16 }}><h2>{t('index.series')}</h2>
            <Trend series={d.series} lang={lang} label={`${d.name}: ${t('index.series')}`} /></div>
        </>)}
      {d.cities.length > 0 && (
        <div className="card table-wrap" style={{ marginTop: 16 }}><h2>{t('index.cities')}</h2><table>
          <thead><tr><th>{t('index.city')}</th><th>{t('index.median')}</th><th>{t('index.change7')}</th><th>{t('index.sellers')}</th></tr></thead>
          <tbody>{d.cities.map((c: any) => (
            <tr key={c.city}><td><Link href={`/${lang}/index/${seg(slug)}?city=${encodeURIComponent(c.city)}`}>{c.city}</Link></td>
              <td>{fmt(c.now.median, lang)}</td><td><Change v={c.change_7d} /></td><td>{c.now.sellers}</td></tr>))}</tbody></table></div>)}
      <p style={{ marginTop: 16 }}><Link className="btn ghost" href={`/${lang}/prices/${d.category}/${encodeURIComponent(d.city)}`}>{t('nav.catalog')} →</Link></p>
      <Method t={t} n={d.min_sellers} />
    </>
  );
}
