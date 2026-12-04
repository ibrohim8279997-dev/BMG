/* 2D layers over the 3D: headlines, subtitles, the BMG phone, benefit icons, payment, logo, CTA. Pure functions of t. */
import { clamp, prog, lerp, eo3, eo5, eob, eio, fmt } from './util.js';
const $ = id => document.getElementById(id);

export const logoSvg = (id = 'a') => `<svg viewBox="0 0 64 64"><defs><linearGradient id="g${id}" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#0047FF"/><stop offset="1" stop-color="#35BDFF"/></linearGradient></defs>
<rect x="1.5" y="1.5" width="61" height="61" rx="4" fill="none" stroke="#fff" stroke-width="2.4"/>
<rect x="9.5" y="34" width="5.5" height="14" fill="url(#g${id})"/><rect x="17.5" y="26" width="5.5" height="22" fill="url(#g${id})"/><rect x="25.5" y="17" width="5.5" height="31" fill="url(#g${id})"/>
<path fill="#fff" fill-rule="evenodd" d="M35 16h9.5c5 0 8.5 3.2 8.5 7.6 0 2.9-1.5 5-3.8 6.2 3.2 1 5.3 3.6 5.3 7.2 0 5-3.9 8-9.4 8H35zM41 21.5v6h3c2 0 3.2-1.1 3.2-3s-1.2-3-3.2-3zM41 33v8.5h3.6c2.4 0 3.8-1.5 3.8-4.2s-1.4-4.3-3.8-4.3z"/></svg>`;
const FLAKE = `<svg class="flk" viewBox="-12 -12 24 24"><g stroke="#8fd8ff" stroke-width="1.6" stroke-linecap="round" fill="none">${[0, 60, 120].map(a => `<g transform="rotate(${a})"><path d="M0-10V10M-3-7L0-4 3-7M-3 7L0 4 3 7"/></g>`).join('')}</g></svg>`;

/* ---------- headlines: words rise in one after another ---------- */
const HEADS = [
  { a: .9, b: 3.9, size: 92, lines: [['В', 'Ташкенте'], ['первый', 'снег', FLAKE]], at: [1.0, 1.15, 1.55, 1.75, 2.0], em: ['первый', 'снег'] },
  { a: 4.4, b: 9.9, size: 84, lines: [['Все', 'откладывают'], ['до', 'весны...']], at: [4.6, 4.8, 5.4, 5.6], em: ['весны...'] },
  { a: 10.6, b: 19.9, size: 92, lines: [['А', 'умные —'], ['уже', 'строят']], at: [10.7, 10.9, 11.3, 11.5], em: ['уже', 'строят'] },
  { a: 20.2, b: 25.9, size: 80, lines: [['Всё', 'в', 'одной'], ['корзине', 'BMG']], at: [20.3, 20.4, 20.5, 23.4, 23.6], em: ['корзине', 'BMG'] },
  { a: 26.2, b: 30, size: 84, lines: [['BMG —', 'стройка'], ['даже', 'зимой']], at: [26.3, 26.5, 26.9, 27.1], em: ['BMG —', 'зимой'] },
];
const head = $('head');
head.innerHTML = HEADS.map((h, hi) => `<div class="hd" data-i="${hi}" style="font-size:${h.size}px">${h.lines.map(ln => `<span class="ln">${ln.map(w => `<span class="w${h.em.includes(w) ? ' em' : ''}">${w}</span>`).join('')}</span>`).join('')}</div>`).join('');
const hdWrap = [...head.querySelectorAll('.hd')], hdEls = hdWrap.map(e => [...e.querySelectorAll('.w')]);
export function updateHead(t) {
  HEADS.forEach((h, i) => {
    const vis = t >= h.a - .05 && t <= h.b + .05; hdWrap[i].style.display = vis ? 'block' : 'none'; if (!vis) return;
    const out = 1 - prog(t, h.b - .25, h.b);
    hdEls[i].forEach((w, k) => { const st = h.at[Math.min(k, h.at.length - 1)] + Math.max(0, k - h.at.length + 1) * .12, p = clamp((t - st) / .38);
      w.style.opacity = eo3(p) * out; w.style.transform = `translateY(${(1 - eob(p)) * 70}px) scale(${.85 + .15 * eob(p)})`; w.style.filter = `blur(${(1 - eo3(p)) * 10}px)`; });
  });
}

