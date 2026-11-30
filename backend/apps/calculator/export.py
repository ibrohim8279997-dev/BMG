"""Estimate as a document for a specialist to check: PDF (reportlab) or Word .docx (plain Office Open XML, no extra library).
One table: what, how it was calculated, how much, which product, from which seller, at what price, and the line sum,
then totals and a sign-off block. The figures come from a fresh server-side calculation, never from the browser."""
import io
import os
import zipfile
from datetime import date
from decimal import Decimal
from xml.sax.saxutils import escape

from apps.accounting.exports import _font

LOGO = os.path.join(os.path.dirname(__file__), 'assets', 'logo.png')
LOGO_PX = (1032, 278)

L = {
    'uz': {'title': 'Qurilish materiallari smetasi', 'sub': 'Mutaxassis tekshiruvi uchun', 'date': 'Sana', 'object': 'Obyekt',
           'type': {'apartment': 'Kvartira', 'house': 'Uy', 'complex': 'Turar-joy majmuasi'}, 'city': 'Shahar', 'plan': 'Reja',
           'floors': 'Qavatlar', 'height': 'Qavat balandligi', 'area': 'Umumiy maydon', 'roof': 'Tom', 'rooms': 'Xonalar',
           'bases': 'Hisob asoslari', 'roof_area': 'Tom yuzasi', 'cols': ['№', 'Zona', 'Material', 'Hisob', 'Miqdor', 'Mahsulot', 'Sotuvchi', 'Narx', 'Summa'],
           'zone': {'walls': 'Devorlar', 'floor': 'Pol', 'ceiling': 'Shift', 'roof': 'Tom', 'structure': 'Konstruksiya'},
           'rooms_title': 'Xonalar', 'room_cols': ['№', 'Xona', 'Qavat', 'Uzunlik × en', 'Maydon', 'Devorlar (sof)', 'Shundan kafel'],
           'room_type': {'living': 'Mehmonxona', 'bedroom': 'Yotoqxona', 'kids': 'Bolalar xonasi', 'office': 'Kabinet',
                         'kitchen': 'Oshxona', 'bathroom': 'Vannaxona', 'toilet': 'Hojatxona', 'hall': 'Koridor / dahliz',
                         'dressing': 'Garderob', 'utility': 'Xo‘jalik xonasi', 'storage': 'Ombor', 'garage': 'Garaj'},
           'basement': 'Podval', 'basement_h': 'Podval balandligi',
           'apts_title': 'Kvartiralar', 'apt_cols': ['Turi', 'Maydon', 'Bir qavatda (seksiyada)', 'Jami'], 'studio': 'Studiya',
           'n_rooms': '{n} xonali', 'sections': 'Seksiyalar', 'apartments': 'Kvartiralar soni', 'common': 'Umumiy joylar',
           'generated': 'xonalar kiritilmagan: odatiy reja olindi',
           'basis': {'basement_wall': 'Podval devorlari', 'basement_floor': 'Podval plitasi', 'waterproof': 'Gidroizolyatsiya',
                     'paint': 'Bo‘yaladigan devorlar', 'wall_tile': 'Kafel devorlar', 'strip_m': 'Lenta poydevor', 'slab': 'Orayopmalar',
                     'frame': 'Karkas (qavatlar maydoni)', 'raft': 'Plita poydevor', 'envelope': 'Tashqi devorlar', 'partitions': 'Ichki to‘siqlar', 'finish': 'Pardozlanadigan devorlar',
                     'floor': 'Pol', 'ceiling': 'Shift', 'roof': 'Tom', 'window': 'Derazalar', 'doors_int': 'Ichki eshiklar', 'doors_ext': 'Kirish eshiklari', 'attic': 'Cherdak orayopmasi'},
           'roofs': {'gable': 'ikki qiyali', 'hip': 'to‘rt qiyali', 'mono': 'bir qiyali', 'flat': 'tekis'},
           'no_offer': 'taklif yo‘q', 'goods': 'Tovarlar', 'delivery': 'Yetkazib berish', 'total': 'Jami', 'need': 'kerak',
           'norm': {'standard': 'qurilish normasi', 'staff': 'xodim normasi', 'ai': 'AI normasi (tekshirilmagan)', 'demo': 'demo norma'},
           'sign': 'Tekshirdi (mutaxassis): ____________________   Imzo: ____________   Sana: ____________',
           'note': 'Narxlar — sotuvchilarning hisob vaqtidagi takliflari. Har bir miqdor: asos maydoni × 1 m² uchun norma '
                   '(chiqindi bilan), sotuvchi birligiga yuqoriga yaxlitlangan.'},
    'ru': {'title': 'Смета строительных материалов', 'sub': 'Для проверки специалистом', 'date': 'Дата', 'object': 'Объект',
           'type': {'apartment': 'Квартира', 'house': 'Дом', 'complex': 'Жилой комплекс'}, 'city': 'Город', 'plan': 'План',
           'floors': 'Этажи', 'height': 'Высота этажа', 'area': 'Общая площадь', 'roof': 'Крыша', 'rooms': 'Комнаты',
           'bases': 'Основа расчёта', 'roof_area': 'Площадь кровли', 'cols': ['№', 'Зона', 'Материал', 'Расчёт', 'Кол-во', 'Товар', 'Продавец', 'Цена', 'Сумма'],
           'zone': {'walls': 'Стены', 'floor': 'Пол', 'ceiling': 'Потолок', 'roof': 'Кровля', 'structure': 'Конструкции'},
           'rooms_title': 'Помещения', 'room_cols': ['№', 'Помещение', 'Этаж', 'Длина × ширина', 'Площадь', 'Стены (чистые)', 'Из них плитка'],
           'room_type': {'living': 'Гостиная', 'bedroom': 'Спальня', 'kids': 'Детская', 'office': 'Кабинет',
                         'kitchen': 'Кухня', 'bathroom': 'Ванная', 'toilet': 'Туалет', 'hall': 'Коридор / прихожая',
                         'dressing': 'Гардеробная', 'utility': 'Хозяйственная', 'storage': 'Кладовая', 'garage': 'Гараж'},
           'basement': 'Подвал', 'basement_h': 'Высота подвала',
           'apts_title': 'Квартиры', 'apt_cols': ['Тип', 'Площадь', 'На этаже (в секции)', 'Всего'], 'studio': 'Студия',
           'n_rooms': '{n}-комнатная', 'sections': 'Секции', 'apartments': 'Квартир', 'common': 'Места общего пользования',
           'generated': 'помещения не указаны: взята типовая планировка',
           'basis': {'basement_wall': 'Стены подвала', 'basement_floor': 'Плита подвала', 'waterproof': 'Гидроизоляция',
                     'paint': 'Стены под покраску', 'wall_tile': 'Стены под плитку', 'strip_m': 'Ленточный фундамент', 'slab': 'Перекрытия',
                     'frame': 'Каркас (площадь этажей)', 'raft': 'Фундаментная плита', 'envelope': 'Наружные стены', 'partitions': 'Перегородки', 'finish': 'Стены под отделку',
                     'floor': 'Пол', 'ceiling': 'Потолок', 'roof': 'Кровля', 'window': 'Окна', 'doors_int': 'Межкомнатные двери', 'doors_ext': 'Входные двери', 'attic': 'Чердачное перекрытие'},
           'roofs': {'gable': 'двускатная', 'hip': 'вальмовая', 'mono': 'односкатная', 'flat': 'плоская'},
           'no_offer': 'нет предложения', 'goods': 'Товары', 'delivery': 'Доставка', 'total': 'Итого', 'need': 'нужно',
           'norm': {'standard': 'строительная норма', 'staff': 'норма сотрудника', 'ai': 'норма ИИ (не проверена)', 'demo': 'демо-норма'},
           'sign': 'Проверил (специалист): ____________________   Подпись: ____________   Дата: ____________',
           'note': 'Цены — предложения продавцов на момент расчёта. Каждое количество: площадь основы × норма на 1 м² '
                   '(с отходами), округлено вверх до единицы продавца.'},
    'en': {'title': 'Building materials estimate', 'sub': 'For review by a specialist', 'date': 'Date', 'object': 'Object',
           'type': {'apartment': 'Apartment', 'house': 'House', 'complex': 'Residential complex'}, 'city': 'City', 'plan': 'Plan',
           'floors': 'Floors', 'height': 'Floor height', 'area': 'Total area', 'roof': 'Roof', 'rooms': 'Rooms',
           'bases': 'Calculation basis', 'roof_area': 'Roof area', 'cols': ['#', 'Zone', 'Material', 'Calculation', 'Qty', 'Product', 'Seller', 'Price', 'Sum'],
           'zone': {'walls': 'Walls', 'floor': 'Floor', 'ceiling': 'Ceiling', 'roof': 'Roof', 'structure': 'Structure'},
           'rooms_title': 'Rooms', 'room_cols': ['#', 'Room', 'Floor', 'Length × width', 'Area', 'Walls (net)', 'Of which tiled'],
           'room_type': {'living': 'Living room', 'bedroom': 'Bedroom', 'kids': 'Kids room', 'office': 'Study',
                         'kitchen': 'Kitchen', 'bathroom': 'Bathroom', 'toilet': 'Toilet', 'hall': 'Hall / corridor',
                         'dressing': 'Dressing room', 'utility': 'Utility room', 'storage': 'Storage', 'garage': 'Garage'},
           'basement': 'Basement', 'basement_h': 'Basement height',
           'apts_title': 'Apartments', 'apt_cols': ['Type', 'Area', 'Per floor (per section)', 'Total'], 'studio': 'Studio',
           'n_rooms': '{n}-room', 'sections': 'Sections', 'apartments': 'Apartments', 'common': 'Common areas',
           'generated': 'no rooms given: a typical layout was used',
           'basis': {'basement_wall': 'Basement walls', 'basement_floor': 'Basement slab', 'waterproof': 'Waterproofing',
                     'paint': 'Painted walls', 'wall_tile': 'Tiled walls', 'strip_m': 'Strip foundation', 'slab': 'Floor slabs',
                     'frame': 'Frame (floor area)', 'raft': 'Raft foundation', 'envelope': 'External walls', 'partitions': 'Partitions', 'finish': 'Wall finish',
                     'floor': 'Floor', 'ceiling': 'Ceiling', 'roof': 'Roof', 'window': 'Windows', 'doors_int': 'Interior doors', 'doors_ext': 'Entrance doors', 'attic': 'Attic floor'},
           'roofs': {'gable': 'gable', 'hip': 'hip', 'mono': 'mono-pitch', 'flat': 'flat'},
           'no_offer': 'no offer', 'goods': 'Goods', 'delivery': 'Delivery', 'total': 'Total', 'need': 'needed',
           'norm': {'standard': 'building norm', 'staff': 'staff norm', 'ai': 'AI norm (not verified)', 'demo': 'demo norm'},
           'sign': 'Checked by (specialist): ____________________   Signature: ____________   Date: ____________',
           'note': 'Prices are seller offers at the time of calculation. Each quantity: basis area × norm per 1 m² '
                   '(waste included), rounded up to the seller’s unit.'},
}



