/** Funnel step to /api/v1/events. A random browser id (hashed on the server), no personal data; never throws. */
export function track(name: 'calc_started' | 'calc_done' | 'add_to_cart' | 'checkout_open', props?: Record<string, string>) {
  try {
    let sid = localStorage.getItem('bmg.sid');
    if (!sid || !/^[a-f0-9]{32}$/.test(sid)) {
      const b = new Uint8Array(16);
      crypto.getRandomValues(b);
      sid = Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
      localStorage.setItem('bmg.sid', sid);
    }
    const m = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    fetch('/api/v1/events', { method: 'POST', credentials: 'same-origin', keepalive: true,
      headers: { 'Content-Type': 'application/json', ...(m ? { 'X-CSRFToken': decodeURIComponent(m[1]) } : {}) },
      body: JSON.stringify({ name, sid, props }) }).catch(() => {});
  } catch { /* storage blocked: no tracking */ }
}
