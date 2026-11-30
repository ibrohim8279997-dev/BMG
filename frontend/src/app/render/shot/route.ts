import { NextRequest, NextResponse } from 'next/server';
import { parseJob } from '@/lib/render/job';
import { allow, Busy, fileOf, keyOf, render } from '@/lib/render/server';
import { promises as fs } from 'node:fs';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

const no = (status: number, error: string, headers?: Record<string, string>) => NextResponse.json({ error }, { status, headers });

/** POST a render job (src/lib/render/job.ts) → { url } of the PNG, drawn on the server or taken from the cache. */
export async function POST(req: NextRequest) {
  // same-origin only: a render costs CPU, so other sites must not spend it
  const origin = req.headers.get('origin');
  if (origin && new URL(origin).host !== req.headers.get('host')) return no(403, 'origin');
  if (Number(req.headers.get('content-length') || 0) > 64_000) return no(413, 'too_large');
  const raw = await req.text(); if (raw.length > 64_000) return no(413, 'too_large');
  let body: unknown; try { body = JSON.parse(raw); } catch { return no(400, 'json'); }
  const job = parseJob(body); if (!job) return no(400, 'invalid');
  const key = await keyOf(job), url = `/render/shot/${key}.png`;
  if (await fs.stat(fileOf(key)).then(() => true, () => false)) return NextResponse.json({ url, cached: true });
  const client = (req.headers.get('x-forwarded-for') || '').split(',')[0].trim() || req.headers.get('x-real-ip') || 'local';
  if (!allow(client)) return no(429, 'rate', { 'Retry-After': '60' });
  try { await render(job); return NextResponse.json({ url }); }
  catch (e) {
    if (e instanceof Busy) return no(503, 'busy', { 'Retry-After': '10' });
    console.error('render failed:', e instanceof Error ? e.message : e);
    return no(502, 'render');
  }
}
