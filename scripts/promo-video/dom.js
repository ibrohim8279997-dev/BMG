import { clamp, prog, lerp, eo3, eo5, eob, eio, rng, fmt } from './util.js';
const $ = id => document.getElementById(id);

export const logoSvg = (id = 'a') => `<svg viewBox="0 0 64 64"><defs><linearGradient id="g${id}" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#0047FF"/><stop offset="1" stop-color="#35BDFF"/></linearGradient></defs>
<rect x="1.5" y="1.5" width="61" height="61" rx="4" fill="none" stroke="#fff" stroke-width="2.4"/>
<rect x="9.5" y="34" width="5.5" height="14" fill="url(#g${id})"/><rect x="17.5" y="26" width="5.5" height="22" fill="url(#g${id})"/><rect x="25.5" y="17" width="5.5" height="31" fill="url(#g${id})"/>
<path fill="#fff" fill-rule="evenodd" d="M35 16h9.5c5 0 8.5 3.2 8.5 7.6 0 2.9-1.5 5-3.8 6.2 3.2 1 5.3 3.6 5.3 7.2 0 5-3.9 8-9.4 8H35zM41 21.5v6h3c2 0 3.2-1.1 3.2-3s-1.2-3-3.2-3zM41 33v8.5h3.6c2.4 0 3.8-1.5 3.8-4.2s-1.4-4.3-3.8-4.3z"/></svg>`;

/* ---------- headlines (kinetic words) ---------- */
const HEADS = [
  { a: 3.2, b: 7.9, size: 86, lines: [['Бегаешь', 'по'], ['базарам?'], ['Переплачиваешь?']], at: [3.35, 3.55, 3.8, 5.3] , em: ['базарам?', 'Переплачиваешь?'] },
  { a: 8.2, b: 18.9, size: 74, lines: [['Описал', 'объект', '→'], ['получил', 'смету'], ['за 1 минуту']], at: [8.4, 8.55, 8.7, 8.95, 9.1, 9.35], em: ['смету', 'за 1 минуту'] },
  { a: 19.2, b: 23.9, size: 90, lines: [['Всё в одной'], ['корзине.'], ['Оплата через Click']], at: [19.3, 19.5, 19.7, 22.0], em: ['корзине.', 'Click'] },
  { a: 24.3, b: 30, size: 88, lines: [['BMG —'], ['стройка в'], ['одном месте']], at: [24.4, 24.7, 25.0, 25.3], em: ['BMG —', 'одном месте'] },
];
const HOOK = { text1: 'СТРОЙКА БЕЗ', text2: 'ЛИШНИХ ТРАТ' };
const head = $('head');
head.innerHTML = HEADS.map((h, hi) => `<div class="hd" data-i="${hi}" style="font-size:${h.size}px">${h.lines.map((ln, li) => `<span class="ln">${ln.map(w => `<span class="w${h.em.includes(w) ? ' em' : ''}">${w}</span>`).join('')}</span>`).join('')}</div>`).join('') + `<div class="hd" id="hook" style="font-size:118px"><span class="ln" id="h1"></span><span class="ln" id="h2"></span></div>`;
head.querySelectorAll('.hd').forEach(e => { e.style.position = 'absolute'; e.style.left = 0; e.style.right = 0; });
const hdEls = [...head.querySelectorAll('.hd[data-i]')].map(e => [...e.querySelectorAll('.w')]);

