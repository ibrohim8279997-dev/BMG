'use client';
import { useState } from 'react';
import { useT } from './Providers';
import { api } from '@/lib/api';
import { useFeatures } from '@/lib/features';

function b64ToBytes(s: string) {
  const pad = '='.repeat((4 - (s.length % 4)) % 4);
  const raw = atob((s + pad).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

/** "Notify me in this browser": asks permission, subscribes with BMG's VAPID key, stores it on the server. */
export default function PushToggle() {
  const t = useT();
  const features = useFeatures();
  const [state, setState] = useState<'idle' | 'on' | 'denied' | 'error'>('idle');
  if (!features.web_push || typeof window === 'undefined' || !('PushManager' in window)) return null;
  async function enable() {
    try {
      const { key } = await api('/api/v1/push/key');
      if (!key || (await Notification.requestPermission()) !== 'granted') { setState('denied'); return; }
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToBytes(key) });
      await api('/api/v1/push/subscriptions', { body: sub.toJSON() });
      setState('on');
    } catch { setState('error'); }
  }
  return (
    <div className="card" style={{ marginTop: 16 }}>
      <p className="small">{t('push.hint')}</p>
      {state === 'on' ? <p className="ok small">✓ {t('push.on')}</p>
        : <button className="btn small" onClick={enable}>🔔 {t('push.enable')}</button>}
      {state === 'denied' && <p className="error small">{t('push.denied')}</p>}
      {state === 'error' && <p className="error small">{t('err.server_error')}</p>}
    </div>
  );
}
