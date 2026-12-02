"""Copy for the offline navigation screens."""

DEFAULT_LANGUAGE = "ru"
LANGUAGE_NAMES = {"ru": "Русский", "en": "English", "ar": "العربية"}

COPY = {
    "en": {
        "demo": "ParallelVPN · Synthetic demo",
        "home": "Main menu",
        "subscription": "My subscription",
        "status": "Demo status: Active",
        "configure": "Configure subscription",
        "terms": "Choose the subscription term",
        "devices": "Choose the number of devices",
        "summary": "Subscription summary",
        "term": "Term",
        "days": "{value} days",
        "slots": "Devices",
        "price": "Total cost",
        "traffic": "Traffic allowance",
        "unconfigured": "Not configured",
        "loading": "Loading the quote…",
        "quote_failure": "The quote is unavailable. Try again or change your selection.",
        "sample": "Synthetic quote for display testing.",
        "retry": "Retry quote",
        "change_term": "Change term",
        "change_slots": "Change devices",
        "back": "Back",
        "profile": "My profile",
        "profile_text": "Demo account: PV-DEMO\nLanguage: English",
        "interface_language": "Interface language",
        "referral": "Referral program",
        "referral_text": "Sample invitation link",
        "help": "Help",
        "help_text": (
            "Open My subscription to choose a term and see the summary. "
            "Use Back to change your selection."
        ),
        "connection": "Connection status",
        "connection_text": "VPN connection is unavailable in this demo.",
        "stale": "This button has expired. Use the latest menu.",
    },
    "ru": {
        "demo": "ParallelVPN · Демонстрационные данные",
        "home": "Главное меню",
        "subscription": "Моя подписка",
        "status": "Демо-статус: активна",
        "configure": "Настроить подписку",
        "terms": "Выберите срок подписки",
        "devices": "Выберите количество устройств",
        "summary": "Итоги подписки",
        "term": "Срок",
        "days": "{value} дней",
        "slots": "Устройства",
        "price": "Итоговая стоимость",
        "traffic": "Лимит трафика",
        "unconfigured": "Не настроено",
        "loading": "Загружаем расчёт…",
        "quote_failure": "Расчёт недоступен. Повторите запрос или измените выбор.",
        "sample": "Синтетический расчёт для проверки отображения.",
        "retry": "Повторить расчёт",
        "change_term": "Изменить срок",
        "change_slots": "Изменить устройства",
        "back": "Назад",
        "profile": "Мой профиль",
        "profile_text": "Демо-аккаунт: PV-DEMO\nЯзык: русский",
        "interface_language": "Язык интерфейса",
        "referral": "Реферальная программа",
        "referral_text": "Пример ссылки-приглашения",
        "help": "Помощь",
        "help_text": (
            "Откройте «Моя подписка», чтобы выбрать срок и увидеть итоги. "
            "Кнопка «Назад» возвращает к выбору."
        ),
        "connection": "Статус подключения",
        "connection_text": "В деморежиме VPN-подключение недоступно.",
        "stale": "Кнопка устарела. Используйте последнее меню.",
    },
    "ar": {
        "demo": "ParallelVPN · بيانات تجريبية",
        "home": "القائمة الرئيسية",
        "subscription": "اشتراكي",
        "status": "الحالة التجريبية: نشط",
        "configure": "إعداد الاشتراك",
        "terms": "اختر مدة الاشتراك",
        "devices": "اختر عدد الأجهزة",
        "summary": "ملخص الاشتراك",
        "term": "المدة",
        "days": "{value} يومًا",
        "slots": "الأجهزة",
        "price": "التكلفة الإجمالية",
        "traffic": "حد البيانات",
        "unconfigured": "غير مضبوط",
        "loading": "جارٍ تحميل التقدير…",
        "quote_failure": "التقدير غير متاح. حاول مجددًا أو غيّر اختيارك.",
        "sample": "تقدير تجريبي لاختبار العرض.",
        "retry": "إعادة طلب التقدير",
        "change_term": "تغيير المدة",
        "change_slots": "تغيير عدد الأجهزة",
        "back": "رجوع",
        "profile": "ملفي الشخصي",
        "profile_text": "الحساب التجريبي: PV-DEMO\nاللغة: العربية",
        "interface_language": "لغة الواجهة",
        "referral": "برنامج الإحالة",
        "referral_text": "مثال لرابط الدعوة",
        "help": "المساعدة",
        "help_text": "افتح «اشتراكي» لاختيار المدة وعرض الملخص. استخدم «رجوع» لتغيير اختيارك.",
        "connection": "حالة الاتصال",
        "connection_text": "اتصال VPN غير متاح في هذا العرض التجريبي.",
        "stale": "انتهت صلاحية هذا الزر. استخدم أحدث قائمة.",
    },
}

_ARABIC_DIGITS = str.maketrans("0123456789.", "٠١٢٣٤٥٦٧٨٩٫")


def localize_number(value: int | str, language: str) -> str:
    text = str(value)
    return text.translate(_ARABIC_DIGITS) if language == "ar" else text