export function updateHead(t) {
  // hook typewriter 0.35 - 1.9
  const hook = $('hook'), n1 = HOOK.text1.length, n2 = HOOK.text2.length;
  const c = Math.floor(prog(t, .35, 1.9) * (n1 + n2 + 1));
  const s1 = HOOK.text1.slice(0, Math.min(c, n1)), s2 = c > n1 ? HOOK.text2.slice(0, c - n1 - 1) : '';
  const caret = '<span class="caret"></span>';
  const shake = t > 1.15 && t < 1.75 ? (k => `translate(${Math.sin(t * 90) * k}px,${Math.cos(t * 70) * k * .7}px)`)(10 * (1 - prog(t, 1.15, 1.75))) : 'none';
  const word = (w, sh) => `<span style="display:inline-block;${sh ? `transform:${shake};color:#35BDFF;text-shadow:0 0 40px #00A3FF` : ''}">${w}</span>`;
  const ln2 = s2.length > 6 ? word(s2.slice(0, 6), true) + ' ' + s2.slice(6) : (s2.length ? word(s2, true) : '');
  $('h1').innerHTML = s1 + (c <= n1 && c > 0 ? caret : '');
  $('h2').innerHTML = ln2 + (c > n1 && c <= n1 + n2 + 1 && t < 2.3 ? caret : '');
  hook.style.opacity = t < 0.3 ? 0 : 1 - prog(t, 2.7, 3.0);
  hook.style.top = '0px';
  HEADS.forEach((h, i) => {
    const words = hdEls[i]; const wrap = head.querySelectorAll('.hd[data-i]')[i];
    const vis = t >= h.a - .05 && t <= h.b + .05; wrap.style.display = vis ? 'block' : 'none'; if (!vis) return;
    const out = 1 - prog(t, h.b - .2, h.b);
    words.forEach((w, k) => { const st = h.at[Math.min(k, h.at.length - 1)] + (k >= h.at.length ? .12 * (k - h.at.length + 1) : 0); const p = clamp((t - (k < words.length ? st : st)) / .35);
      w.style.opacity = eo3(p) * out; w.style.transform = `translateY(${(1 - eob(p)) * 70}px) scale(${.85 + .15 * eob(p)})`; });
  });
}

/* ---------- subtitles ---------- */
const SUBS = [
  [.2, 1.5, 'СТРОЙКА без лишних трат?!'], [1.7, 2.95, 'ДА, ТАК МОЖНО!'],
  [3.1, 4.7, 'Ты всё ещё бегаешь по базарам?'], [5.25, 6.6, 'Сравниваешь цены...'], [6.7, 7.95, 'переплачиваешь...'],
  [8.1, 9.2, 'А в BMG — ПРОСТО!'], [9.3, 10.7, 'Описал дом: 160 квадратов,'], [10.8, 12.4, 'два этажа, Ташкент —'], [12.45, 13.0, 'И ВСЁ!'], [13.1, 14.0, 'Смета готова!'],
  [14.1, 15.2, 'Восемьдесят один миллион'], [15.3, 16.35, 'пятьсот десять тысяч —'], [16.4, 17.3, 'и ты видишь ВСЁ:'], [17.4, 19.0, 'газоблок, цемент, арматуру, кровлю!'],
  [19.6, 20.9, 'Всё в одной корзине.'], [21.0, 22.4, 'Оплатил через Click.'], [22.6, 23.9, 'Ждёшь доставку.'],
  [24.1, 26.3, 'BMG — стройка в ОДНОМ месте!'], [26.4, 28.3, 'Пиши в директ — рассчитаем смету'], [28.4, 29.9, 'БЕСПЛАТНО!'],
];
const sub = $('sub'); let lastSub = -2;
export function updateSub(t) {
  const i = SUBS.findIndex(s => t >= s[0] && t < s[1]);
  sub.style.opacity = i < 0 ? 0 : 1;
  if (i < 0) { lastSub = -2; return; }
  const [a, b, text] = SUBS[i];
  if (lastSub !== i) { sub.innerHTML = text.split(' ').map(w => `<span class="w${/^[А-ЯЁA-Z]{3,}[!?.,—:]*$/.test(w) ? ' em' : ''}">${w}</span>`).join(''); lastSub = i; }
  const ws = sub.children; const n = ws.length;
  for (let k = 0; k < n; k++) { const p = clamp((t - (a + (b - a) * .55 * k / n)) / .16); ws[k].style.opacity = p; ws[k].style.transform = `translateY(${(1 - eob(p)) * 24}px) scale(${.8 + .2 * eob(p)})`; }
}

