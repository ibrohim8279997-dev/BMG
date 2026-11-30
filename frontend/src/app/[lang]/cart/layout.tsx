import { ReactNode } from 'react';

/** Passes the (public, referrer-restricted) Yandex Maps key to the checkout address picker; empty = no map. */
export default function CartLayout({ children }: { children: ReactNode }) {
  return <>
    <meta name="bmg-ymaps-key" content={process.env.YANDEX_MAPS_API_KEY || ''} />
    {children}
  </>;
}
