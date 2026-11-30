'use client';
import type { RenderJob } from './job';

const memo = new Map<string, Promise<string>>();

/** Asks the server for a render of the job; resolves to the image URL (cached server-side and here per page). */
export function serverRender(job: RenderJob): Promise<string> {
  const body = JSON.stringify(job), hit = memo.get(body);
  if (hit) return hit;
  const p = fetch('/render/shot', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, credentials: 'same-origin' })
    .then(async (r) => { const j = await r.json().catch(() => ({})); if (!r.ok || typeof j.url !== 'string') throw new Error(j.error || `render ${r.status}`); return j.url as string; });
  memo.set(body, p); p.catch(() => memo.delete(body));
  if (memo.size > 60) memo.delete(memo.keys().next().value!);
  return p;
}

/** Render size for a box: the next width step up (so devices share cached images), the box's aspect. */
export function sizeFor(w: number, h: number) {
  const need = w * Math.min(2, typeof devicePixelRatio === 'number' ? devicePixelRatio : 1);
  const W = [640, 960, 1280, 1600, 1920].find((s) => s >= need) ?? 1920;
  const H = Math.max(240, Math.min(1600, Math.round(((W * h) / Math.max(1, w)) / 40) * 40));
  return { w: W, h: H };
}