/* ---------- Scene 2 : the bazaar mess ---------- */
const s2 = $('s2');
const TAGS = ['Цемент М400 — <s>64 000</s>', 'Цемент М400 — 58 500', 'Арматура 12 — 11 200/м', 'А у соседа дешевле?!', 'Газоблок — 48 000', 'Доставка +150 000', 'Нал или карта?', 'Скидку дадите?', 'Кровля — 3 прайса', 'Где брать?!', 'Цена изменилась', 'Позвоните позже'];
const rr = rng(5);
const tagEls = TAGS.map((h, i) => { const e = document.createElement('div'); e.className = 'tag'; e.innerHTML = h; e.dataset.x = 60 + rr() * 520; e.dataset.y = 330 + rr() * 1000; e.dataset.r = (rr() - .5) * 30; e.dataset.s = 3.1 + i * .1; s2.appendChild(e); return e; });
const rc = [['Цемент 40 меш', '58 500', '12'], ['Арматура', '112 000', '30'], ['Газоблок', '4 800 000', '1'], ['Доставка', '350 000', '1'], ['Кровля', '9 140 000', '1']];
const rcEls = rc.map((r, i) => { const e = document.createElement('div'); e.className = 'rcpt'; e.innerHTML = `ЧЕК №${3010 + i * 17}<hr>${r[0]}<br>${r[2]} шт × ${r[1]}<br>НДС, наценка<br>комиссия<hr><span class="tot">ИТОГО ${(+r[1].replace(/\s/g, '') * 1.2 | 0).toLocaleString('ru').replace(/,/g, ' ')}</span>`; e.dataset.i = i; s2.appendChild(e); return e; });
const calc = document.createElement('div'); calc.className = 'calc'; calc.innerHTML = '<div class="disp" id="disp">0</div><div class="keys">' + '<i></i>'.repeat(16) + '</div>'; s2.appendChild(calc);
const shards = []; { const cols = 5, rows = 7, r2 = rng(9); const px = []; for (let y = 0; y <= rows; y++) { px[y] = []; for (let x = 0; x <= cols; x++) px[y][x] = [x / cols * 100 + (x && x < cols ? (r2() - .5) * 12 : 0), y / rows * 100 + (y && y < rows ? (r2() - .5) * 9 : 0)]; }
  for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) { const a = px[y][x], b = px[y][x + 1], c = px[y + 1][x + 1], d = px[y + 1][x]; [[a, b, c], [a, c, d]].forEach(tri => { const s = calc.cloneNode(true); s.id = ''; s.className = 'calc shard'; s.style.left = calc.style.left; s.style.clipPath = `polygon(${tri.map(p => p[0] + '% ' + p[1] + '%').join(',')})`; s.style.display = 'none'; const cx = (tri[0][0] + tri[1][0] + tri[2][0]) / 3 - 50, cy = (tri[0][1] + tri[1][1] + tri[2][1]) / 3 - 50; s.dataset.vx = cx * 9 + (r2() - .5) * 200; s.dataset.vy = cy * 9 - 300 + (r2() - .5) * 200; s.dataset.rot = (r2() - .5) * 720; s2.appendChild(s); shards.push(s); }); } }
const person = document.createElement('div'); person.id = 'person';
person.innerHTML = `<svg viewBox="0 0 700 900" fill="none" stroke="#00A3FF" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" style="filter:drop-shadow(0 0 18px #00A3FF)">
<circle cx="350" cy="230" r="105" fill="#050b1c"/><path d="M290 215q15-14 30 0M385 215q15-14 30 0" stroke="#fff"/><path d="M310 285q40-26 80 0" stroke="#fff"/><path d="M262 150q88-70 176 0" />
<path d="M110 760q10-250 170-290l70 30 70-30q160 40 170 290" fill="#050b1c"/><path d="M330 470l20 40 20-40"/>
<path d="M232 600q-60 20-30 120l110 20" /><rect x="205" y="520" width="130" height="220" rx="22" fill="#02050d" stroke="#fff" transform="rotate(-16 270 630)"/><text x="225" y="640" fill="#ff4d5e" stroke="none" font-size="46" font-weight="900" font-family="Inter" transform="rotate(-16 270 630)">−60 000</text></svg>`; s2.appendChild(person);

