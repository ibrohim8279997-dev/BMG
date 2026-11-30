'use client';
import Link from 'next/link';
import { useLang, useT } from '@/components/Providers';
import { useFeatures } from '@/lib/features';

/** Footer links to the price index and the builder programme, shown only while their switches are on. */
export default function GrowthLinks() {
  const t = useT();
  const lang = useLang();
  const f = useFeatures();
  return (
    <>
      {f.price_index && <li><Link href={`/${lang}/index`}>{t('nav.index')}</Link></li>}
      {f.prorab && <li><Link href={`/${lang}/prorab`}>{t('nav.prorab')}</Link></li>}
    </>
  );
}
