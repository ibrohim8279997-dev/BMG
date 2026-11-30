'use client';
import { useEffect, useState } from 'react';
import { ErrorText } from '@/components/Bits';
import { useAuth, useLang, useT } from '@/components/Providers';
import { api, money } from '@/lib/api';
import { useFeatures } from '@/lib/features';

const WORKS = ['masonry', 'plaster', 'screed', 'tile', 'paint', 'drywall', 'roofing', 'concrete', 'windows', 'doors'];

/** Masters (ustalar) with their own prices. Phones are hidden; a signed-in client can reveal one (audited). */
export default function MastersPage() {
  const t = useT();
  const lang = useLang();
  const { me } = useAuth();
  const features = useFeatures();
  const [city, setCity] = useState('Tashkent');
  const [work, setWork] = useState('');
  const [rows, setRows] = useState<any[] | null>(null);
  const [phones, setPhones] = useState<Record<number, string>>({});
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!features.masters) return;
    const q = new URLSearchParams({ city, ...(work ? { work } : {}) });
    api(`/api/v1/masters?${q}`).then(setRows).catch((e) => setErr(e.error));
  }, [features.masters, city, work]);
  async function reveal(id: number) {
    setErr(null);
    try { const r = await api(`/api/v1/masters/${id}/phone`, { body: {} }); setPhones({ ...phones, [id]: r.phone }); }
    catch (e: any) { setErr(e.error); }
  }
  if (!features.masters) return <><h1>{t('masters.title')}</h1><p className="muted">{t('masters.soon')}</p></>;
  return (
    <>
      <h1>{t('masters.title')}</h1>
      <p className="muted">{t('masters.hint')}</p>
      <div className="row">
        <div><label htmlFor="mc">{t('calc.city')}</label><input id="mc" value={city} onChange={(e) => setCity(e.target.value)} /></div>
        <div><label htmlFor="mw">{t('masters.work')}</label>
          <select id="mw" value={work} onChange={(e) => setWork(e.target.value)}>
            <option value="">{t('masters.all')}</option>
            {WORKS.map((w) => <option key={w} value={w}>{t(`work.${w}`)}</option>)}</select></div>
      </div>
      <ErrorText code={err} />
      <div className="grid" style={{ marginTop: 16 }}>
        {rows?.length === 0 && <p className="muted">{t('masters.none')}</p>}
        {rows?.map((m) => (
          <div className="card" key={m.id}>
            <h3>{m.name} {m.verified && <span className="tag ok">{t('masters.verified')}</span>}</h3>
            <p className="muted small">{m.city}</p>
            {m.about && <p className="small">{m.about}</p>}
            <ul className="small">{m.prices.map((p: any) => <li key={p.work}>{t(`work.${p.work}`)}: <b>{money(p.price, lang)}</b> / {p.unit === 'pcs' ? t('calc.pcs') : p.unit === 'm3' ? 'm³' : 'm²'}</li>)}</ul>
            {phones[m.id] ? <a className="btn small" href={`tel:${phones[m.id]}`}>📞 {phones[m.id]}</a>
              : me ? <button className="btn small ghost" onClick={() => reveal(m.id)}>{t('masters.show_phone')}</button>
                : <p className="muted small">{t('masters.login_for_phone')}</p>}
          </div>))}
      </div>
    </>
  );
}
