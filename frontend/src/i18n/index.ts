import ru from './ru.json';
import uz from './uz.json';
import en from './en.json';
import oz from './oz.json';   // Uzbek Cyrillic, generated from uz.json by scripts/gen-oz.mjs

export const LANGS = ['uz', 'oz', 'ru', 'en'] as const;
/** hreflang / Intl locale of each site language. */
export const LOCALE: Record<string, string> = { uz: 'uz-UZ', oz: 'uz-Cyrl-UZ', ru: 'ru-RU', en: 'en-US' };
export const HREFLANG: Record<string, string> = { uz: 'uz', oz: 'uz-Cyrl', ru: 'ru', en: 'en' };
export type Lang = (typeof LANGS)[number];
export type Dict = Record<string, string>;
const dicts: Record<Lang, Dict> = { ru, uz, oz, en };

export function isLang(x: string): x is Lang {
  return (LANGS as readonly string[]).includes(x);
}
export function getDict(lang: Lang): Dict {
  return dicts[lang];
}
/** Missing keys fall back to Russian, then to the key itself (visible in dev, caught by tests). */
export function translate(dict: Dict, key: string, vars?: Record<string, string | number>): string {
  let s = dict[key] ?? dicts.ru[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, String(v));
  return s;
}