const DIG = '0123456789';
export function updateS2(t) {
  const vis = t >= 3.0 && t < 8.3; s2.style.opacity = vis ? eo3(prog(t, 3.0, 3.2)) * (1 - prog(t, 7.95, 8.25)) : 0; s2.style.display = vis ? 'block' : 'none'; if (!vis) return;
  tagEls.forEach(e => { const st = +e.dataset.s, p = clamp((t - st) / .3), on = t > st && t < 4.7; e.style.display = on ? 'block' : 'none';
    const fade = 1 - prog(t, 4.35, 4.7); const sh = Math.sin(t * 60 + st * 7) * 4 * (1 - p);
    e.style.opacity = fade; e.style.transform = `translate(${+e.dataset.x + sh}px,${+e.dataset.y + Math.sin(t * 8 + st) * 6 + (1 - eob(p)) * 120}px) rotate(${+e.dataset.r}deg) scale(${.5 + .5 * eob(p)})`; });
  rcEls.forEach((e, i) => { const st = 4.45 + i * .18, p = clamp((t - st) / .45), on = t > st && t < 5.75; e.style.display = on ? 'block' : 'none';
    const x = 60 + (i % 3) * 330 + (i > 2 ? 140 : 0), y = 1330 - (i * 215) % 860 - (i > 2 ? 120 : 0);
    e.style.opacity = 1 - prog(t, 5.5, 5.75); e.style.transform = `translate(${x}px,${lerp(1950, y, eo5(p))}px) rotate(${(i - 2) * 6}deg)`; });
  const calcOn = t >= 5.5 && t < 6.55; calc.style.display = calcOn ? 'block' : 'none';
  if (calcOn) { const p = clamp((t - 5.5) / .35); calc.style.opacity = eo3(p); calc.style.transform = `scale(${.7 + .3 * eob(p)}) rotate(${Math.sin(t * 40) * 1.2 * prog(t, 6, 6.55)}deg)`;
    const k = Math.floor(t * 30); const rk = rng(k * 7 + 1); const n = 4 + Math.floor(prog(t, 5.6, 6.5) * 4); let s = ''; for (let i = 0; i < n; i++) s += DIG[Math.floor(rk() * 10)]; $('disp').textContent = fmt(+s); }
  shards.forEach(sh => { const p = clamp((t - 6.5) / 1.3), on = t >= 6.5 && t < 7.7; sh.style.display = on ? 'block' : 'none';
    if (on) { sh.style.opacity = 1 - prog(t, 6.9, 7.6); sh.style.transform = `translate(${+sh.dataset.vx * p}px,${+sh.dataset.vy * p + 900 * p * p}px) rotate(${+sh.dataset.rot * p}deg) scale(${1 - .3 * p})`; } });
  const pp = prog(t, 6.9, 7.3); person.style.display = t >= 6.85 ? 'block' : 'none'; person.style.opacity = eo3(pp); person.style.transform = `translateY(${(1 - eo3(pp)) * 120}px) rotate(${Math.sin(t * 3) * 1.4}deg)`;
}

