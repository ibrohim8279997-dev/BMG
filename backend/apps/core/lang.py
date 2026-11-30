"""Site languages. "oz" is Uzbek in Cyrillic script: stored content is Latin Uzbek, shown transliterated."""
LANGS = ('uz', 'oz', 'ru', 'en')
HREFLANG = {'uz': 'uz', 'oz': 'uz-Cyrl', 'ru': 'ru', 'en': 'en'}


def clean(v, default='ru'):
    return v if v in LANGS else default


def field(lang):
    """Model field suffix holding this language's text (name_uz serves both Uzbek scripts)."""
    return 'uz' if lang == 'oz' else clean(lang)


def show(text, lang):
    if lang != 'oz' or not text:
        return text
    from apps.catalog.text import uz_to_cyrillic
    return uz_to_cyrillic(text)


def by_lang(d, lang):
    """{'uz','ru','en'} dict -> the text for lang (oz from uz)."""
    if not d:
        return ''
    return show(d.get(field(lang)) or d.get('ru') or '', lang)
