'use client';
import { useEffect, useRef, useState } from 'react';
import { useLang, useT } from './Providers';

export type Address = {
  address: string; landmark: string; floor: string; unloading: boolean; delivery_date: string;
  delivery_slot: string; contact_phone: string; comment: string; lat: string; lng: string;
};
export const emptyAddress: Address = { address: '', landmark: '', floor: '', unloading: false, delivery_date: '',
  delivery_slot: '', contact_phone: '', comment: '', lat: '', lng: '' };

const TASHKENT: [number, number] = [41.311, 69.279];
let ymapsLoading: Promise<any> | null = null;

function loadYmaps(key: string, lang: string): Promise<any> {
  const w = window as any;
  if (w.ymaps) return new Promise((ok) => w.ymaps.ready(() => ok(w.ymaps)));
  ymapsLoading = ymapsLoading ?? new Promise((ok, fail) => {
    const s = document.createElement('script');
    const l = lang === 'uz' || lang === 'oz' ? 'uz_UZ' : lang === 'en' ? 'en_US' : 'ru_RU';
    s.src = `https://api-maps.yandex.ru/2.1/?apikey=${encodeURIComponent(key)}&lang=${l}`;
    s.async = true;
    s.onload = () => w.ymaps.ready(() => ok(w.ymaps));
    s.onerror = () => { ymapsLoading = null; fail(new Error('ymaps')); };
    document.head.appendChild(s);
  });
  return ymapsLoading;
}

/** Delivery address: typed text, "my location" (browser GPS), and a Yandex map pin when a key is configured. */
export default function AddressForm({ value, onChange }: { value: Address; onChange: (a: Address) => void }) {
  const t = useT();
  const lang = useLang();
  const [geoErr, setGeoErr] = useState(false);
  const [mapOn, setMapOn] = useState(false);
  const [mapKey, setMapKey] = useState('');
  const box = useRef<HTMLDivElement>(null);
  const mark = useRef<any>(null);
  const val = useRef(value);
  val.current = value;
  const set = (patch: Partial<Address>) => onChange({ ...val.current, ...patch });

  useEffect(() => {
    setMapKey(document.querySelector('meta[name="bmg-ymaps-key"]')?.getAttribute('content') || '');
  }, []);

  function locate() {
    setGeoErr(false);
    if (!navigator.geolocation) { setGeoErr(true); return; }
    navigator.geolocation.getCurrentPosition(
      (p) => { set({ lat: p.coords.latitude.toFixed(6), lng: p.coords.longitude.toFixed(6) }); mark.current?.geometry.setCoordinates([p.coords.latitude, p.coords.longitude]); },
      () => setGeoErr(true), { enableHighAccuracy: true, timeout: 10000 });
  }

  useEffect(() => {
    if (!mapOn || !mapKey || !box.current) return;
    let map: any;
    loadYmaps(mapKey, lang).then((ymaps) => {
      if (!box.current) return;
      const v = val.current;
      const at: [number, number] = v.lat && v.lng ? [Number(v.lat), Number(v.lng)] : TASHKENT;
      map = new ymaps.Map(box.current, { center: at, zoom: v.lat ? 16 : 11, controls: ['zoomControl', 'geolocationControl', 'searchControl'] });
      mark.current = new ymaps.Placemark(at, {}, { draggable: true });
      map.geoObjects.add(mark.current);
      const pick = (c: number[]) => {
        mark.current.geometry.setCoordinates(c);
        const patch: Partial<Address> = { lat: c[0].toFixed(6), lng: c[1].toFixed(6) };
        ymaps.geocode(c).then((r: any) => {
          const name = r.geoObjects.get(0)?.getAddressLine?.();
          onChange({ ...val.current, ...patch, ...(name && !val.current.address ? { address: String(name).slice(0, 300) } : {}) });
        }).catch(() => onChange({ ...val.current, ...patch }));
      };
      map.events.add('click', (e: any) => pick(e.get('coords')));
      mark.current.events.add('dragend', () => pick(mark.current.geometry.getCoordinates()));
    }).catch(() => setMapOn(false));
    return () => { map?.destroy(); mark.current = null; };
  }, [mapOn, mapKey, lang]);   // eslint-disable-line react-hooks/exhaustive-deps

  const today = new Date().toISOString().slice(0, 10);
  return (
    <fieldset className="card" style={{ marginTop: 16 }}>
      <legend><strong>{t('addr.title')}</strong></legend>
      <div className="field"><label htmlFor="ad">{t('addr.address')} *</label>
        <input id="ad" maxLength={300} required placeholder={t('addr.address_ph')} value={value.address} onChange={(e) => set({ address: e.target.value })} /></div>
      <div className="row">
        <div><label htmlFor="lm">{t('addr.landmark')}</label><input id="lm" maxLength={200} value={value.landmark} onChange={(e) => set({ landmark: e.target.value })} /></div>
        <div style={{ maxWidth: 120 }}><label htmlFor="fl">{t('addr.floor')}</label><input id="fl" type="number" min={-5} max={100} value={value.floor} onChange={(e) => set({ floor: e.target.value })} /></div>
      </div>
      <div className="actions">
        <button type="button" className="btn ghost small" onClick={locate}>📍 {t('addr.my_location')}</button>
        {mapKey && <button type="button" className="btn ghost small" onClick={() => setMapOn(!mapOn)}>🗺 {t(mapOn ? 'addr.map_hide' : 'addr.map_show')}</button>}
        {value.lat && <span className="ok small">✓ {t('addr.pinned')} ({value.lat}, {value.lng})
          <button type="button" className="btn ghost small" onClick={() => set({ lat: '', lng: '' })}>✕</button></span>}
      </div>
      {geoErr && <p className="error small">{t('addr.geo_error')}</p>}
      {mapOn && <div ref={box} style={{ height: 320, marginTop: 8, borderRadius: 12, overflow: 'hidden' }} aria-label={t('addr.map_show')} />}
      <div className="row">
        <div><label htmlFor="dd">{t('addr.date')}</label><input id="dd" type="date" min={today} value={value.delivery_date} onChange={(e) => set({ delivery_date: e.target.value })} /></div>
        <div><label htmlFor="ds">{t('addr.slot')}</label>
          <select id="ds" value={value.delivery_slot} onChange={(e) => set({ delivery_slot: e.target.value })}>
            <option value="">{t('addr.slot_any')}</option>
            {['morning', 'day', 'evening'].map((s) => <option key={s} value={s}>{t(`addr.slot_${s}`)}</option>)}
          </select></div>
        <div><label htmlFor="cp">{t('addr.phone')}</label><input id="cp" type="tel" maxLength={20} placeholder="+998" value={value.contact_phone} onChange={(e) => set({ contact_phone: e.target.value })} /></div>
      </div>
      <label className="check"><input type="checkbox" checked={value.unloading} onChange={(e) => set({ unloading: e.target.checked })} /> {t('addr.unloading')}</label>
      <div className="field"><label htmlFor="cm">{t('addr.comment')}</label><textarea id="cm" maxLength={500} rows={2} value={value.comment} onChange={(e) => set({ comment: e.target.value })} /></div>
    </fieldset>
  );
}

/** Body fields for POST /api/v1/orders. */
export function addressBody(a: Address) {
  return { ...a, floor: a.floor === '' ? null : Number(a.floor), lat: a.lat || null, lng: a.lng || null,
    delivery_date: a.delivery_date || null };
}
