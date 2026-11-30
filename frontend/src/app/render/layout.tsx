import type { ReactNode } from 'react';

// The headless renderer's own root layout: no header, fonts, intro or providers, just a full-viewport stage.
export const dynamic = 'force-dynamic';
export const metadata = { robots: { index: false, follow: false } };

export default function RenderLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body style={{ margin: 0, overflow: 'hidden', background: '#cfd9e0' }}>{children}</body>
    </html>
  );
}
