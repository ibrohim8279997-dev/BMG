"""The starting basket (decision 2026-11-30). Staff can edit grade/unit/keyword in the admin once real price lists
show how sellers name these products."""
from django.db import migrations

BASKET = [
    # slug, uz, ru, en, category, grade, unit, keyword
    ('cement-m400', 'Sement M400, 50 kg qop', 'Цемент М400, мешок 50 кг', 'Cement M400, 50 kg bag', 'cement', 'M400', 'bag', ''),
    ('brick-red', 'Pishiq g‘isht', 'Кирпич красный', 'Red brick', 'brick', '', 'pcs', ''),
    ('gasblock-600', 'Gazoblok 600×300×200', 'Газоблок 600×300×200', 'Aerated block 600×300×200', 'gasblock', '', 'pcs', ''),
    ('rebar-12', 'Armatura Ø12, tonna', 'Арматура Ø12, тонна', 'Rebar Ø12, tonne', 'rebar', '', 't', '12'),
    ('concrete-m300', 'Beton M300, m³', 'Бетон М300, м³', 'Concrete M300, m³', 'concrete', 'M300', 'm3', ''),
    ('sand', 'Qum, m³', 'Песок, м³', 'Sand, m³', 'sand', '', 'm3', ''),
    ('gravel', 'Shag‘al, m³', 'Щебень, м³', 'Gravel, m³', 'gravel', '', 'm3', ''),
    ('plaster-gypsum', 'Gipsli suvoq, 30 kg', 'Штукатурка гипсовая, 30 кг', 'Gypsum plaster, 30 kg', 'plaster', '', 'bag', ''),
    ('roofing-metal', 'Metallocherepitsa, m²', 'Металлочерепица, м²', 'Metal roof tile, m²', 'roofing', '', 'm2', ''),
]


def add(apps, schema_editor):
    Item = apps.get_model('priceindex', 'IndexItem')
    for pos, (slug, uz, ru, en, cat, grade, unit, kw) in enumerate(BASKET):
        Item.objects.get_or_create(slug=slug, defaults=dict(name_uz=uz, name_ru=ru, name_en=en, category_slug=cat,
                                                           grade=grade, unit=unit, keyword=kw, position=pos))


def remove(apps, schema_editor):
    apps.get_model('priceindex', 'IndexItem').objects.filter(slug__in=[b[0] for b in BASKET]).delete()


class Migration(migrations.Migration):
    dependencies = [('priceindex', '0001_initial')]
    operations = [migrations.RunPython(add, remove)]