def _cyr(v):
    from apps.catalog.text import uz_to_cyrillic
    if isinstance(v, str):
        return uz_to_cyrillic(v)
    if isinstance(v, dict):
        return {k: _cyr(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_cyr(x) for x in v]
    return v


L['oz'] = _cyr(L['uz'])      # Uzbek Cyrillic: the Latin Uzbek labels, transliterated

def money(v):
    return f'{int(Decimal(v).quantize(Decimal("1"))):,}'.replace(',', ' ')


def num(v):
    d = Decimal(str(v))
    s = f'{d:,.2f}'.rstrip('0').rstrip('.')
    return s.replace(',', ' ')


def content(obj, res, lang):
    """Language-ready pieces shared by both formats."""
    t = L.get(lang, L['ru'])
    g = res['geometry']
    info = [
        (t['object'], t['type'].get(obj.type, obj.type)), (t['city'], obj.city),
        (t['plan'], f"{num(g['width'])} × {num(g['length'])} m"), (t['floors'], str(g['floors'])),
        (t['height'], f"{num(g['height'])} m"), (t['area'], f"{num(g['gross_area'])} m²"),
        (t['rooms'], str(g.get('rooms', getattr(obj, 'rooms', ''))) + (f" ({t['generated']})" if g.get('generated') else '')),
    ]
    if g.get('basement'):
        info.append((t['basement_h'], f"{num(g['basement_height'])} m · {num(g['basement_area'])} m²"))
    if g.get('sections'):
        info += [(t['sections'], str(g['sections'])), (t['apartments'], str(g['apartments'])),
                 (t['common'], f"{num(g['common_area'])} m² ({num(g['common_pct'])}%)")]
    if obj.type != 'apartment':
        roof = t['roofs'].get(g['roof_type'], g['roof_type'])
        info.append((t['roof'], roof if g['roof_type'] == 'flat' else '%s, %s°' % (roof, g['roof_pitch'])))
    unit_of = {'strip_m': 'm', 'doors_int': 'pcs', 'doors_ext': 'pcs'}
    bases = [(t['roof_area'] if k == 'roof' else t['basis'][k], f"{num(v)} {unit_of.get(k, 'm²')}")
             for k, v in g['bases'].items() if Decimal(str(v)) > 0 and k not in ('ceiling', 'frame')]
    rows = []
    for i, ln in enumerate(res['lines'], 1):
        b = ln['best']
        name = ln['category_names'].get(lang) or ln['category_names']['ru']
        note = (ln.get('notes') or {}).get(lang) or ln.get('note') or ''
        unit = {'m': 'm', 'pcs': 'pcs'}.get(ln.get('basis_unit'), 'm²')
        calc = f"{t['basis'].get(ln['basis'], ln['basis'])}: {num(ln['basis_area'])} {unit} × {ln['per_m2']} = {num(ln['need'])} {ln['need_unit']}"
        rows.append({
            'n': str(i), 'zone': t['zone'].get(ln['zone'], ln['zone']), 'material': name, 'note': note,
            'calc': calc, 'norm': t['norm'].get(ln['norm_source'], ln['norm_source']),
            'qty': f"{num(ln['qty'])} {ln['unit']}", 'product': b['product'] if b else t['no_offer'],
            'seller': b['seller'] if b else '—', 'price': money(b['unit_price']) if b else '—',
            'sum': money(b['line_total']) if b else '—',
        })
    totals = [(t['goods'], money(res['goods_total'])), (t['delivery'], money(res['delivery_total'])),
              (t['total'], money(res['total']) + ' UZS')]
    return t, info, bases, rows, totals, program_table(t, g)


def program_table(t, g):
    """(title, header, rows): the rooms of a house/flat, or the apartment mix of a JK."""
    if g.get('apartment_types'):
        rows = [[t['studio'] if a['rooms'] == 0 else t['n_rooms'].replace('{n}', str(a['rooms'])), f"{num(a['area'])} m²",
                 str(a['per_floor']), str(a['count'])] for a in g['apartment_types']]
        return t['apts_title'], t['apt_cols'], rows
    rows = [[str(i), t['room_type'].get(r['type'], r['type']), t['basement'] if r['floor'] == 0 else str(r['floor']), f"{num(r['length'])} × {num(r['width'])} m",
             f"{num(r['area'])} m²", f"{num(r['walls'])} m²", f"{num(r['tile'])} m²" if r['tile'] else '—']
            for i, r in enumerate(g.get('room_list') or [], 1)]
    return t['rooms_title'], t['room_cols'], rows


def filename(obj, ext):
    return f'BMG-smeta-{obj.type}-{date.today().isoformat()}.{ext}'


# ---------------------------------------------------------------- PDF
def pdf(obj, res, lang):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_RIGHT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    t, info, bases, rows, totals, prog = content(obj, res, lang)
    font = _font()
    st = lambda size=8, **kw: ParagraphStyle('x', fontName=font, fontSize=size, leading=size * 1.25, **kw)
    P = lambda s, **kw: Paragraph(escape(s), st(**kw))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=28, rightMargin=28, topMargin=24, bottomMargin=28,
                            title=t['title'], author='BMG — Build Market Group')
    w = 150
    head = Table([[Image(LOGO, width=w, height=w * LOGO_PX[1] / LOGO_PX[0]),
                   [P(t['title'], size=16), P(f"{t['sub']} · {t['date']}: {date.today().strftime('%d.%m.%Y')}", size=9,
                                              textColor=colors.HexColor('#555555'))]]], colWidths=[w + 20, None])
    head.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LINEBELOW', (0, 0), (-1, 0), 1.2, colors.HexColor('#1f5fd1'))]))
    story = [head, Spacer(1, 10)]
    kv = info + bases
    half = (len(kv) + 1) // 2
    pairs = [[P(a, textColor=colors.HexColor('#666666')), P(b), P(c, textColor=colors.HexColor('#666666')), P(d)]
             for (a, b), (c, d) in zip(kv[:half], kv[half:] + [('', '')] * (2 * half - len(kv)))]
    it = Table(pairs, colWidths=[110, 250, 130, 250])
    it.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
    story += [it, Spacer(1, 10)]
    if prog[2]:
        pt = Table([[P(c, size=7.5, textColor=colors.white) for c in prog[1]]] + [[P(c) for c in r] for r in prog[2]], repeatRows=1)
        pt.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f5fd1')), ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#c9ced6')),
                                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f6fa')])]))
        story += [P(prog[0], size=11), Spacer(1, 4), pt, Spacer(1, 12)]
    data = [[P(c, size=7.5, textColor=colors.white) for c in t['cols']]]
    for r in rows:
        data.append([P(r['n']), P(r['zone']), [P(r['material']), P(r['note'], size=7, textColor=colors.HexColor('#666666'))],
                     [P(r['calc'], size=7), P(r['norm'], size=6.5, textColor=colors.HexColor('#1f7a3a'))],
                     P(r['qty'], alignment=TA_RIGHT), P(r['product']), P(r['seller']),
                     P(r['price'], alignment=TA_RIGHT), P(r['sum'], alignment=TA_RIGHT)])
    for k, v in totals:
        data.append(['', '', '', '', '', '', P(k, size=9), '', P(v, size=9, alignment=TA_RIGHT)])
    n = len(rows)
    tb = Table(data, colWidths=[26, 50, 118, 170, 62, 118, 92, 60, 90], repeatRows=1)
    tb.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#10141a')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('GRID', (0, 0), (-1, n), 0.4, colors.HexColor('#c9ced6')),
        ('ROWBACKGROUNDS', (0, 1), (-1, n), [colors.white, colors.HexColor('#f4f6fa')]),
        ('SPAN', (6, n + 1), (7, n + 1)), ('SPAN', (6, n + 2), (7, n + 2)), ('SPAN', (6, n + 3), (7, n + 3)),
        ('LINEABOVE', (6, n + 3), (-1, n + 3), 1, colors.HexColor('#1f5fd1')),
    ]))
    story += [tb, Spacer(1, 10), P(t['note'], size=7.5, textColor=colors.HexColor('#555555')),
              P(res['disclaimer'].get(lang, res['disclaimer']['ru']), size=7.5, textColor=colors.HexColor('#555555')),
              Spacer(1, 22), P(t['sign'], size=9)]
    doc.build(story)
    return buf.getvalue()


