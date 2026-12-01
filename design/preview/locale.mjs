export const languages = { en: 'English', ru: 'Русский', ar: 'العربية' };
export const languageCodes = { en: 'EN', ru: 'RU', ar: 'AR' };
export const regions = { en: 'en-GB', ru: 'ru-RU', ar: 'ar-u-nu-arab' };

const copy = {
  en: {
    skip: 'Skip to content', cabinet: 'Personal workspace', miniApp: 'Mini App',
    demo: 'Demo', prototype: 'Prototype', synthetic: 'Synthetic data', footnote: 'ParallelVPN · Visual prototype',
    nav: 'Main menu', home: 'Overview', devices: 'Devices', bonuses: 'Bonuses', help: 'Help', profile: 'Profile',
    homeDescription: 'Manage your subscription, traffic and devices in one place.',
    devicesDescription: 'Manage the device registrations in your demo workspace.',
    bonusesDescription: 'Try referrals and promo codes in your demo workspace.',
    helpDescription: 'Find answers about the subscription and device registration.',
    profileDescription: 'Manage the account display, language and appearance.',
    subscription: 'Demo subscription', plan: 'Parallel Plus', validUntil: 'Valid until', addDevice: 'Add device',
    traffic: 'Traffic', usedOf: 'of {total} GB used', leftData: '{value} GB left', usageSnapshot: 'Demo snapshot · {date}',
    registration: 'Registered devices', deviceLimit: 'of {total} slots used', slotsAvailable: 'Free slots: {count}',
    manageDevices: 'Manage devices', deviceList: 'Your devices', deviceKinds: 'Device type', mobile: 'Phone',
    computer: 'Computer', tablet: 'Tablet', registered: 'Registered {date}', remove: 'Remove',
    removeDevice: 'Remove {name}', noDevices: 'No devices registered', noDevicesDescription: 'Add a demo device to see it here.',
    confirmRemove: 'This frees up a device slot in your demo workspace.', capacity: 'All demo slots are in use.',
    added: 'Demo device added.', removed: 'Demo device removed.', cancel: 'Cancel', close: 'Close',
    referralTitle: 'Your invitation link', referralDescription: 'Share a Telegram invitation. This demo link cannot open a bot.',
    referralLink: 'Demo link', copyLink: 'Copy link', shareLink: 'Share', copied: 'Demo link copied.',
    shareCopied: 'Demo link copied. Paste it into the app you want to share it with.',
    copyFailed: 'The link is selected. Use your device’s copy command.',
    promoTitle: 'Promo code', promoDescription: 'Try {code} to preview how a demo bonus is applied.',
    promoLabel: 'Enter demo promo code', apply: 'Apply', promoSuccess: 'Demo bonus applied: +{value} GB.',
    promoInvalid: 'This code is unavailable. Try {code}.', promoUsed: 'This demo code has already been applied.',
    faq: 'Frequently asked questions',
    faqSub: 'What does the subscription show?', answerSub: 'The prototype shows a sample plan, expiry date and traffic allowance from a fixed demo snapshot.',
    faqDevice: 'How do I add a device?', answerDevice: 'Open Devices, choose Add device and select a type. The registration only affects this demo session.',
    faqTraffic: 'When does traffic update?', answerTraffic: 'The dashboard uses a fixed snapshot. Applying the demo promo changes your allowance for this session.',
    faqNetwork: 'Can I connect through this Mini App?', answerNetwork: 'This is an interface preview. It does not open a VPN connection or generate access credentials.',
    account: 'Demo account', accountId: 'Account ID', preferences: 'Preferences',
    language: 'Language', theme: 'Appearance', languageHint: 'Changes the language and reading direction.',
    themeHint: 'Auto follows Telegram or the system appearance.', dark: 'Dark', light: 'Light', auto: 'Auto',
    motion: 'Ambient motion', motionHint: 'Optional abstract animation. System reduced motion takes priority.',
  },
  ru: {
    skip: 'Перейти к содержимому', cabinet: 'Личный кабинет', miniApp: 'Мини-приложение',
    demo: 'Демо', prototype: 'Прототип', synthetic: 'Синтетические данные', footnote: 'ParallelVPN · Визуальный прототип',
    nav: 'Главное меню', home: 'Обзор', devices: 'Устройства', bonuses: 'Бонусы', help: 'Помощь', profile: 'Профиль',
    homeDescription: 'Управляйте подпиской, трафиком и устройствами в одном месте.',
    devicesDescription: 'Управляйте регистрацией устройств в демо-кабинете.',
    bonusesDescription: 'Попробуйте реферальную программу и промокоды в демо-кабинете.',
    helpDescription: 'Ответы на вопросы о подписке, трафике и устройствах.',
    profileDescription: 'Управляйте отображением аккаунта, языком и оформлением.',
    subscription: 'Демо-подписка', plan: 'Parallel Plus', validUntil: 'Действует до', addDevice: 'Добавить устройство',
    traffic: 'Трафик', usedOf: 'из {total} ГБ использовано', leftData: 'Осталось {value} ГБ', usageSnapshot: 'Снимок данных · {date}',
    registration: 'Зарегистрировано', deviceLimit: 'из {total} мест занято', slotsAvailable: 'Свободно мест: {count}',
    manageDevices: 'Управление устройствами', deviceList: 'Ваши устройства', deviceKinds: 'Тип устройства', mobile: 'Телефон',
    computer: 'Компьютер', tablet: 'Планшет', registered: 'Регистрация · {date}', remove: 'Удалить',
    removeDevice: 'Удалить {name}', noDevices: 'Устройств пока нет', noDevicesDescription: 'Добавьте демо-устройство, чтобы увидеть его здесь.',
    confirmRemove: 'В демо-кабинете освободится одно место для устройства.', capacity: 'Все места для демо-устройств заняты.',
    added: 'Демо-устройство добавлено.', removed: 'Демо-устройство удалено.', cancel: 'Отмена', close: 'Закрыть',
    referralTitle: 'Ваша ссылка-приглашение', referralDescription: 'Приглашайте в Telegram. Эта демо-ссылка не открывает бота.',
    referralLink: 'Демо-ссылка', copyLink: 'Копировать ссылку', shareLink: 'Поделиться', copied: 'Демо-ссылка скопирована.',
    shareCopied: 'Демо-ссылка скопирована. Вставьте её в приложение, где хотите ею поделиться.',
    copyFailed: 'Ссылка выделена. Скопируйте её системной командой.',
    promoTitle: 'Промокод', promoDescription: 'Введите {code}, чтобы посмотреть, как начисляется демо-бонус.',
    promoLabel: 'Введите демо-промокод', apply: 'Применить', promoSuccess: 'Демо-бонус начислен: +{value} ГБ.',
    promoInvalid: 'Код недоступен. Попробуйте {code}.', promoUsed: 'Этот демо-код уже применён.',
    faq: 'Частые вопросы',
    faqSub: 'Что показывает подписка?', answerSub: 'В прототипе показаны пример тарифа, дата окончания и лимит трафика из фиксированного снимка данных.',
    faqDevice: 'Как добавить устройство?', answerDevice: 'Откройте «Устройства», нажмите «Добавить устройство» и выберите тип. Регистрация действует только в этой демо-сессии.',
    faqTraffic: 'Когда обновляется трафик?', answerTraffic: 'На экране показан фиксированный снимок. Демо-промокод увеличит лимит на время этой сессии.',
    faqNetwork: 'Можно ли подключиться через мини-приложение?', answerNetwork: 'Это прототип интерфейса. Он не подключается к VPN и не выдаёт данные доступа.',
    account: 'Демо-аккаунт', accountId: 'ID аккаунта', preferences: 'Настройки',
    language: 'Язык', theme: 'Оформление', languageHint: 'Меняет язык и направление чтения.',
    themeHint: 'В режиме «Авто» используется тема Telegram или системы.', dark: 'Тёмная', light: 'Светлая', auto: 'Авто',
    motion: 'Анимация фона', motionHint: 'Абстрактная анимация. Системное ограничение движения имеет приоритет.',
  },
  ar: {
    skip: 'تخطّ إلى المحتوى', cabinet: 'المساحة الشخصية', miniApp: 'التطبيق المصغّر',
    demo: 'عرض تجريبي', prototype: 'نموذج أولي', synthetic: 'بيانات اصطناعية', footnote: 'ParallelVPN · نموذج مرئي',
    nav: 'القائمة الرئيسية', home: 'نظرة عامة', devices: 'الأجهزة', bonuses: 'المكافآت', help: 'المساعدة', profile: 'الملف الشخصي',
    homeDescription: 'أدِر اشتراكك واستخدام البيانات وأجهزتك في مكان واحد.',
    devicesDescription: 'أدِر الأجهزة المسجلة في مساحتك التجريبية.',
    bonusesDescription: 'شارك رابط دعوتك أو جرّب رمزًا ترويجيًا في مساحتك التجريبية.',
    helpDescription: 'اعثر على إجابات حول الاشتراك وتسجيل الأجهزة.',
    profileDescription: 'أدِر عرض حسابك واللغة والمظهر.',
    subscription: 'اشتراك تجريبي', plan: 'Parallel Plus', validUntil: 'صالح حتى', addDevice: 'إضافة جهاز',
    traffic: 'استخدام البيانات', usedOf: 'مستخدم من أصل {total} غ.ب.', leftData: 'المتبقي {value} غ.ب.', usageSnapshot: 'لقطة تجريبية · {date}',
    registration: 'الأجهزة المسجلة', deviceLimit: 'مستخدم من أصل {total} أماكن', slotsAvailable: 'الأماكن المتاحة: {count}',
    manageDevices: 'إدارة الأجهزة', deviceList: 'أجهزتك', deviceKinds: 'نوع الجهاز', mobile: 'هاتف',
    computer: 'حاسوب', tablet: 'جهاز لوحي', registered: 'تاريخ التسجيل · {date}', remove: 'إزالة',
    removeDevice: 'إزالة {name}', noDevices: 'لا توجد أجهزة مسجلة', noDevicesDescription: 'أضف جهازًا تجريبيًا ليظهر هنا.',
    confirmRemove: 'سيؤدي هذا إلى إتاحة مكان لجهاز في مساحتك التجريبية.', capacity: 'جميع أماكن الأجهزة التجريبية مشغولة.',
    added: 'تمت إضافة الجهاز التجريبي.', removed: 'تمت إزالة الجهاز التجريبي.', cancel: 'إلغاء', close: 'إغلاق',
    referralTitle: 'رابط دعوتك', referralDescription: 'شارك دعوة عبر Telegram. هذا الرابط التجريبي لا يفتح بوتًا.',
    referralLink: 'رابط تجريبي', copyLink: 'نسخ الرابط', shareLink: 'مشاركة', copied: 'تم نسخ الرابط التجريبي.',
    shareCopied: 'تم نسخ الرابط التجريبي. الصقه في التطبيق الذي تريد المشاركة من خلاله.',
    copyFailed: 'تم تحديد الرابط. استخدم أمر النسخ على جهازك.',
    promoTitle: 'رمز ترويجي', promoDescription: 'جرّب {code} لترى طريقة تطبيق المكافأة التجريبية.',
    promoLabel: 'أدخل الرمز الترويجي التجريبي', apply: 'تطبيق', promoSuccess: 'تم تطبيق المكافأة التجريبية: +{value} غ.ب.',
    promoInvalid: 'هذا الرمز غير متاح. جرّب {code}.', promoUsed: 'لقد استخدمت هذا الرمز التجريبي بالفعل.',
    faq: 'الأسئلة الشائعة',
    faqSub: 'ماذا يعرض الاشتراك؟', answerSub: 'يعرض النموذج باقة نموذجية وتاريخ انتهاء وحدًا لاستخدام البيانات من لقطة تجريبية ثابتة.',
    faqDevice: 'كيف أضيف جهازًا؟', answerDevice: 'افتح الأجهزة، واختر إضافة جهاز، ثم حدّد النوع. يقتصر التسجيل على هذه الجلسة التجريبية.',
    faqTraffic: 'متى يتم تحديث استخدام البيانات؟', answerTraffic: 'تعرض اللوحة لقطة ثابتة. يغيّر الرمز الترويجي الحد المسموح به خلال هذه الجلسة.',
    faqNetwork: 'هل يمكن الاتصال عبر التطبيق المصغّر؟', answerNetwork: 'هذا نموذج للواجهة. لا يفتح اتصال VPN ولا يصدر بيانات اعتماد.',
    account: 'حساب تجريبي', accountId: 'معرّف الحساب', preferences: 'التفضيلات',
    language: 'اللغة', theme: 'المظهر', languageHint: 'يغيّر اللغة واتجاه القراءة.',
    themeHint: 'يتبع الوضع التلقائي مظهر Telegram أو النظام.', dark: 'داكن', light: 'فاتح', auto: 'تلقائي',
    motion: 'حركة الخلفية', motionHint: 'رسوم تجريدية اختيارية. يسري إعداد تقليل الحركة في النظام أولًا.',
  },
};

export function translate(language, key, values = {}) {
  const message = copy[language]?.[key] ?? copy.en[key];
  if (message === undefined) throw new Error(`Unknown message: ${key}`);
  return message.replace(/\{(\w+)\}/g, (_, name) => values[name] ?? '');
}

export function formatDate(language, iso, long = false) {
  return new Intl.DateTimeFormat(regions[language], {
    day: 'numeric', month: long ? 'long' : 'short', year: 'numeric', timeZone: 'UTC',
  }).format(new Date(iso));
}

export function formatNumber(language, amount) {
  return new Intl.NumberFormat(regions[language], { maximumFractionDigits: 1 }).format(amount);
}

export function messageKeys(language) {
  return Object.keys(copy[language]).sort();
}