/* ---------- subtitles (timed to the voice-over, see voice.py) ---------- */
export let SUBS = [];
export function setSubs(list) { SUBS = list; }
const sub = $('sub'); let lastSub = -2;
export function updateSub(t) {
  const i = SUBS.findIndex(s => t >= s[0] && t < s[1]);
  sub.style.opacity = i < 0 ? 0 : 1; if (i < 0) { lastSub = -2; return; }
  const [a, b, text] = SUBS[i];
  if (lastSub !== i) { sub.innerHTML = text.split(' ').map(w => `<span class="w${/^[А-ЯЁA-Z]{3,}[!?.,—:…]*$/.test(w) ? ' em' : ''}">${w}</span>`).join(''); lastSub = i; }
  const ws = sub.children, n = ws.length;
  for (let k = 0; k < n; k++) { const p = clamp((t - (a + (b - a) * .7 * k / n)) / .16); ws[k].style.display = p > 0 ? 'inline-block' : 'none'; ws[k].style.opacity = p; ws[k].style.transform = `translateY(${(1 - eob(p)) * 24}px) scale(${.8 + .2 * eob(p)})`; }
}

/* ---------- phone (10.0 - 14.2) ---------- */
const phone = $('phone');
phone.innerHTML = `<div class="ph"><div class="notch"></div><div class="bar"><span>BMG · Зимняя смета</span><span>❄</span></div>
<div class="fld" style="top:100px"><span>Объект</span><b id="f1"></b></div><div class="fld" style="top:168px"><span>Сезон</span><b id="f2"></b></div>
<div class="btn" id="btn" style="top:240px">Собрать корзину</div>
<div class="res" id="res" style="top:318px"><small>Материалы</small>
<div class="row"><span>Газоблок D500</span><em>✓</em></div><div class="row"><span>Цемент М500</span><em>✓</em></div><div class="row"><span>Утеплитель</span><em>✓</em></div><div class="row"><span>Металлочерепица</span><em>✓</em></div></div>
<div class="screenflash" id="sfl"></div></div>`;
const typed = (s, a, b, t) => s.slice(0, Math.floor(prog(t, a, b) * (s.length + 1)));
export function updatePhone(t) {
  const vis = t >= 9.9 && t < 13.3; phone.style.display = vis ? 'block' : 'none'; $('pglow').style.display = phone.style.display; if (!vis) return;
  const pin = eo5(prog(t, 9.9, 10.6)), pout = eio(prog(t, 12.6, 13.2));
  phone.style.opacity = pin * (1 - pout);
  phone.style.transform = `translateY(${(1 - pin) * 600 - pout * 380 + 50}px) rotateX(${(1 - pin) * 35}deg) rotateZ(${(1 - pin) * -8}deg) scale(${(1.12 + .12 * eio(prog(t, 10.6, 12.6))) * (1 - pout * .5)})`;   // slow push-in
  const gl = $('pglow'); gl.style.opacity = pin * (1 - pout) * (.8 + .2 * Math.sin(t * 5)) + .5 * prog(t, 11.36, 11.42) * (1 - prog(t, 11.42, 11.9)); gl.style.transform = `scale(${1 + .15 * prog(t, 11.36, 11.9)})`;   // the screen lights the snow, flares on the press
  $('sfl').style.opacity = clamp(1 - prog(t, 10.25, 10.9)) * prog(t, 10.15, 10.25);
  $('f1').textContent = typed('Дом 160 м²', 10.45, 10.95, t); $('f2').textContent = typed('❄ Зима', 10.95, 11.3, t);
  const press = prog(t, 11.35, 11.45) * (1 - prog(t, 11.45, 11.65)); $('btn').style.transform = `scale(${1 - .06 * press})`;
  [...$('res').querySelectorAll('.row')].forEach((r, i) => { const p = eob(prog(t, 11.6 + i * .22, 11.95 + i * .22)); r.style.opacity = clamp(p * 2); r.style.transform = `translateX(${(1 - p) * 30}px)`; });
  $('res').style.opacity = prog(t, 11.5, 11.7);
}