# ---------------------------------------------------------------- DOCX
def _run(text, size=16, bold=False, color=None):
    col = '<w:color w:val="%s"/>' % color if color else ''
    props = '<w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>%s%s<w:sz w:val="%d"/>' % ('<w:b/>' if bold else '', col, size)
    return f'<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _p(*runs, align=None, after=60):
    jc = f'<w:jc w:val="{align}"/>' if align else ''
    return f'<w:p><w:pPr><w:spacing w:after="{after}"/>{jc}</w:pPr>{"".join(runs)}</w:p>'


def _cell(paras, width, fill=None, span=1):
    shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ''
    gs = f'<w:gridSpan w:val="{span}"/>' if span > 1 else ''
    return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{gs}{shd}</w:tcPr>{"".join(paras) or _p()}</w:tc>'


def _table(rows_xml, widths, borders=True):
    b = ''.join(f'<w:{s} w:val="single" w:sz="4" w:color="C9CED6"/>' for s in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    grid = ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/>{f"<w:tblBorders>{b}</w:tblBorders>" if borders else ""}'
            f'<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar>'
            f'</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(rows_xml)}</w:tbl>')


def _logo(cx_emu, cy_emu):
    return ('<w:p><w:r><w:drawing><wp:inline><wp:extent cx="%d" cy="%d"/><wp:docPr id="1" name="BMG logo"/>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:nvPicPr><pic:cNvPr id="1" name="logo.png"/><pic:cNvPicPr/></pic:nvPicPr>'
            '<pic:blipFill><a:blip r:embed="rLogo"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>') % (cx_emu, cy_emu, cx_emu, cy_emu)


