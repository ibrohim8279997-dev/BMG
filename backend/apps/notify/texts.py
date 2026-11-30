"""Message texts in the user's language (uz / ru / en). Placeholders are filled by notify.service."""

T = {
    'seller_new_order': {
        'uz': '🆕 Yangi buyurtma #{n}\n{items}\n📍 {where}\n🗓 {when}\n⏰ {deadline} gacha qabul qiling, aks holda buyurtma '
              'bekor bo‘ladi.',
        'ru': '🆕 Новый заказ #{n}\n{items}\n📍 {where}\n🗓 {when}\n⏰ Примите до {deadline}, иначе заказ отменится.',
        'en': '🆕 New order #{n}\n{items}\n📍 {where}\n🗓 {when}\n⏰ Accept by {deadline}, otherwise the order is cancelled.',
    },
    'client_paid': {
        'uz': '✅ Buyurtma #{n} qabul qilindi. Sotuvchi tasdig‘ini kutyapmiz (odatda 2 soatgacha).',
        'ru': '✅ Заказ #{n} оформлен. Ждём подтверждения продавца (обычно до 2 часов).',
        'en': '✅ Order #{n} placed. Waiting for the seller to confirm (usually within 2 hours).',
    },
    'client_accepted': {
        'uz': '👍 {seller} buyurtma #{n} ni tasdiqladi.',
        'ru': '👍 {seller} подтвердил заказ #{n}.',
        'en': '👍 {seller} confirmed order #{n}.',
    },
    'client_rejected': {
        'uz': '⚠️ {seller} buyurtma #{n} dagi o‘z qismini bajara olmaydi ({reason}). {amount} balansingizga qaytarildi.',
        'ru': '⚠️ {seller} не сможет выполнить свою часть заказа #{n} ({reason}). {amount} возвращено на ваш баланс.',
        'en': '⚠️ {seller} cannot fulfil its part of order #{n} ({reason}). {amount} returned to your balance.',
    },
    'client_shipping': {
        'uz': '🚚 {seller}: buyurtma #{n} yo‘lda.',
        'ru': '🚚 {seller}: заказ #{n} в пути.',
        'en': '🚚 {seller}: order #{n} is on the way.',
    },
    'client_delivered': {
        'uz': '📦 {seller}: buyurtma #{n} yetkazildi. Mollarni qabul qilganingizni saytda tasdiqlang: {url}',
        'ru': '📦 {seller}: заказ #{n} доставлен. Подтвердите получение на сайте: {url}',
        'en': '📦 {seller}: order #{n} delivered. Please confirm receipt on the site: {url}',
    },
    'seller_timeout': {
        'uz': '⌛ Buyurtma #{n} vaqtida tasdiqlanmagani uchun bekor qilindi. Bu reytingingizga ta’sir qiladi.',
        'ru': '⌛ Заказ #{n} отменён: вы не подтвердили его вовремя. Это влияет на ваш рейтинг.',
        'en': '⌛ Order #{n} was cancelled: you did not confirm it in time. This affects your rating.',
    },
    'seller_stale_offers': {
        'uz': '🔔 {count} ta narxingiz {days} kundan beri yangilanmagan. {hide} kun bo‘lganda ular saytdan yashiriladi.\n'
              'Narx va qoldiq o‘zgarmagan bo‘lsa, tugmani bosing. O‘zgargan bo‘lsa: /narxlar',
        'ru': '🔔 {count} ваших цен не обновлялись {days} дн. На {hide}-й день они скроются с сайта.\n'
              'Если цены и остатки не изменились, нажмите кнопку. Если изменились: /prices',
        'en': '🔔 {count} of your prices have not been updated for {days} days. On day {hide} they are hidden.\n'
              'If prices and stock are unchanged, tap the button. If they changed: /prices',
    },
    'prorab_approved': {
        'uz': '🤝 BMG prorab dasturiga qabul qilindingiz! Smeta havolangizdan buyurtma bergan har bir mijoz uchun '
              'yetkazilgan tovarlarning {percent}% bonus olasiz.',
        'ru': '🤝 Вы приняты в программу прорабов BMG! За каждого клиента, заказавшего по вашей ссылке на смету, '
              'вы получаете бонус {percent}% от доставленных товаров.',
        'en': '🤝 You are in the BMG builder programme! For every client who orders from your estimate link you get '
              'a {percent}% bonus on delivered goods.',
    },
    'prorab_order': {
        'uz': '🧱 Mijozingiz havolangiz orqali buyurtma #{n} berdi. Bonus ({percent}%) buyurtma yopilgach hisoblanadi.',
        'ru': '🧱 Ваш клиент оформил заказ #{n} по вашей ссылке. Бонус ({percent}%) начислится после закрытия заказа.',
        'en': '🧱 Your client placed order #{n} from your link. The bonus ({percent}%) is credited after the order closes.',
    },
    'prorab_bonus': {
        'uz': '💰 Buyurtma #{n} uchun {amount} bonus balansingizga tushdi.',
        'ru': '💰 За заказ #{n} на ваш баланс начислено {amount}.',
        'en': '💰 {amount} credited to your balance for order #{n}.',
    },
}

