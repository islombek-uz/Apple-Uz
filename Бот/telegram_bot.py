import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = PROJECT_ROOT / "Сайт"
BOT_DIR = PROJECT_ROOT / "Бот"


def load_env_file():
    for candidate in [PROJECT_ROOT / ".env", BOT_DIR / ".env", SITE_DIR / ".env"]:
        if not candidate.exists():
            continue
        for line in candidate.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if value and not os.environ.get(key):
                os.environ[key] = value


load_env_file()

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("BOT_TOKEN", "")
BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}" if BOT_TOKEN else ""
CATALOG_PAGE_SIZE = 5
CATALOG_STATE = {}
LANGUAGE_STATE = {}
CART_STATE = {}


def main_menu_keyboard(chat_id):
    t = BOT_TEXT[bot_lang(chat_id)]
    return {"resize_keyboard": True, "keyboard": [
        [{"text": t["menu_catalog"]}, {"text": t["menu_search"]}],
        [{"text": t["menu_cart"]}, {"text": t["menu_orders"]}],
        [{"text": t["menu_delivery"]}, {"text": t["menu_support"]}],
        [{"text": t["menu_lang"]}],
    ]}


BOT_TEXT = {
    "uz": {
        "language": "Tilni tanlang:", "welcome_registered": "Xush kelibsiz! Siz ro'yxatdan o'tgansiz.",
        "welcome": "Xush kelibsiz, Apple Store botiga!\n\nRo'yxatdan o'tish uchun: Ism|haqiqiy email",
        "help": "Buyruqlar:\n/catalog — katalog\n/language — tilni almashtirish\n/site — sayt",
        "catalog": "Do'kon katalogi", "empty": "Mahsulotlar yo'q.", "not_found": "Mahsulot topilmadi.",
        "previous": "Oldingi", "next": "Keyingi", "all": "Barcha mahsulotlar", "back": "Natijalarga qaytish",
        "invalid_email": "Email noto'g'ri formatda.", "registered": "Siz allaqon ro'yxatdan o'tgansiz.",
        "congratulations": "Tabriklaymiz! Ro'yxatdan o'tdingiz.", "site": "Do'kon sayti",
        "menu_catalog": "📦 Katalog", "menu_search": "🔎 Qidirish", "menu_cart": "🛒 Savat",
        "menu_orders": "📋 Buyurtmalar", "menu_delivery": "🚚 Yetkazib berish", "menu_support": "🆘 Yordam",
        "menu_lang": "🌐 Tilni o‘zgartirish", "search_hint": "Mahsulot nomi yoki narxini yuboring:",
        "cart_empty": "Savat bo‘sh.", "delivery_text": "Yetkazib berish 1–3 ish kuni. Mahsulotga 12 oy kafolat.",
        "support_text": "Menejer: @AppleStoreSupport",
    },
    "ru": {
        "language": "Выберите язык:", "welcome_registered": "С возвращением! Вы уже зарегистрированы.",
        "welcome": "Добро пожаловать в бот Apple Store!\n\nДля регистрации: Имя|реальный email",
        "help": "Команды:\n/catalog — каталог\n/language — сменить язык\n/site — сайт",
        "catalog": "Каталог магазина", "empty": "Товаров пока нет.", "not_found": "Товары не найдены.",
        "previous": "Назад", "next": "Далее", "all": "Все товары", "back": "Вернуться к результатам",
        "invalid_email": "Неверный формат email.", "registered": "Вы уже зарегистрированы.",
        "congratulations": "Поздравляем! Вы зарегистрированы.", "site": "Сайт магазина",
        "menu_catalog": "📦 Каталог", "menu_search": "🔎 Поиск", "menu_cart": "🛒 Корзина",
        "menu_orders": "📋 Заказы", "menu_delivery": "🚚 Доставка", "menu_support": "🆘 Поддержка",
        "menu_lang": "🌐 Сменить язык", "search_hint": "Введите название или цену товара:",
        "cart_empty": "Корзина пуста.", "delivery_text": "Доставка 1–3 рабочих дня. Гарантия на товар 12 месяцев.",
        "support_text": "Менеджер: @AppleStoreSupport",
    },
    "en": {
        "language": "Choose language:", "welcome_registered": "Welcome back! You are already registered.",
        "welcome": "Welcome to the Apple Store bot!\n\nTo register: Name|real email",
        "help": "Commands:\n/catalog — catalog\n/language — change language\n/site — website",
        "catalog": "Store catalog", "empty": "There are no products yet.", "not_found": "No products found.",
        "previous": "Previous", "next": "Next", "all": "All products", "back": "Back to results",
        "invalid_email": "Invalid email format.", "registered": "You are already registered.",
        "congratulations": "Congratulations! You are registered.", "site": "Store website",
        "menu_catalog": "📦 Catalog", "menu_search": "🔎 Search", "menu_cart": "🛒 Cart",
        "menu_orders": "📋 Orders", "menu_delivery": "🚚 Delivery", "menu_support": "🆘 Support",
        "menu_lang": "🌐 Change language", "search_hint": "Enter a product name or price:",
        "cart_empty": "Your cart is empty.", "delivery_text": "Delivery takes 1–3 business days. Products include a 12-month warranty.",
        "support_text": "Manager: @AppleStoreSupport",
    },
    "fr": {
        "language": "Choisissez la langue:", "welcome_registered": "Bienvenue ! Vous êtes déjà inscrit.",
        "welcome": "Bienvenue sur le bot Apple Store !\n\nPour vous inscrire : Nom|email valide",
        "help": "Commandes :\n/catalog — catalogue\n/language — changer de langue\n/site — site web",
        "catalog": "Catalogue", "empty": "Aucun produit pour le moment.", "not_found": "Aucun produit trouvé.",
        "previous": "Précédent", "next": "Suivant", "all": "Tous les produits", "back": "Retour aux résultats",
        "invalid_email": "Format d'e-mail invalide.", "registered": "Vous êtes déjà inscrit.",
        "congratulations": "Félicitations ! Vous êtes inscrit.", "site": "Site du magasin",
        "menu_catalog": "📦 Catalogue", "menu_search": "🔎 Recherche", "menu_cart": "🛒 Panier",
        "menu_orders": "📋 Commandes", "menu_delivery": "🚚 Livraison", "menu_support": "🆘 Aide",
        "menu_lang": "🌐 Changer de langue", "search_hint": "Saisissez un nom ou prix de produit :",
        "cart_empty": "Votre panier est vide.", "delivery_text": "Livraison sous 1 à 3 jours ouvrés. Garantie de 12 mois.",
        "support_text": "Manager : @AppleStoreSupport",
    },
    "es": {
        "language": "Elige el idioma:", "welcome_registered": "¡Bienvenido! Ya estás registrado.",
        "welcome": "¡Bienvenido al bot de Apple Store!\n\nPara registrarte: Nombre|email real",
        "help": "Comandos:\n/catalog — catálogo\n/language — cambiar idioma\n/site — sitio web",
        "catalog": "Catálogo de la tienda", "empty": "Todavía no hay productos.", "not_found": "No se encontraron productos.",
        "previous": "Anterior", "next": "Siguiente", "all": "Todos los productos", "back": "Volver a los resultados",
        "invalid_email": "Formato de email no válido.", "registered": "Ya estás registrado.",
        "congratulations": "¡Felicitaciones! Ya estás registrado.", "site": "Sitio de la tienda",
        "menu_catalog": "📦 Catálogo", "menu_search": "🔎 Buscar", "menu_cart": "🛒 Carrito",
        "menu_orders": "📋 Pedidos", "menu_delivery": "🚚 Entrega", "menu_support": "🆘 Soporte",
        "menu_lang": "🌐 Cambiar idioma", "search_hint": "Introduce el nombre o precio:",
        "cart_empty": "El carrito está vacío.", "delivery_text": "Entrega en 1–3 días laborables. Garantía de 12 meses.",
        "support_text": "Gestor: @AppleStoreSupport",
    },
}