def docx(obj, res, lang):
    t, info, bases, rows, totals, prog = content(obj, res, lang)
    grey, body = '666666', []
    cx = 2_300_000
    body.append(_logo(cx, int(cx * LOGO_PX[1] / LOGO_PX[0])))
    body.append(_p(_run(t['title'], 32, True), after=20))
    body.append(_p(_run(f"{t['sub']} · {t['date']}: {date.today().strftime('%d.%m.%Y')}", 18, color=grey), after=160))
    kv = info + bases
    half = (len(kv) + 1) // 2
    pair = lambda a, b: _cell([_p(_run(a, 16, color=grey))], 2700) + _cell([_p(_run(b, 16, True))], 5100)
    trs = [f'<w:tr>{pair(*l)}{pair(*r)}</w:tr>' for l, r in zip(kv[:half], kv[half:] + [('', '')] * (2 * half - len(kv)))]
    body.append(_table(trs, [2700, 5100, 2700, 5100], borders=False))
    body.append(_p(after=120))
    if prog[2]:
        pw = [15700 // len(prog[1])] * len(prog[1])
        ptr = ['<w:tr><w:trPr><w:tblHeader/></w:trPr>' + ''.join(_cell([_p(_run(c, 15, True, 'FFFFFF'))], w, '1F5FD1') for c, w in zip(prog[1], pw)) + '</w:tr>']
        ptr += ['<w:tr>' + ''.join(_cell([_p(_run(c, 15))], w, 'F4F6FA' if i % 2 else None) for c, w in zip(r, pw)) + '</w:tr>'
                for i, r in enumerate(prog[2])]
        body.append(_p(_run(prog[0], 22, True), after=60))
        body.append(_table(ptr, pw))
        body.append(_p(after=160))
    widths = [450, 1100, 2350, 3350, 1300, 2450, 1850, 1250, 1600]   # 15 700 twips = A4 landscape minus margins
    hdr = '<w:tr><w:trPr><w:tblHeader/></w:trPr>' + ''.join(
        _cell([_p(_run(c, 15, True, 'FFFFFF'))], w, '10141A') for c, w in zip(t['cols'], widths)) + '</w:tr>'
    trs = [hdr]
    for i, r in enumerate(rows):
        fill = 'F4F6FA' if i % 2 else None
        cells = [[_p(_run(r['n'], 15))], [_p(_run(r['zone'], 15))],
                 [_p(_run(r['material'], 15, True)), _p(_run(r['note'], 13, color=grey))],
                 [_p(_run(r['calc'], 14)), _p(_run(r['norm'], 13, color='1F7A3A'))],
                 [_p(_run(r['qty'], 15), align='right')], [_p(_run(r['product'], 15))], [_p(_run(r['seller'], 15))],
                 [_p(_run(r['price'], 15), align='right')], [_p(_run(r['sum'], 15, True), align='right')]]
        trs.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + ''.join(_cell(c, w, fill) for c, w in zip(cells, widths)) + '</w:tr>')
    for k, v in totals:
        trs.append('<w:tr>' + _cell([_p()], sum(widths[:6]), span=6) + _cell([_p(_run(k, 18, True))], widths[6] + widths[7], span=2)
                   + _cell([_p(_run(v, 18, True), align='right')], widths[8]) + '</w:tr>')
    body.append(_table(trs, widths))
    body.append(_p(after=120))
    body.append(_p(_run(t['note'], 15, color=grey)))
    body.append(_p(_run(res['disclaimer'].get(lang, res['disclaimer']['ru']), 15, color=grey), after=400))
    body.append(_p(_run(t['sign'], 18)))
    sect = ('<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
            '<w:pgMar w:top="567" w:right="567" w:bottom="567" w:left="567" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>')
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
           'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
           f'<w:body>{"".join(body)}{sect}</w:body></w:document>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',
                   '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
                   '<Override PartName="/word/document.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels',
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
                   'Target="word/document.xml"/></Relationships>')
        z.writestr('word/_rels/document.xml.rels',
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rLogo" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                   'Target="media/logo.png"/></Relationships>')
        z.writestr('word/document.xml', doc)
        with open(LOGO, 'rb') as f:
            z.writestr('word/media/logo.png', f.read())
    return buf.getvalue()


MIME = {'pdf': 'application/pdf', 'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