OPS = ('🛵 Kuryer / Курьер BMG: заказ #{n}\n'
       '⬆️ Забрать у: {seller}, {seller_phone}, {seller_address}\n{items}\n'
       '⬇️ Доставить: {where}\n🗓 {when}\n'
       'Продавец подтверждает заказ в боте; после доставки отметьте в админке: Заказы → #{n} → «Курьер доставил».')

BUTTONS = {
    'accept': {'uz': '✅ Qabul qilaman', 'ru': '✅ Принять', 'en': '✅ Accept'},
    'reject_stock': {'uz': '❌ Mol yo‘q', 'ru': '❌ Нет в наличии', 'en': '❌ Out of stock'},
    'reject_delivery': {'uz': '❌ Yetkaza olmayman', 'ru': '❌ Не смогу доставить', 'en': '❌ Cannot deliver'},
    'ship': {'uz': '🚚 Yo‘lga chiqdi', 'ru': '🚚 Отправлен', 'en': '🚚 Shipped'},
    'deliver': {'uz': '📦 Yetkazildi', 'ru': '📦 Доставлен', 'en': '📦 Delivered'},
    'offers_ok': {'uz': '👌 Narxlar o‘zgarmagan', 'ru': '👌 Цены не изменились', 'en': '👌 Prices unchanged'},
}

REASONS = {
    'out_of_stock': {'uz': 'mol qolmagan', 'ru': 'нет в наличии', 'en': 'out of stock'},
    'cannot_deliver': {'uz': 'yetkazib bera olmaydi', 'ru': 'не может доставить', 'en': 'cannot deliver'},
    'timeout': {'uz': 'vaqtida javob bermadi', 'ru': 'не ответил вовремя', 'en': 'did not answer in time'},
    'other': {'uz': 'boshqa sabab', 'ru': 'другая причина', 'en': 'other reason'},
}

SLOTS = {
    'morning': {'uz': 'ertalab 9–12', 'ru': 'утро 9–12', 'en': 'morning 9–12'},
    'day': {'uz': 'kunduzi 12–15', 'ru': 'день 12–15', 'en': 'day 12–15'},
    'evening': {'uz': 'kechqurun 15–19', 'ru': 'вечер 15–19', 'en': 'evening 15–19'},
}

WORDS = {
    'floor': {'uz': 'qavat', 'ru': 'этаж', 'en': 'floor'},
    'unloading': {'uz': 'tushirib berish kerak', 'ru': 'нужна разгрузка', 'en': 'unloading needed'},
    'courier': {'uz': '🛵 Bu buyurtmani BMG kuryeri olib ketadi. Mollarni tayyorlab qo‘ying.',
                'ru': '🛵 Этот заказ заберёт курьер BMG. Подготовьте товар.',
                'en': '🛵 A BMG courier will pick this order up. Please have it ready.'},
    'asap': {'uz': 'imkon qadar tezroq', 'ru': 'как можно скорее', 'en': 'as soon as possible'},
    'map': {'uz': 'xarita', 'ru': 'карта', 'en': 'map'},
}


def lang_of(user):
    from apps.core.lang import clean
    return clean(getattr(user, 'language', '') or 'ru')


def pick(table, key, lang):
    from apps.core.lang import by_lang
    return by_lang(table[key], lang)