/* ---------- Phone ---------- */
const phone = $('phone');
phone.innerHTML = `<div class="ph"><div class="notch"></div><div class="bar"><span>BMG · Калькулятор</span><span>●●●</span></div>
<div class="fld" style="top:100px"><span>Площадь</span><b id="f1"></b></div><div class="fld" style="top:168px"><span>Этажей</span><b id="f2"></b></div><div class="btn" id="btn" style="top:306px;height:56px;font-size:24px">Рассчитать смету</div>
<div class="fld" style="top:236px;"><span>Город</span><b id="f3"></b></div>
<div class="res" id="res" style="top:380px"><small>Смета готова</small><div class="sum" id="sum">0 сум</div>
<div class="row"><span>Газоблок</span><em id="r1">✓</em></div><div class="row"><span>Цемент</span><em id="r2">✓</em></div><div class="row"><span>Арматура</span><em id="r3">✓</em></div><div class="row"><span>Металлочерепица</span><em id="r4">✓</em></div></div></div>`;
const typed = (s, a, b, t) => s.slice(0, Math.floor(prog(t, a, b) * (s.length + 1)));
export function phoneAnchor() { return { x: 540, y: 640 }; }
export function updatePhone(t) {
  const vis = t >= 8.0 && t < 19.5; phone.style.display = vis ? 'block' : 'none'; if (!vis) return;
  const pin = eo5(prog(t, 8.0, 8.8)), pout = eio(prog(t, 18.7, 19.4)); phone.style.opacity = pin * (1 - pout);
  phone.style.transform = `translateY(${(1 - pin) * 500 + Math.sin(t * 1.6) * 8 - pout * 140}px) rotateY(${(1 - pin) * -40 + Math.sin(t * .9) * 5}deg) rotateX(${Math.sin(t * 1.1) * 2}deg) scale(${1 - pout * .3})`;
  $('f1').textContent = typed('160 м²', 8.9, 9.7, t); $('f2').textContent = typed('2 этажа', 10.0, 10.7, t); $('f3').textContent = typed('Ташкент', 10.9, 11.7, t);
  const press = prog(t, 12.0, 12.15) * (1 - prog(t, 12.15, 12.35)); $('btn').style.transform = `scale(${1 - .06 * press})`; $('btn').style.boxShadow = `0 0 ${20 + 60 * press}px rgba(0,163,255,.9)`;
  const rp = eob(prog(t, 12.8, 13.4)); const res = $('res'); res.style.opacity = rp; res.style.transform = `translateY(${(1 - rp) * 40}px)`;
  $('sum').textContent = fmt(81510000 * eo3(prog(t, 13.3, 16.0))) + ' сум';
  [1, 2, 3, 4].forEach(i => { const p = eob(prog(t, 14.0 + i * .55, 14.4 + i * .55)); const r = $('r' + i).parentElement; r.style.opacity = clamp(p * 2); r.style.transform = `translateX(${(1 - p) * 30}px)`; });
}

/* ---------- Payment overlay ---------- */
const pay = $('pay');
pay.innerHTML = `<div class="clickbadge" id="cb"><i></i><b>Click</b></div><div class="paid" id="paid"><svg viewBox="0 0 90 90"><circle cx="45" cy="45" r="40" fill="url(#pg)"/><defs><linearGradient id="pg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#00A3FF"/><stop offset="1" stop-color="#0047FF"/></linearGradient></defs><path id="chk" d="M26 47l14 14 25-30" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1" stroke-dashoffset="1" pathLength="1"/></svg><span>Оплачено</span></div>`;
export function updatePay(t) {
  const on = t >= 22.2 && t < 24.0; pay.style.display = on ? 'block' : 'none'; pay.style.opacity = on ? 1 : 0; if (!on) return;
  const cb = $('cb'), p = eob(prog(t, 22.2, 22.8)); cb.style.transform = `scale(${p}) translateY(${(1 - p) * 60}px)`; cb.style.opacity = clamp(p * 2) * (1 - prog(t, 23.6, 23.95));
  const pp = eob(prog(t, 23.0, 23.4)); $('paid').style.opacity = clamp(pp * 2) * (1 - prog(t, 23.6, 23.95)); $('paid').style.transform = `scale(${.6 + .4 * pp})`; $('chk').style.strokeDashoffset = 1 - eo3(prog(t, 23.1, 23.55));
}
