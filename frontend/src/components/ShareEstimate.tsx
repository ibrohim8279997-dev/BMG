'use client';
import { useState } from 'react';
import { ErrorText } from './Bits';
import { useAuth, useLang, useT } from './Providers';
import { api } from '@/lib/api';

/** Builder mode: a link for the client with the builder's markup built into every price; sellers stay hidden. */
export default function ShareEstimate({ payload, zones }: { payload: any; zones: string[] }) {
  const t = useT();
  const lang = useLang();
  const { me } = useAuth();
  const [open, setOpen] = useState(false);
  const [markup, setMarkup] = useState('10');
  const [title, setTitle] = useState('');
  const [link, setLink] = useState('');
  const [copied, setCopied] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  if (!me || me.role !== 'client') return null;
  async function create() {
    setErr(null); setCopied(false);
    try {
      const r = await api('/api/v1/estimates/share', { body: { ...payload, zones, markup_percent: Number(markup) || 0, title } });
      setLink(`${window.location.origin}/${lang}/e/${r.token}`);
    } catch (e: any) { setErr(e.error); }
  }
  async function copy() {
    try { await navigator.clipboard.writeText(link); setCopied(true); } catch { setCopied(false); }
  }
  if (!open) return <button type="button" className="btn ghost" onClick={() => setOpen(true)}>🔗 {t('share.open')}</button>;
  return (
    <div className="card" style={{ marginTop: 12 }}>
      <h3>🔗 {t('share.title')}</h3>
      <p className="muted small">{t('share.hint')}</p>
      <div className="row">
        <div><label htmlFor="sh-t">{t('share.name')}</label><input id="sh-t" maxLength={120} value={title} placeholder={t('share.name_ph')} onChange={(e) => setTitle(e.target.value)} /></div>
        <div style={{ maxWidth: 160 }}><label htmlFor="sh-m">{t('share.markup')}</label><input id="sh-m" type="number" min={0} max={100} step={1} value={markup} onChange={(e) => setMarkup(e.target.value)} /></div>
      </div>
      <button type="button" className="btn" onClick={create}>{t('share.create')}</button>
      {link && <div className="field" style={{ marginTop: 12 }}>
        <input readOnly value={link} onFocus={(e) => e.target.select()} aria-label={t('share.title')} />
        <div className="actions">
          <button type="button" className="btn small" onClick={copy}>{copied ? '✓' : t('share.copy')}</button>
          <a className="btn small ghost" href={`https://t.me/share/url?url=${encodeURIComponent(link)}`} target="_blank" rel="noopener noreferrer">Telegram</a>
        </div></div>}
      <ErrorText code={err} />
    </div>
  );
}
