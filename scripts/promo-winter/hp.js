/* The hero: stills of the BMG house from the project's own 3D configurator (capture-house.mjs, winter), assembled in the
 * snow and lit. Dusk stills are graded cold for the build; the night stills carry the warm windows. */
import { clamp, prog, lerp, eo3, eob, eio } from './util.js';
const hp = document.getElementById('hp');
const NAMES = ['d_fd', 'd_f1', 'd_ex', 'w_dusk', 'w_night', 'n_b', 'n_c', 'n_d', 'n_close'];
const els = Object.fromEntries(NAMES.map(n => { const i = document.createElement('img'); i.src = `house/${n}.jpg`; i.className = 'hpi'; hp.appendChild(i); return [n, i]; }));
export const platesReady = () => Promise.all(Object.values(els).map(i => i.decode().catch(() => {})));
const win = (t, a, b, c, d) => prog(t, a, b) * (1 - prog(t, c, d));
const NIGHT = 'brightness(1.5) contrast(.8) saturate(1.15)';   // lifts the plate's dark snow to the world's snow tone
const COLD = 'saturate(.55) hue-rotate(185deg) saturate(.7) brightness(.78) contrast(1.15)';   // dusk pink -> cold blue
function set(n, o, tf = '', f = '') { const e = els[n]; e.style.opacity = clamp(o); e.style.transform = tf; e.style.filter = f; e.style.display = o > .003 ? 'block' : 'none'; }
/* az of the camera in each still (for the 3D world to follow) */
export const PLATE_AZ = { w_night: .7, n_b: 2.2, n_c: 3.9, n_d: 5.4 };

/** returns the azimuth the world camera should use while the house is on screen */
export function updateHP(t) {
  NAMES.forEach(n => set(n, 0));
  let box = 0, tf = '', az = .7;
  if (t >= 12.9 && t < 20.2) {                       // build: foundation -> floor -> section with roof -> house -> windows light up
    box = prog(t, 12.9, 13.2) * (1 - prog(t, 19.75, 20.15));
    const drop = (a) => `translateY(${(1 - eob(prog(t, a, a + .55))) * -140}px) scale(${.92 + .08 * eob(prog(t, a, a + .55))})`;
    set('d_fd', win(t, 12.9, 13.15, 13.75, 13.95), `scale(1.08) ${drop(12.9)}`, COLD);
    set('d_f1', win(t, 13.7, 13.95, 14.55, 14.75), `scale(1.02) ${drop(13.7)}`, COLD);
    set('d_ex', win(t, 14.5, 14.75, 15.35, 15.55), drop(14.5), COLD);
    set('w_dusk', win(t, 15.3, 15.55, 16.3, 16.55), drop(15.3), COLD);
    const push = 1 + .07 * eio(prog(t, 16.4, 19.9));
    set('w_night', prog(t, 16.3, 16.45), `scale(${push})`, `brightness(${1.5 + 1.4 * Math.exp(-Math.max(0, t - 16.4) * 3) * (t > 16.4)}) contrast(.8) saturate(1.15)`);
    tf = `translateY(${lerp(80, 60, prog(t, 12.9, 19.9))}px) scale(.9)`;
  } else if (t >= 26.0) {                            // finale: the warm house orbits under the logo
    box = prog(t, 26.0, 26.5);
    const seq = ['w_night', 'n_b', 'n_c'], k = (t - 26) / 1.35, i = Math.min(2, Math.floor(k)), f = i < 2 ? prog(k % 1, .55, 1) : 0;
    set(seq[i], 1, `scale(${1 + .03 * (k - i)})`, NIGHT); if (i < 2) set(seq[i + 1], f, 'scale(1)', NIGHT);
    az = lerp(PLATE_AZ[seq[i]], PLATE_AZ[seq[Math.min(2, i + 1)]], eio(f));
    const e = eob(prog(t, 26.0, 26.8)); tf = `translateY(${lerp(520, 250, e)}px) scale(${.45 + .27 * e})`;
  }
  hp.style.opacity = clamp(box); hp.style.transform = tf;
  return az;
}
