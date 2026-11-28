// Uzbek Latin -> Cyrillic. Same rules as backend apps/catalog/text.py uz_to_cyrillic; {placeholders} are kept.
const PAIRS = [["o‘", 'ў'], ["o'", 'ў'], ['oʻ', 'ў'], ['o’', 'ў'], ["g‘", 'ғ'], ["g'", 'ғ'], ['gʻ', 'ғ'], ['g’', 'ғ'],
  ['sh', 'ш'], ['ch', 'ч'], ['yo', 'ё'], ['yu', 'ю'], ['ya', 'я'], ['ye', 'е'], ['ts', 'ц']];
const ONE = { a: 'а', b: 'б', d: 'д', e: 'е', f: 'ф', g: 'г', h: 'ҳ', i: 'и', j: 'ж', k: 'к', l: 'л', m: 'м', n: 'н',
  o: 'о', p: 'п', q: 'қ', r: 'р', s: 'с', t: 'т', u: 'у', v: 'в', x: 'х', y: 'й', z: 'з', 'ʼ': 'ъ', '’': 'ъ', "'": 'ъ' };
const isAlpha = (c) => /\p{L}/u.test(c);
const up = (c, like) => (like !== like.toLowerCase() ? c.toUpperCase() : c);

export function uzToCyrillic(text) {
  const s = String(text ?? '');
  let out = '';
  let i = 0;
  while (i < s.length) {
    if (s[i] === '{') {
      const j = s.indexOf('}', i);
      if (j > 0) { out += s.slice(i, j + 1); i = j + 1; continue; }
    }
    if (s.startsWith('http', i) || s[i] === '/') {      // keep links and paths
      const m = /^\S+/.exec(s.slice(i));
      out += m[0]; i += m[0].length; continue;
    }
    const low = s.slice(i, i + 2).toLowerCase();
    const pair = PAIRS.find(([lat]) => lat === low);
    if (pair) { out += up(pair[1], s[i]); i += 2; continue; }
    const ch = s[i];
    let c = ONE[ch.toLowerCase()];
    if (c === undefined) { out += ch; i += 1; continue; }
    if (ch.toLowerCase() === 'e' && (i === 0 || !isAlpha(s[i - 1]))) c = 'э';
    out += up(c, ch);
    i += 1;
  }
  return out;
}

export function toOzDict(uz) {
  const out = {};
  for (const [k, v] of Object.entries(uz)) out[k] = uzToCyrillic(v);
  return out;
}
