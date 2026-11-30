"""Text helpers for an Uzbek/Russian catalog: one search form for Latin and Cyrillic spellings, typo-tolerant folding,
material synonyms, weight/grade extraction from product names, and Uzbek Latin -> Cyrillic for the "oz" locale.

normalize("Цемент М-400, 50 кг") == normalize("sement m400 50kg") == "sement m400 50kg"."""
import re

CYR = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo', 'ж': 'j', 'з': 'z', 'и': 'i', 'й': 'y',
    'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u', 'ф': 'f',
    'х': 'x', 'ц': 's', 'ч': 'ch', 'ш': 'sh', 'щ': 'sh', 'ъ': '', 'ы': 'i', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
    'ў': 'o', 'қ': 'k', 'ғ': 'g', 'ҳ': 'x',
}
# canonical word for the same material across uz / ru / en and common misspellings (all already folded)
SYNONYMS = {
    'sement': ['sement', 'semend', 'cement', 'tsement'],
    'gisht': ['gisht', 'kirpich', 'brick', 'gisht'],
    'gazoblok': ['gazoblok', 'gazablok', 'gazobeton', 'gasblock', 'gasblok', 'aerated', 'penoblok', 'blok'],
    'armatura': ['armatura', 'rebar', 'armatur'],
    'beton': ['beton', 'concrete'],
    'shtukaturka': ['shtukaturka', 'suvok', 'suvoq', 'plaster', 'shpaklyovka', 'shpatlyovka', 'shpaklevka', 'putty'],
    'kraska': ['kraska', 'boyok', 'boyoq', 'paint', 'emal', 'emulsiya'],
    'plitka': ['plitka', 'kafel', 'tile', 'keramogranit', 'kafil'],
    'gipsokarton': ['gipsokarton', 'gkl', 'drywall', 'gipsakarton'],
    'krovlya': ['krovlya', 'tom', 'roofing', 'profnastil', 'metallocherepitsa', 'cherepitsa', 'shifer', 'ondulin'],
    'kum': ['kum', 'pesok', 'sand'],
    'shagal': ['shagal', 'sheben', 'gravel', 'graviy'],
    'gidroizolyatsiya': ['gidroizolyatsiya', 'gidroizolyasiya', 'waterproofing', 'izolyatsiya'],
    'uteplitel': ['uteplitel', 'insulation', 'minvata', 'penoplast', 'penopleks', 'issiklik'],
    'deraza': ['deraza', 'okno', 'window', 'okna'],
    'eshik': ['eshik', 'dver', 'door', 'dveri'],
}
CANON = {w: c for c, ws in SYNONYMS.items() for w in ws}


def to_latin(s):
    s = str(s or '').lower()
    return ''.join(CYR.get(ch, ch) for ch in s)


def fold(s):
    """Lowercase Latin with Uzbek/Russian spelling variants folded together (typo tolerant, not reversible)."""
    s = to_latin(s)
    s = re.sub(r"[ʻʼ‘’`']", '', s)                     # o‘ g‘ apostrophes
    s = s.replace('kh', 'x').replace('ts', 's').replace('zh', 'j').replace('q', 'k').replace('w', 'v')
    s = re.sub(r'(?<![sc])h', 'x', s)                   # h/x are one sound for a typist; keep sh, ch
    s = re.sub(r'c(?!h)', 's', s)                       # cement -> sement; keep ch
    s = re.sub(r'[^a-z0-9.,]+', ' ', s)
    s = re.sub(r'(?<=\d),(?=\d)', '.', s)               # 0,5 -> 0.5
    s = re.sub(r'[.,](?!\d)|(?<!\d)[.,]', ' ', s)
    s = re.sub(r'\b([a-z])\s+(?=\d)', r'\1', s)         # m 400 -> m400 (marks: M400, D500, B25)
    s = re.sub(r'(\d)\s+(kg|mm|sm|m|l|t)\b', r'\1\2', s)  # 50 kg -> 50kg
    s = re.sub(r'(?<!\d)([a-z])\1+', r'\1', s)          # double letters (not units: 12mm)
    return re.sub(r'\s+', ' ', s).strip()


def words(s):
    return [CANON.get(w, w) for w in fold(s).split()]


def normalize(s):
    return ' '.join(words(s))


def search_key(*parts):
    seen, out = set(), []
    for p in parts:
        for w in words(p):
            if w not in seen:
                seen.add(w)
                out.append(w)
    return ' '.join(out)[:500]


def dedupe_key(name):
    """Same product written differently (order, case, script, spacing) -> same key."""
    return ' '.join(sorted(set(words(name))))


WEIGHT = re.compile(r'(\d+(?:[.,]\d+)?)\s*(kg|кг)\b', re.I)
GRADE = re.compile(r'\b([mdbv])(\d{2,3})\b')


def weight_from_name(name):
    m = WEIGHT.search(str(name or '').lower())
    if not m:
        return None
    v = float(m.group(1).replace(',', '.'))
    return v if 0 < v <= 5000 else None


def grade_from_name(name):
    m = GRADE.search(fold(name))
    if not m:
        return ''
    letter = {'v': 'B'}.get(m.group(1), m.group(1).upper())
    return f'{letter}{m.group(2)}'


# ---- Uzbek Latin -> Cyrillic (for the "oz" locale; content written in Latin Uzbek)
_UZ_PAIRS = [("o‘", 'ў'), ("o'", 'ў'), ('oʻ', 'ў'), ('o’', 'ў'), ("g‘", 'ғ'), ("g'", 'ғ'), ('gʻ', 'ғ'), ('g’', 'ғ'),
             ('sh', 'ш'), ('ch', 'ч'), ('yo', 'ё'), ('yu', 'ю'), ('ya', 'я'), ('ye', 'е'), ('ts', 'ц')]
_UZ_ONE = {'a': 'а', 'b': 'б', 'd': 'д', 'e': 'е', 'f': 'ф', 'g': 'г', 'h': 'ҳ', 'i': 'и', 'j': 'ж', 'k': 'к', 'l': 'л',
           'm': 'м', 'n': 'н', 'o': 'о', 'p': 'п', 'q': 'қ', 'r': 'р', 's': 'с', 't': 'т', 'u': 'у', 'v': 'в', 'x': 'х',
           'y': 'й', 'z': 'з', 'ʼ': 'ъ', '’': 'ъ', "'": 'ъ'}


def uz_to_cyrillic(text):
    out, s, i = [], str(text or ''), 0
    while i < len(s):
        if s[i] == '{':                                  # keep {placeholders} as they are
            j = s.find('}', i)
            if j > 0:
                out.append(s[i:j + 1])
                i = j + 1
                continue
        if s.startswith('http', i) or s[i] == '/':      # keep links and paths
            m = re.match(r'\S+', s[i:])
            out.append(m.group(0))
            i += len(m.group(0))
            continue
        low = s[i:i + 2].lower()
        pair = next((c for lat, c in _UZ_PAIRS if low == lat), None)
        if pair:
            out.append(pair.upper() if s[i].isupper() else pair)
            i += 2
            continue
        ch = s[i]
        c = _UZ_ONE.get(ch.lower())
        if c is None:
            out.append(ch)
        else:
            if ch.lower() == 'e' and (i == 0 or not s[i - 1].isalpha()):
                c = 'э'                                  # word-initial e
            out.append(c.upper() if ch.isupper() else c)
        i += 1
    return ''.join(out)
