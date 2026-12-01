/* The house itself: stills from the project's own 3D configurator (capture-house.mjs), graded to the BMG look and animated in 2D. */
import { clamp, prog, lerp, eo3, eob, eio } from './util.js';
const hp = document.getElementById('hp');
const NAMES = ['fd', 'f1', 'ex', 'ex2', 'a', 'b', 'c', 'd'];
const els = Object.fromEntries(NAMES.map(n => { const i = document.createElement('img'); i.src = `house/${n}.jpg`; i.className = 'hpi'; hp.appendChild(i); return [n, i]; }));
export const platesReady = () => Promise.all(Object.values(els).map(i => i.decode().catch(() => {})));
const win = (t, a, b, c, d) => prog(t, a, b) * (1 - prog(t, c, d));   // 0 -> 1 between a..b, hold, 1 -> 0 between c..d
const set = (n, o, tf = '') => { const e = els[n]; e.style.opacity = clamp(o); e.style.transform = tf; e.style.display = o > .003 ? 'block' : 'none'; };

export function updateHP(t) {
  NAMES.forEach(n => set(n, 0));
  let box = 0, tf = '';
  if (t < 3.35) {                                   // floor -> walls -> roof -> finished house, slow dolly
    box = prog(t, .05, .3) * (1 - prog(t, 2.95, 3.3));
    const z = 1.22 - .2 * eio(prog(t, 0, 3));
    set('fd', win(t, .05, .3, .85, 1.05), `scale(${z + .06}) translateY(${(1 - eo3(prog(t, .05, .5))) * -60}px)`);
    set('f1', win(t, .8, 1.1, 1.6, 1.8), `scale(${z}) translateY(${(1 - eo3(prog(t, .8, 1.3))) * -90}px)`);
    set('ex', win(t, 1.55, 1.85, 2.3, 2.55), `scale(${z - .02}) translateY(${(1 - eo3(prog(t, 1.55, 2.2))) * -120}px)`);
    set('a', win(t, 2.25, 2.65, 99, 100), `scale(${z - .04 + .05 * prog(t, 2.2, 3.3)}) translateY(${(1 - eo3(prog(t, 2.25, 2.8))) * -50}px) rotate(${(1 - eo3(prog(t, 2.25, 2.9))) * -1.5}deg)`);
  } else if (t >= 8.0 && t < 19.5) {                 // small, under the phone; orbits through the other views
    const e = eob(prog(t, 8.0, 8.7)); box = prog(t, 8.0, 8.5) * (1 - prog(t, 19.0, 19.4));
    tf = `translateY(${lerp(520, 370, e)}px) scale(${.55 * (.9 + .1 * e)})`;
    const k = (t - 8) / 2.5, i = Math.floor(k) % 4, f = prog(k % 1, .7, 1); const seq = ['b', 'c', 'd', 'a'];
    set(seq[i], 1, `scale(${1 + .03 * (k % 1)})`); set(seq[(i + 1) % 4], f, `scale(1)`);
  } else if (t >= 24) {                              // the finished house, glowing, orbiting
    const e = eob(prog(t, 24.0, 24.8)); box = prog(t, 24.0, 24.5);
    tf = `translateY(${lerp(500, 330, e)}px) scale(${.45 + .35 * e})`;
    const k = (t - 24) / 1.6, i = Math.floor(k) % 4, f = prog(k % 1, .6, 1); const seq = ['c', 'd', 'a', 'b'];
    set(seq[i], 1, `scale(${1 + .04 * (k % 1)})`); set(seq[(i + 1) % 4], f, 'scale(1)');
  }
  hp.style.opacity = clamp(box); hp.style.transform = tf;
  hp.style.filter = `contrast(1.18) saturate(1.05) brightness(${t >= 24 ? 1.05 : .95}) drop-shadow(0 0 ${t >= 24 ? 60 : 28}px rgba(0,120,255,.55))`;
}
