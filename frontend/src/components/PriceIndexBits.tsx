import { fmt } from '@/lib/server';

/** Small server-rendered pieces of the price index pages (no client JS). */
export function Change({ v }: { v: string | null }) {
  if (v === null || v === undefined) return <span className="muted">—</span>;
  const n = Number(v);
  const cls = n > 0 ? 'bad' : n < 0 ? 'ok' : '';
  return <span className={`tag ${cls}`}>{n > 0 ? '▲' : n < 0 ? '▼' : '•'} {n > 0 ? '+' : ''}{v}%</span>;
}

/** 12-week median line with the 25–75% band; plain SVG so it works without scripts and in both themes. */
export function Trend({ series, lang, label }: { series: any[]; lang: string; label: string }) {
  if (series.length < 2) return null;
  const W = 640, H = 220, P = 36;
  const vals = series.flatMap((s) => [Number(s.p25), Number(s.p75), Number(s.median)]);
  const lo = Math.min(...vals), hi = Math.max(...vals);
  const span = hi - lo || hi || 1;
  const x = (i: number) => P + (i * (W - 2 * P)) / (series.length - 1);
  const y = (v: number) => H - P - ((v - lo) / span) * (H - 2 * P);
  const line = series.map((s, i) => `${x(i)},${y(Number(s.median))}`).join(' ');
  const band = [...series.map((s, i) => `${x(i)},${y(Number(s.p75))}`),
    ...series.map((s, i) => `${x(i)},${y(Number(s.p25))}`).reverse()].join(' ');
  const last = series[series.length - 1];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} style={{ width: '100%', height: 'auto' }}>
      <polygon points={band} fill="currentColor" opacity="0.08" />
      <polyline points={line} fill="none" stroke="var(--accent, #2563eb)" strokeWidth="3" strokeLinejoin="round" />
      {series.map((s, i) => <circle key={s.date} cx={x(i)} cy={y(Number(s.median))} r="3.5" fill="var(--accent, #2563eb)">
        <title>{`${s.date}: ${fmt(s.median, lang)}`}</title></circle>)}
      <text x={P} y={H - 8} fontSize="12" fill="currentColor" opacity="0.6">{series[0].date}</text>
      <text x={W - P} y={H - 8} fontSize="12" fill="currentColor" opacity="0.6" textAnchor="end">{last.date}</text>
      <text x={W - P} y={y(Number(last.median)) - 10} fontSize="13" fill="currentColor" textAnchor="end">{fmt(last.median, lang)}</text>
    </svg>
  );
}

export function Method({ t, n }: { t: (k: string, v?: any) => string; n: number }) {
  return (
    <div className="card small" style={{ marginTop: 32 }}>
      <h2>{t('index.method_title')}</h2>
      <ul><li>{t('index.method1')}</li><li>{t('index.method2')}</li><li>{t('index.method3')}</li><li>{t('index.method4', { n })}</li></ul>
      <p className="muted">{t('disclaimer')}</p>
    </div>
  );
}
