import type { Metadata } from 'next';
import { ReactNode } from 'react';

// a private link: never indexed, never sent as a referrer
export const metadata: Metadata = { robots: { index: false, follow: false }, referrer: 'no-referrer' };

export default function SharedLayout({ children }: { children: ReactNode }) {
  return <>{children}</>;
}
