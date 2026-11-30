'use client';
import { useEffect, useState } from 'react';

/** Superadmin switches for frozen features (backend Setting feature_*). Off until /api/v1/config says otherwise. */
export type Features = { finance_model: boolean; crm: boolean; '3d_interior': boolean; complex_object: boolean;
  installments: boolean; masters: boolean; web_push: boolean; price_index: boolean; prorab: boolean };
const OFF: Features = { finance_model: false, crm: false, '3d_interior': false, complex_object: false,
  installments: false, masters: false, web_push: false, price_index: false, prorab: false };
let cached: Promise<Features> | null = null;

export function loadFeatures(): Promise<Features> {
  cached = cached ?? fetch('/api/v1/config', { credentials: 'same-origin' })
    .then((r) => (r.ok ? r.json() : {})).then((c: any) => ({ ...OFF, ...(c.features || {}) }))
    .catch(() => { cached = null; return OFF; });
  return cached;
}

export function useFeatures(): Features {
  const [f, setF] = useState<Features>(OFF);
  useEffect(() => { let on = true; loadFeatures().then((x) => on && setF(x)); return () => { on = false; }; }, []);
  return f;
}

/** Object types the calculator offers right now. */
export const objectTypes = (f: Features) => (f.complex_object ? ['apartment', 'house', 'complex'] : ['apartment', 'house']);
