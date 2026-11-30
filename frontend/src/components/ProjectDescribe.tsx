'use client';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { ErrorText } from './Bits';
import { useLang, useT } from './Providers';
import { api, money } from '@/lib/api';

export type Fields = { type: string | null; area: number | null; floors: number | null; rooms: number | null; city: string | null;
  length?: number | null; width?: number | null; floor_height?: number | null; roof_type?: string | null; roof_pitch?: number | null };
type Result = { fields: Fields; zones: string[]; program?: any; materials: { category: string; name: string; offer: null | { product_id: number; product: string; unit: string; seller: string; price: string } }[] };

const SR_LANG: Record<string, string> = { uz: 'uz-UZ', ru: 'ru-RU', en: 'en-US' };

/** "Describe the job in words": type it or dictate it (the browser's own speech recognition). AI reads the object, then the
 *  page applies it in one go, the same on every device: the 3D house is rebuilt from it, materials are found and the estimate
 *  is calculated. Prices shown are the sellers' offers, never the AI's. Open to guests and clients alike. */
export default function ProjectDescribe({ onApply }: { onApply: (fields: Fields, zones: string[], program?: any) => Promise<boolean> }) {
  const t = useT();
  const lang = useLang();
  const [text, setText] = useState('');
  const [res, setRes] = useState<Result | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [rec, setRec] = useState(false);
  const [canVoice, setCanVoice] = useState(false);
  const [step, setStep] = useState<'' | 'ai' | 'calc' | 'done'>('');
  const recRef = useRef<any>(null);
  const base = useRef('');

  useEffect(() => {
    const w = window as any;
    setCanVoice(!!(w.SpeechRecognition || w.webkitSpeechRecognition));
    return () => recRef.current?.stop?.();
  }, []);

  function toggleVoice() {
    if (rec) { recRef.current?.stop(); return; }
    const w = window as any;
    const SR = w.SpeechRecognition || w.webkitSpeechRecognition;
    const r = new SR();
    r.lang = SR_LANG[lang] || 'ru-RU';
    r.interimResults = true;
    r.continuous = true;
    base.current = text ? `${text.trim()} ` : '';
    r.onresult = (e: any) => {
      let s = '';
      for (let i = 0; i < e.results.length; i++) s += e.results[i][0].transcript;
      setText((base.current + s).slice(0, 2000));
    };
    r.onerror = (e: any) => { setRec(false); setErr(e.error === 'not-allowed' ? 'forbidden' : 'server_error'); };
    r.onend = () => setRec(false);
    recRef.current = r;
    setErr(null); setRec(true);
    r.start();
  }

  async function go() {
    recRef.current?.stop?.();
    setBusy(true); setErr(null); setRes(null); setStep('ai');
    try {
      const r = await api<Result>('/api/v1/ai/describe-project', { body: { text, lang } });
      setRes(r);
      const f = r.fields;
      if (Object.values(f).some((v) => v !== null && v !== undefined)) {
        setStep('calc');
        setStep((await onApply(f, r.zones, r.program)) ? 'done' : '');
      } else setStep('');
    } catch (e: any) { setErr(e.error); setStep(''); }
    setBusy(false);
  }

  const f = res?.fields;
  const known = f ? Object.values(f).some((v) => v !== null && v !== undefined) : false;
  const dims = f && f.length && f.width ? `${f.width} × ${f.length} m` : null;
  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <h3>{t('voice.title')}</h3>
      <p className="muted small" style={{ marginTop: 0 }}>{t('voice.hint')}</p>
      <div className="field"><label htmlFor="pd">{t('voice.label')}</label>
        <textarea id="pd" maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} placeholder={t('voice.placeholder')} /></div>
      <div className="actions" style={{ marginTop: 0 }}>
        {canVoice && <button type="button" className={`btn ghost mic ${rec ? 'rec' : ''}`} onClick={toggleVoice} aria-pressed={rec}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
          {rec ? t('voice.stop') : t('voice.speak')}</button>}
        <button className="btn" disabled={busy || !text.trim()} onClick={go}>{busy ? t('calc.working') : t('voice.go')}</button>
      </div>
      {canVoice && <p className="muted small">{t('voice.privacy')}</p>}
      {step === 'ai' && <p className="muted small" role="status">{t('voice.step_ai')}</p>}
      {step === 'calc' && <p className="muted small" role="status">{t('voice.step_calc')}</p>}
      {step === 'done' && <p className="ok small" role="status">✓ {t('voice.done')} <a href="#estimate">{t('voice.see')} ↓</a></p>}
      <ErrorText code={err} />
      {res && (
        <div style={{ marginTop: 12 }}>
          {!known && res.materials.length === 0 && <p className="muted">{t('voice.nothing')}</p>}
          {known && f && (
            <p>{[f.type && t(`type.${f.type}`), dims, f.area !== null && `${f.area} ${t('voice.m2')}`, f.floors !== null && `${f.floors} ${t('voice.floors')}`,
              f.rooms !== null && `${f.rooms} ${t('voice.rooms')}`, f.city].filter(Boolean).join(' · ')}
              {res.zones.length > 0 && <> · {res.zones.map((z) => t(`zone.${z}`)).join(', ')}</>}</p>)}
          {res.materials.length > 0 && (
            <div className="mats">
              <strong>{t('voice.materials')}</strong>
              {res.materials.map((m) => (
                <div className="mat" key={m.category}>
                  <span>{m.name}</span>
                  {m.offer ? <Link href={`/${lang}/product/${m.offer.product_id}`}>{m.offer.product} · {money(m.offer.price, lang)}{m.offer.unit && ` / ${m.offer.unit}`} · {m.offer.seller}</Link>
                           : <span className="muted">{t('calc.no_offer')}</span>}
                </div>))}
              <p className="muted small" style={{ margin: 0 }}>{t('voice.prices_note')}</p>
            </div>)}
        </div>)}
    </div>
  );
}
