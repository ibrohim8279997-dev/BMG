'use client';
import { useEffect, useRef, useState } from 'react';
import BlueprintMark from '../BlueprintMark';
import HouseZones from '../HouseZones';
import { useT } from '../Providers';
import { serverRender, sizeFor } from '@/lib/render/client';
import type { RenderJob, RenderView } from '@/lib/render/job';

type Props = {
  /** Builds the job for a view and size (the caller knows the design, looks and rooms); `sig` changes with any of them. */
  make: (v: RenderView, w: number, h: number) => RenderJob; sig: string;
  mode: RenderView['mode']; level: string; showZones: boolean; zones: string[]; onZone: (z: string) => void; onUrl: (u: string | null) => void;
};

/** The configurator on devices without 3D (lite mode, no WebGL): the same house drawn on the server, exterior or a cut
 *  through any level, refreshed after each change. If the server can't draw it, the estimate zones scheme stays. */
export default function ServerView({ make, sig, mode, level, showZones, zones, onZone, onUrl }: Props) {
  const t = useT();
  const box = useRef<HTMLDivElement>(null), req = useRef(0);
  const [url, setUrl] = useState<string | null>(null), [busy, setBusy] = useState(true), [err, setErr] = useState(false);
  useEffect(() => {
    const id = setTimeout(() => {
      const el = box.current; if (!el) return;
      const { w, h } = sizeFor(el.clientWidth, el.clientHeight), n = ++req.current;
      setBusy(true); setErr(false);
      serverRender(make({ mode, level: mode === 'cutaway' ? level : '', az: 0.7, pol: 1.15, zoom: 1 }, w, h))
        .then((u) => { if (n === req.current) { setUrl(u); onUrl(u); } })
        .catch(() => { if (n === req.current) setErr(true); })
        .finally(() => { if (n === req.current) setBusy(false); });
    }, 600);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig, mode, level]);
  const flat = showZones || (err && !url);
  return (
    <div className="cfg-sv" ref={box}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {url && <img src={url} alt={t('studio.title')} className={busy || flat ? 'dim' : ''} />}
      {flat && <div className="cfg-flat"><HouseZones active={zones} onToggle={onZone} />{err && !url && <p className="muted small">{t('studio.fallback')}</p>}</div>}
      {busy && !flat && <div className="cfg-boot"><BlueprintMark size={80} loop /><span>{t('studio.loading')}</span></div>}
    </div>
  );
}
