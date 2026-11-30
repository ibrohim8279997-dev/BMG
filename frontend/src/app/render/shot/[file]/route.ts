import { NextResponse } from 'next/server';
import { promises as fs } from 'node:fs';
import { fileOf } from '@/lib/render/server';

export const runtime = 'nodejs';

/** A cached render. Names are content hashes, so the image never changes: cached for a year. */
export async function GET(_req: Request, { params }: { params: Promise<{ file: string }> }) {
  const { file } = await params;
  const m = /^([0-9a-f]{40})\.png$/.exec(file); if (!m) return new NextResponse(null, { status: 404 });
  const buf = await fs.readFile(fileOf(m[1])).catch(() => null);
  if (!buf) return new NextResponse(null, { status: 404 });
  return new NextResponse(new Uint8Array(buf), { headers: { 'Content-Type': 'image/png', 'Cache-Control': 'public, max-age=31536000, immutable' } });
}