def bot_lang(chat_id):
    return LANGUAGE_STATE.get(chat_id, "uz")


def language_keyboard():
    names = {"uz": "O‘zbekcha", "ru": "Русский", "en": "English", "fr": "Français", "es": "Español"}
    return {"inline_keyboard": [[{"text": name, "callback_data": f"language:{code}"}] for code, name in names.items()]}


def setup_django():
    if str(SITE_DIR) not in sys.path:
        sys.path.insert(0, str(SITE_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()


setup_django()


def profile_has_telegram_fields():
    try:
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute("PRAGMA table_info(store_profile)")
            columns = [row[1] for row in cursor.fetchall()]
            required = {"telegram_chat_id", "telegram_username", "registration_source"}
            return required.issubset(columns)
    except Exception:
        return False


def api_request(method, payload=None):
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Add TELEGRAM_BOT_TOKEN or BOT_TOKEN in .env")

    url = f"{BASE_URL}/{method}"
    data = None
    headers = {}

    if payload is not None:
        payload = payload.copy()
        if isinstance(payload.get("reply_markup"), dict):
            payload["reply_markup"] = json.dumps(payload["reply_markup"], ensure_ascii=False)
        data = urllib.parse.urlencode(payload).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"

    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=40) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not isinstance(result, dict):
        raise RuntimeError(f"Telegram API {method} returned an invalid response")
    if not result.get("ok"):
        error_code = result.get("error_code", "unknown")
        description = result.get("description", "No error description")
        raise RuntimeError(
            f"Telegram API {method} failed ({error_code}): {description}"
        )
    return result


def send_message(chat_id, text, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    return api_request("sendMessage", payload)


def get_updates(offset=None):
    payload = {"timeout": 30}
    if offset is not None:
        payload["offset"] = offset
    return api_request("getUpdates", payload)


def configure_bot_commands():
    commands = [
        {"command": "start", "description": "Asosiy menyu va katalog"},
        {"command": "catalog", "description": "Apple mahsulotlari katalogi"},
        {"command": "search", "description": "Model yoki narx bo‘yicha qidirish"},
        {"command": "cart", "description": "Savatni ko‘rish va buyurtma berish"},
        {"command": "orders", "description": "Buyurtmalar tarixi"},
        {"command": "delivery", "description": "Yetkazib berish va kafolat"},
        {"command": "support", "description": "Yordam va menejer"},
        {"command": "lang", "description": "Tilni o‘zgartirish: UZ/RU/EN/FR/ES"},
    ]
    api_request("setMyCommands", {"commands": json.dumps(commands, ensure_ascii=False)})


def validate_startup():
    bot_info = api_request("getMe").get("result") or {}
    if not bot_info.get("id"):
        raise RuntimeError("Telegram getMe returned no bot identity")

    webhook = api_request("getWebhookInfo").get("result") or {}
    if webhook.get("url"):
        raise RuntimeError(
            "Telegram webhook is active. Disable the webhook before starting this polling bot."
        )

    if not profile_has_telegram_fields():
        raise RuntimeError(
            "The site database is unavailable or missing Telegram profile fields. "
            "Run 'py Сайт/manage.py migrate' before starting the bot."
        )
    return bot_info



def catalog_page(chat_id, query="", page=0, intro=None):
    from django.db.models import Q
    from store.models import Product

    products_query = Product.objects.select_related("category").order_by("-is_featured", "name")
    if query:
        try:
            price_query = int(re.sub(r"[^0-9]", "", query))
        except (TypeError, ValueError):
            price_query = None
        filters = Q(name__icontains=query) | Q(category__name__icontains=query) | Q(tagline__icontains=query)
        if price_query:
            filters |= Q(price=price_query)
        products_query = products_query.filter(filters)

    total = products_query.count()
    total_pages = max(1, (total + CATALOG_PAGE_SIZE - 1) // CATALOG_PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    products = list(
        products_query[page * CATALOG_PAGE_SIZE : (page + 1) * CATALOG_PAGE_SIZE]
    )
    CATALOG_STATE[chat_id] = (query, page)
    if len(CATALOG_STATE) > 1000:
        CATALOG_STATE.pop(next(iter(CATALOG_STATE)))

    if not products:
        t = BOT_TEXT[bot_lang(chat_id)]
        empty_text = t["empty"] if not query else t["not_found"]
        return f"{intro or ''}{empty_text}\n/catalog — {t['catalog'].lower()}".strip(), None

    t = BOT_TEXT[bot_lang(chat_id)]
    title = f"🛍️ <b>{t['catalog']}</b>"
    if query:
        title += f"\nQidiruv: <b>{html.escape(query)}</b>"
    title += f"\nSahifa {page + 1}/{total_pages}. Mahsulotni tanlang:"
    if intro:
        title = f"{html.escape(intro)}\n\n{title}"

    keyboard = [
        [{
            "text": f"{product.name[:30]} · {product.price_display} so'm",
            "callback_data": f"product:{product.pk}",
        }]
        for product in products
    ]
    navigation = []
    t = BOT_TEXT[bot_lang(chat_id)]
    if page > 0:
        navigation.append({"text": f"⬅️ {t['previous']}", "callback_data": f"page:{page - 1}"})
    if page + 1 < total_pages:
        navigation.append({"text": f"{t['next']} ➡️", "callback_data": f"page:{page + 1}"})
    if navigation:
        keyboard.append(navigation)
    if query:
        keyboard.append([{"text": t["all"], "callback_data": "catalog"}])

    return title, {"inline_keyboard": keyboard}


def product_detail(product_id, chat_id=None):
    from store.models import Product

    try:
        product = Product.objects.select_related("category").get(pk=product_id)
    except Product.DoesNotExist:
        lang = bot_lang(chat_id) if chat_id is not None else "uz"
        return BOT_TEXT[lang]["not_found"]

    visual_labels = dict(Product.VISUAL_CHOICES)
    site_url = html.escape(os.environ.get("SITE_URL", "http://127.0.0.1:8000").rstrip("/"), quote=True)
    details = [
        f"<b>{html.escape(product.name)}</b>",
        html.escape(product.tagline),
        f"\n📦 Kategoriya: {html.escape(product.category.name)}",
        f"💵 Narx: {product.price_display} so'm",
        f"🎨 Rang: {html.escape(product.color)}",
        f"Qoplama: {html.escape(product.finish or 'Ko‘rsatilmagan')}",
        f"Turi: {html.escape(visual_labels.get(product.visual, product.visual))}",
        f"Belgi: {html.escape(product.badge or 'Yo‘q')}",
        f"Tanlangan mahsulot: {'Ha' if product.is_featured else 'Yo‘q'}",
    ]
    if product.image_url:
        image_url = html.escape(product.image_url, quote=True)
        details.append(f'🖼️ <a href="{image_url}">Mahsulot rasmini ochish</a>')
    details.append(
        f'🔗 <a href="{site_url}/product/{html.escape(product.slug, quote=True)}/">Saytdagi mahsulot sahifasi</a>'
    )
    return "\n".join(details)


def handle_callback_query(callback_query):
    callback_id = callback_query.get("id")
    message = callback_query.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    message_id = message.get("message_id")
    data = callback_query.get("data", "")
    if callback_id:
        api_request("answerCallbackQuery", {"callback_query_id": callback_id})
    if chat_id is None or message_id is None:
        return

    query, current_page = CATALOG_STATE.get(chat_id, ("", 0))
    if data == "catalog":
        query, current_page = "", 0
        text, keyboard = catalog_page(chat_id, query, current_page)
    elif data.startswith("page:"):
        try:
            current_page = int(data.split(":", 1)[1])
        except ValueError:
            current_page = 0
        text, keyboard = catalog_page(chat_id, query, current_page)
    elif data.startswith("product:"):
        product_id = data.split(":", 1)[1]
        text = product_detail(product_id, chat_id)
        t = BOT_TEXT[bot_lang(chat_id)]
        keyboard = {"inline_keyboard": [
            [{"text": t["menu_cart"], "callback_data": f"cart_add:{product_id}"}],
            [{"text": t["back"], "callback_data": f"page:{current_page}"}],
        ]}
    elif data.startswith("language:"):
        code = data.split(":", 1)[1]
        if code in BOT_TEXT:
            LANGUAGE_STATE[chat_id] = code
        text = BOT_TEXT[bot_lang(chat_id)]["language"]
        keyboard = main_menu_keyboard(chat_id)
    elif data.startswith("cart_add:"):
        product_id = int(data.split(":", 1)[1])
        cart = CART_STATE.setdefault(chat_id, {})
        cart[product_id] = cart.get(product_id, 0) + 1
        text = "✅ " + ("Savatga qo‘shildi." if bot_lang(chat_id) == "uz" else "Added to cart.")
        keyboard = {"inline_keyboard": [[{"text": BOT_TEXT[bot_lang(chat_id)]["menu_cart"], "callback_data": "cart_view"}]]}
    elif data == "cart_view":
        text = format_cart(chat_id)
        keyboard = {"inline_keyboard": [[{"text": BOT_TEXT[bot_lang(chat_id)]["menu_cart"], "callback_data": "cart_view"}]]}
    else:
        return

    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if keyboard is not None:
        payload["reply_markup"] = keyboard
    api_request("editMessageText", payload)


def create_user_from_telegram(chat_id, username, first_name, email=None):
    from django.contrib.auth import get_user_model
    from store.models import Profile, notify_registration_to_admin

    if not profile_has_telegram_fields():
        return None, "База ещё не обновлена. Сначала запустите миграцию в проекте: py manage.py migrate"

    User = get_user_model()
    if email is not None:
        email = email.strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            return None, "Email manzili noto'g'ri formatda. Haqiqiy email manzilingizni kiriting."
        email_domain = email.rsplit("@", 1)[1].lower()
        if email_domain in {"example.com", "example.org", "example.net"}:
            return None, "Bu faqat namuna email. Iltimos, o'zingizning haqiqiy email manzilingizni kiriting."
        if User.objects.filter(email__iexact=email).exists():
            existing = User.objects.filter(email__iexact=email).first()
            profile = Profile.objects.filter(user=existing).first()
            if profile is not None and profile.telegram_chat_id == int(chat_id):
                return existing, "Siz allaqon ro'yxatdan o'tgansiz."
            return None, "Bu email manzili allaqon ro'yxatdan o'tgan."

    existing_profile = Profile.objects.filter(telegram_chat_id=int(chat_id)).first()
    if existing_profile is not None:
        return existing_profile.user, "Siz allaqon ro'yxatdan o'tgansiz."

    normalized = (username or first_name or f"user{chat_id}").strip()
    normalized = re.sub(r"[^a-zA-Z0-9_]+", "", normalized)[:30] or f"user{chat_id}"
    base_username = normalized.lower()

    username_value = base_username
    counter = 1
    while User.objects.filter(username=username_value).exists():
        username_value = f"{base_username}{counter}"
        counter += 1

    safe_email = email or f"{username_value}@telegram.local"
    user, created = User.objects.get_or_create(
        username=username_value,
        defaults={"email": safe_email, "first_name": first_name or "", "is_active": True},
    )

    if email and user.email != email:
        user.email = email
        user.first_name = user.first_name or (first_name or "")
        user.save(update_fields=("email", "first_name"))

    profile = Profile.objects.filter(user=user).first()
    if profile is None:
        profile = Profile.objects.create(user=user)

    profile.telegram_chat_id = int(chat_id)
    profile.telegram_username = username or ""
    profile.registration_source = "bot"
    profile.first_name = profile.first_name or (first_name or "")
    profile.save(update_fields=("telegram_chat_id", "telegram_username", "registration_source", "first_name"))

    if created:
        notify_registration_to_admin(user, source="bot", telegram_data={"chat_id": chat_id, "username": username})

    return user, "ok"


def format_orders(chat_id):
    from store.models import Order, Profile

    t = BOT_TEXT[bot_lang(chat_id)]
    profile = Profile.objects.filter(telegram_chat_id=chat_id).first()
    if profile is None:
        return t["registered"]
    orders = Order.objects.filter(user=profile.user).prefetch_related("items").order_by("-created_at")[:10]
    if not orders:
        labels = {"uz": "Buyurtmalar yo‘q.", "ru": "Заказов нет.", "en": "No orders.", "fr": "Aucune commande.", "es": "No hay pedidos."}
        return labels[bot_lang(chat_id)]

    lines = []
    status_labels = {
        "uz": {"pending":"Kutilmoqda","confirmed":"Tasdiqlangan","shipped":"Yuborildi","completed":"Yakunlandi","cancelled":"Bekor"},
        "ru": {"pending":"Ожидается","confirmed":"Подтвержден","shipped":"Отправлен","completed":"Завершен","cancelled":"Отменен"},
        "en": {"pending":"Pending","confirmed":"Confirmed","shipped":"Shipped","completed":"Completed","cancelled":"Cancelled"},
        "fr": {"pending":"En attente","confirmed":"Confirmée","shipped":"Expédiée","completed":"Terminée","cancelled":"Annulée"},
        "es": {"pending":"Pendiente","confirmed":"Confirmado","shipped":"Enviado","completed":"Completado","cancelled":"Cancelado"},
    }
    lang = bot_lang(chat_id)
    for order in orders:
        status = status_labels[lang].get(order.status, order.status)
        lines.append(f"#{order.pk} — {order.total_display} so'm — {status}")
    return "\n".join(lines)


def format_cart(chat_id):
    t = BOT_TEXT[bot_lang(chat_id)]
    items = CART_STATE.get(chat_id, {})
    if not items:
        site_url = os.environ.get("SITE_URL", "http://127.0.0.1:8000").rstrip("/")
        return f"{t['cart_empty']}\n🌐 {site_url}/cart/"

    from store.models import Product

    lines = ["🛒 <b>" + ("Savat" if bot_lang(chat_id) == "uz" else "Cart") + "</b>"]
    total = 0
    for product_id, quantity in items.items():
        product = Product.objects.filter(pk=product_id).first()
        if product:
            subtotal = product.price * quantity
            total += subtotal
            lines.append(f"• {html.escape(product.name)} × {quantity} — {subtotal:,} so'm")
    lines.append(f"<b>Jami: {total:,} so'm</b>")
    lines.append(f"🌐 {os.environ.get('SITE_URL', 'http://127.0.0.1:8000').rstrip('/')}/cart/")
    return "\n".join(lines)


def handle_message(message):
    chat = message.get("chat", {})
    chat_id = chat.get("id")
    text = (message.get("text") or "").strip()

    if chat_id is None:
        return

    if not text:
        return

    if not profile_has_telegram_fields():
        send_message(
            chat_id,
            "База данных ещё не обновлена. Сначала выполните миграцию в проекте сайта:\n\npy manage.py migrate\n\nПосле этого перезапустите бота.",
        )
        return

    lower = text.lower()
    command = lower.split(maxsplit=1)[0].split("@", 1)[0]
    reply_markup = None
    t = BOT_TEXT[bot_lang(chat_id)]
    if command == "/start":
        from store.models import Profile

        profile = Profile.objects.filter(telegram_chat_id=chat_id).first()
        if profile is not None:
            response, catalog_markup = catalog_page(chat_id, intro=t["welcome_registered"])
            send_message(chat_id, response, catalog_markup)
            send_message(chat_id, t["language"], main_menu_keyboard(chat_id))
            return
        response = t["welcome"]
        reply_markup = main_menu_keyboard(chat_id)
    elif command in {"/language", "/lang"}:
        response = t["language"]
        reply_markup = language_keyboard()
    elif command == "/help":
        response = t["help"]
        reply_markup = main_menu_keyboard(chat_id)
    elif command == "/catalog":
        response, reply_markup = catalog_page(chat_id)
        reply_markup = reply_markup or main_menu_keyboard(chat_id)
    elif command == "/search":
        response = t["search_hint"]
        reply_markup = main_menu_keyboard(chat_id)
    elif command == "/orders":
        response = format_orders(chat_id)
        reply_markup = main_menu_keyboard(chat_id)
    elif command == "/cart":
        response = format_cart(chat_id)
        reply_markup = main_menu_keyboard(chat_id)
    elif command == "/delivery":
        response = t["delivery_text"]
        reply_markup = main_menu_keyboard(chat_id)
    elif command == "/support":
        response = t["support_text"]
        reply_markup = main_menu_keyboard(chat_id)
    elif command == "/site":
        response = f"🌐 {t['site']}: {html.escape(os.environ.get('SITE_URL', 'http://127.0.0.1:8000'))}"
        reply_markup = main_menu_keyboard(chat_id)
    else:
        menu_commands = {
            t["menu_catalog"]: "/catalog",
            t["menu_search"]: "/search",
            t["menu_cart"]: "/cart",
            t["menu_orders"]: "/orders",
            t["menu_delivery"]: "/delivery",
            t["menu_support"]: "/support",
            t["menu_lang"]: "/lang",
        }
        command = menu_commands.get(text, command)
        if command == "/catalog":
            response, reply_markup = catalog_page(chat_id)
        elif command == "/search":
            response = t["search_hint"]
            reply_markup = main_menu_keyboard(chat_id)
        elif command == "/cart":
            response = format_cart(chat_id)
            reply_markup = main_menu_keyboard(chat_id)
        elif command == "/orders":
            response = format_orders(chat_id)
            reply_markup = main_menu_keyboard(chat_id)
        elif command == "/delivery":
            response = t["delivery_text"]
            reply_markup = main_menu_keyboard(chat_id)
        elif command == "/support":
            response = t["support_text"]
            reply_markup = main_menu_keyboard(chat_id)
        elif command == "/lang":
            response = t["language"]
            reply_markup = language_keyboard()
        else:
            if "|" in text:
                parts = [item.strip() for item in text.split("|", 1)]
                if len(parts) == 2 and parts[0] and parts[1]:
                    first_name, email = parts
                    user, status = create_user_from_telegram(chat_id, chat.get("username") or first_name, first_name, email)
                    if status != "ok":
                        send_message(chat_id, status)
                        return
                    if user is None:
                        send_message(chat_id, t["registered"])
                        return
                    response, reply_markup = catalog_page(chat_id, intro=f"{t['congratulations']} {user.first_name or first_name}")
                    send_message(chat_id, response, reply_markup)
                    return
            response, reply_markup = catalog_page(chat_id, query=text)

    send_message(chat_id, response, reply_markup)


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Add TELEGRAM_BOT_TOKEN or BOT_TOKEN in .env")

    bot_info = validate_startup()
    configure_bot_commands()
    print(f"Bot @{bot_info.get('username', 'unknown')} started. Waiting for updates...")
    last_update_id = None

    while True:
        try:
            result = get_updates(last_update_id)
            updates = result.get("result", [])

            for update in updates:
                update_id = update.get("update_id")
                try:
                    callback_query = update.get("callback_query")
                    if callback_query is not None:
                        handle_callback_query(callback_query)
                    else:
                        message = update.get("message")
                        if message is not None:
                            handle_message(message)
                except Exception as exc:
                    print(f"Update {update_id} failed: {exc}")
                finally:
                    if update_id is not None:
                        last_update_id = update_id + 1

        except Exception as exc:
            print(f"Error: {exc}")
            time.sleep(5)


if __name__ == "__main__":
    main()