/* ---------- benefit icons (20 - 23.2) and payment ---------- */
const icons = $('icons');
const ICON_SVG = {
  down: '<svg viewBox="0 0 48 48"><path d="M24 8v28M12 26l12 12 12-12" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  truck: '<svg viewBox="0 0 48 48" fill="none" stroke="#fff" stroke-width="3.5" stroke-linejoin="round"><path d="M4 12h24v20H4zM28 19h9l7 7v6H28z"/><circle cx="13" cy="35" r="4" fill="#0a2a8a"/><circle cx="36" cy="35" r="4" fill="#0a2a8a"/></svg>',
  house: '<svg viewBox="0 0 48 48" fill="none" stroke="#fff" stroke-width="3.5" stroke-linejoin="round"><path d="M6 23L24 8l18 15M11 19v21h26V19"/><rect x="20" y="28" width="8" height="12" fill="#ffc35a" stroke="none"/></svg>',
};
const ICONS = [['down', 'ЦЕНЫ НИЖЕ'], ['truck', 'ДОСТАВКА БЫСТРЕЕ'], ['house', 'К ВЕСНЕ — УЖЕ ДОМ']];
icons.innerHTML = ICONS.map(([k, txt], i) => `<div class="ic" id="ic${i}"><i>${ICON_SVG[k]}</i><b>${txt}</b></div>`).join('');
export function updateIcons(t) {
  const on = t >= 20.0 && t < 23.35; icons.style.display = on ? 'block' : 'none'; if (!on) return;
  ICONS.forEach((_, i) => { const st = 20.05 + i * 1.0, p = eob(prog(t, st, st + .45)), out = eio(prog(t, 22.8 + i * .05, 23.2 + i * .05)); const e = $('ic' + i);
    e.style.opacity = clamp(p * 2) * (1 - out); e.style.transform = `translate(${(1 - p) * (i % 2 ? 300 : -300)}px, ${out * -200}px) scale(${.6 + .4 * p})`;
    e.style.boxShadow = `0 0 ${30 + 60 * Math.max(0, 1 - Math.abs(t - st - .3) * 2)}px rgba(0,140,255,.85)`; });
}
const pay = $('pay');
pay.innerHTML = `<div class="clickbadge" id="cb"><i></i><b>Click</b></div><div class="paid" id="paid"><svg viewBox="0 0 90 90"><circle cx="45" cy="45" r="40" fill="url(#pg)"/><defs><linearGradient id="pg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#00A3FF"/><stop offset="1" stop-color="#0047FF"/></linearGradient></defs><path id="chk" d="M26 47l14 14 25-30" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1" stroke-dashoffset="1" pathLength="1"/></svg><span>Оплачено</span></div>`;
export function updatePay(t) {
  const on = t >= 24.0 && t < 26.1; pay.style.display = on ? 'block' : 'none'; if (!on) return;
  const out = 1 - prog(t, 25.7, 26.05), p = eob(prog(t, 24.0, 24.5)); $('cb').style.transform = `scale(${p})`; $('cb').style.opacity = clamp(p * 2) * out;
  const pp = eob(prog(t, 24.55, 24.95)); $('paid').style.opacity = clamp(pp * 2) * out; $('paid').style.transform = `scale(${.6 + .4 * pp})`; $('chk').style.strokeDashoffset = 1 - eo3(prog(t, 24.6, 25.0));
}
