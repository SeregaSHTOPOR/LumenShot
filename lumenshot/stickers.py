"""High-DPI vector & full-color sticker library for LumenShot (280+ stickers, zero image bloat).

Lazy-imported only when Stickers are used to keep idle memory at 0 MB.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)


@dataclass(frozen=True)
class StickerDef:
    id: str
    category: str
    title: str
    keywords: str
    kind: str  # "stamp" | "comic" | "badge" | "special" | "emoji"
    payload: str  # text, special key, or emoji char
    bg1: str = "#EF4444"
    bg2: str = "#B91C1C"
    fg: str = "#FFFFFF"
    angle: float = 0.0


STICKER_CATEGORIES: List[Tuple[str, str, str]] = [
    ("stamps", "🏷️", "Штампы и Мемы"),
    ("emotions", "😂", "Эмоции"),
    ("gestures", "👍", "Жесты"),
    ("symbols", "✨", "Знаки и Стрелки"),
    ("tech", "💻", "IT и Работа"),
    ("party", "🎉", "Веселье и Награды"),
    ("animals", "🐱", "Животные"),
    ("food", "🍕", "Еда и Напитки"),
    ("nature", "🌈", "Природа и Космос"),
]


def _build_catalog() -> List[StickerDef]:
    items: List[StickerDef] = [
        # --- 42 Custom Vector Stamps, Badges, Comic Bursts & Special Art ---
        StickerDef("stamp_top_secret", "stamps", "TOP SECRET", "секрет secret штамп stamp", "stamp", "TOP SECRET", "#EF4444", "#991B1B", "#FFFFFF", -11.0),
        StickerDef("stamp_approved", "stamps", "APPROVED ✓", "одобрено approved ок ok штамп", "stamp", "APPROVED ✓", "#22C55E", "#15803D", "#FFFFFF", -8.0),
        StickerDef("stamp_rejected", "stamps", "REJECTED ✕", "отклонено rejected нет штамп", "stamp", "REJECTED ✕", "#EF4444", "#B91C1C", "#FFFFFF", 9.0),
        StickerDef("stamp_bug", "stamps", "BUG!", "баг bug ошибка error", "badge", "🐞 BUG!", "#F97316", "#DC2626", "#FFFFFF", -5.0),
        StickerDef("stamp_fixed", "stamps", "FIXED ✓", "исправлено fixed готово", "badge", "✓ FIXED", "#10B981", "#047857", "#FFFFFF", -4.0),
        StickerDef("stamp_important", "stamps", "ВАЖНО!", "важно important внимание", "badge", "ВАЖНО!", "#EF4444", "#BE123C", "#FFFFFF", -3.0),
        StickerDef("stamp_new", "stamps", "NEW ★", "новое new новинка", "badge", "★ NEW", "#3B82F6", "#4F46E5", "#FFFFFF", -6.0),
        StickerDef("stamp_hot", "stamps", "HOT 🔥", "горячо hot топ огонь", "badge", "🔥 HOT", "#F97316", "#E11D48", "#FFFFFF", -5.0),
        StickerDef("stamp_wip", "stamps", "WIP", "в работе wip стройка", "stamp", "⚠ WIP", "#FACC15", "#CA8A04", "#0F172A", -4.0),
        StickerDef("stamp_todo", "stamps", "TO-DO", "сделать todo задача", "badge", "TO-DO", "#8B5CF6", "#6D28D9", "#FFFFFF", 0.0),
        StickerDef("stamp_done", "stamps", "DONE ✓", "готово done выполнено", "badge", "DONE ✓", "#22C55E", "#16A34A", "#FFFFFF", 0.0),
        StickerDef("stamp_tip", "stamps", "TIP 💡", "совет tip подсказка", "badge", "💡 TIP", "#06B6D4", "#0284C7", "#FFFFFF", 0.0),
        StickerDef("stamp_warning", "stamps", "WARNING!", "внимание warning опасность", "stamp", "⚠ WARNING", "#F59E0B", "#B45309", "#FFFFFF", 0.0),
        StickerDef("stamp_censored", "stamps", "CENSORED", "цензура censored скрыто", "stamp", "CENSORED", "#111827", "#000000", "#EF4444", -6.0),
        StickerDef("stamp_18plus", "stamps", "18+", "18+ взрослые ограничение", "badge", "18+", "#DC2626", "#7F1D1D", "#FFFFFF", 0.0),
        StickerDef("stamp_vip", "stamps", "VIP ♛", "vip вип премиум золото", "badge", "♛ VIP", "#F59E0B", "#B45309", "#FFFBEB", -4.0),
        StickerDef("stamp_pro", "stamps", "PRO", "pro про профи", "badge", "PRO", "#6366F1", "#9333EA", "#FFFFFF", 0.0),
        StickerDef("stamp_beta", "stamps", "BETA", "beta бета тест", "badge", "BETA", "#14B8A6", "#0F766E", "#FFFFFF", 0.0),
        StickerDef("stamp_free", "stamps", "FREE", "бесплатно free халява", "badge", "FREE", "#22C55E", "#059669", "#FFFFFF", -6.0),
        StickerDef("stamp_sale", "stamps", "SALE %", "скидка sale распродажа", "badge", "SALE %", "#EC4899", "#BE123C", "#FFFFFF", -8.0),
        StickerDef("stamp_100", "stamps", "100%", "100 сотка сто процентов", "badge", "100%", "#EF4444", "#EA580C", "#FFFFFF", -6.0),
        StickerDef("stamp_look", "stamps", "СМОТРИ!", "смотри сюда look внимание", "badge", "👀 СМОТРИ!", "#F59E0B", "#EA580C", "#FFFFFF", -3.0),
        StickerDef("stamp_click", "stamps", "CLICK ME", "нажми клик click кнопка", "badge", "CLICK ME", "#2563EB", "#1D4ED8", "#FFFFFF", 0.0),
        StickerDef("stamp_help", "stamps", "HELP!", "помогите help помощь sos", "badge", "HELP!", "#EF4444", "#DC2626", "#FFFFFF", -5.0),
        StickerDef("stamp_ok", "stamps", "OK!", "ок ok хорошо", "badge", "OK!", "#22C55E", "#15803D", "#FFFFFF", -4.0),
        StickerDef("stamp_nope", "stamps", "NOPE", "нет nope отказ", "badge", "NOPE", "#EF4444", "#991B1B", "#FFFFFF", 6.0),
        StickerDef("stamp_yes", "stamps", "YES!", "да yes отлично", "badge", "YES!", "#10B981", "#059669", "#FFFFFF", -5.0),
        StickerDef("stamp_soon", "stamps", "SOON...", "скоро soon ждите", "badge", "SOON...", "#7C3AED", "#4C1D95", "#FFFFFF", 0.0),
        StickerDef("comic_boom", "stamps", "BOOM!", "бум boom взрыв комикс", "comic", "BOOM!", "#FACC15", "#EF4444", "#FFFFFF", -8.0),
        StickerDef("comic_pow", "stamps", "POW!", "пау pow удар комикс", "comic", "POW!", "#38BDF8", "#2563EB", "#FEF08A", 7.0),
        StickerDef("comic_wow", "stamps", "WOW!", "вау wow ого комикс", "comic", "WOW!", "#F472B6", "#9333EA", "#FFFFFF", -6.0),
        StickerDef("comic_omg", "stamps", "OMG!", "омг omg боже комикс", "comic", "OMG!", "#FB923C", "#E11D48", "#FFFFFF", 5.0),
        StickerDef("comic_wtf", "stamps", "WTF?!", "втф wtf что комикс", "comic", "WTF?!", "#EF4444", "#111827", "#FACC15", -5.0),
        StickerDef("comic_lol", "stamps", "LOL!", "лол lol смех комикс", "comic", "LOL!", "#84CC16", "#16A34A", "#FFFFFF", -6.0),
        StickerDef("comic_nice", "stamps", "NICE!", "найс nice круто супер", "comic", "NICE!", "#2DD4BF", "#0284C7", "#FFFFFF", -4.0),
        StickerDef("comic_fail", "stamps", "FAIL!", "фейл fail провал", "comic", "FAIL!", "#F43F5E", "#881337", "#FFFFFF", 8.0),
        StickerDef("comic_sus", "stamps", "SUS", "сас sus подозрительно", "comic", "SUS", "#EF4444", "#7F1D1D", "#FFFFFF", -4.0),
        StickerDef("comic_stonks", "stamps", "STONKS ↗", "стонкс stonks рост график", "badge", "STONKS ↗", "#10B981", "#0284C7", "#FFFFFF", -3.0),
        StickerDef("vec_glasses", "stamps", "Очки 8-bit", "очки deal with it пиксельные мемы glasses", "special", "glasses"),
        StickerDef("vec_crown", "stamps", "Корона", "корона crown король vip золото", "special", "crown"),
        StickerDef("vec_ribbon", "stamps", "TOP #1", "топ 1 лента награда top ribbon", "special", "ribbon"),
        StickerDef("vec_censor_bar", "stamps", "Полоска цензуры", "цензура полоска глаза censor bar black", "special", "censor_bar"),
    ]

    emoji_packs: Dict[str, List[Tuple[str, str, str]]] = {
        "emotions": [
            ("😀", "Улыбка", "улыбка радость smile happy"),
            ("😂", "Смех до слёз", "смех лол хаха laugh lol"),
            ("🤣", "Катаюсь со смеху", "ржу рофл rofl"),
            ("😉", "Подмигивание", "подмигивание wink"),
            ("😍", "Влюблён", "любовь сердечки love heart"),
            ("🥰", "Умиление", "мило сердечки cute love"),
            ("😎", "Крутой", "крутой очки cool sunglasses"),
            ("🤩", "Восторг", "звёзды восторг star wow"),
            ("🥳", "Праздник", "вечеринка праздник party"),
            ("🤔", "Думаю", "думаю вопрос think hmm"),
            ("🤨", "Подозрение", "подозрение бровь sus"),
            ("😐", "Покерфейс", "покерфейс нейтрально meh"),
            ("🙄", "Закатил глаза", "глаза скучно eyeroll"),
            ("😏", "Ухмылка", "ухмылка хитрый smirk"),
            ("😮", "Удивление", "ого удивление wow surprised"),
            ("😱", "Шок", "шок ужас крик omg scream"),
            ("🤯", "Взрыв мозга", "мозг взрыв mindblown"),
            ("😳", "Смущение", "смущён краснею blush"),
            ("🥺", "Умоляю", "милый прошу please cute"),
            ("😢", "Грусть", "грусть слеза sad cry"),
            ("😭", "Рыдаю", "плачу рыдаю cry sob"),
            ("😤", "Фыркаю", "злюсь пар angry"),
            ("😡", "Злость", "злость гнев красный mad angry"),
            ("🤬", "Ругаюсь", "мат цензура злой swear"),
            ("😈", "Чёртик", "дьявол хитрый devil"),
            ("🤡", "Клоун", "клоун мем clown"),
            ("💩", "Какашка", "какашка шутка poop"),
            ("👻", "Призрак", "призрак бу ghost"),
            ("💀", "Череп", "череп смерть мем skull dead"),
            ("👽", "Инопланетянин", "пришелец нло alien"),
            ("🤖", "Робот", "робот ии бот robot ai"),
            ("😴", "Сплю", "сон сплю zzz sleep"),
            ("🤢", "Тошнит", "фу тошнит sick"),
            ("🤮", "Рвота", "фу жесть vomit"),
            ("🤧", "Чихаю", "болею чих sneeze"),
            ("😇", "Ангел", "ангел нимб добрый angel"),
        ],
        "gestures": [
            ("👍", "Лайк", "лайк класс да thumbs up like ok"),
            ("👎", "Дизлайк", "дизлайк нет плохо thumbs down"),
            ("👏", "Аплодисменты", "хлопаю браво clap bravo"),
            ("🙌", "Ура", "руки вверх ура hooray"),
            ("🤝", "Рукопожатие", "сделка договор handshake"),
            ("🙏", "Спасибо", "пожалуйста спасибо pray thanks"),
            ("✌️", "Победа", "мир победа peace victory"),
            ("🤞", "Удачи", "пальцы удача luck fingers"),
            ("🤟", "Рок", "рок круто love rock"),
            ("🤘", "Коза", "рок металл metal rock"),
            ("👌", "Окей", "ок идеально ok perfect"),
            ("🤌", "Идеально", "шеф повар идеально chef"),
            ("👈", "Указатель влево", "влево стрелка палец left point"),
            ("👉", "Указатель вправо", "вправо стрелка палец right point"),
            ("👆", "Указатель вверх", "вверх палец up point"),
            ("👇", "Указатель вниз", "вниз палец down point"),
            ("☝️", "Внимание!", "внимание идея один finger up"),
            ("✋", "Стоп", "стоп рука привет stop hand"),
            ("👋", "Привет", "привет пока машу wave hi bye"),
            ("💪", "Сила", "сила мышцы мощь strong muscle"),
            ("✍️", "Пишу", "пишу заметка write pen"),
            ("🫶", "Сердце руками", "сердце любовь heart hands"),
            ("👀", "Глаза", "смотри глаза палю eyes look"),
            ("🧠", "Мозг", "ум мозг идея brain smart"),
            ("🤦", "Фейспалм", "фейспалм рукалицо facepalm"),
            ("🤷", "Не знаю", "пожимаю плечами shrug idk"),
            ("🙋", "Поднятая рука", "я вопрос рука raise hand"),
            ("🕵️", "Детектив", "поиск детектив сыщик detective"),
            ("🥷", "Ниндзя", "ниндзя скрытно ninja"),
            ("🦸", "Супергерой", "герой супер hero"),
        ],
        "symbols": [
            ("✅", "Зелёная галочка", "галочка да ок check yes ok"),
            ("❌", "Красный крест", "крест нет ошибка cross no error"),
            ("❗", "Восклицание", "важно внимание восклицание exclamation"),
            ("❓", "Вопрос", "вопрос что question"),
            ("‼️", "Двойное восклицание", "очень важно срочно urgent"),
            ("⁉️", "Вопрос и восклицание", "что вообще wtf"),
            ("⚠️", "Предупреждение", "внимание опасно warning"),
            ("🚫", "Запрещено", "запрет стоп нет stop ban"),
            ("⛔", "Кирпич", "входа нет стоп no entry"),
            ("🛑", "Знак Стоп", "стоп красный stop"),
            ("🔴", "Красный круг", "красный точка круг red dot"),
            ("🟠", "Оранжевый круг", "оранжевый круг orange"),
            ("🟡", "Жёлтый круг", "жёлтый круг yellow"),
            ("🟢", "Зелёный круг", "зелёный онлайн круг green"),
            ("🔵", "Синий круг", "синий круг blue"),
            ("🟣", "Фиолетовый круг", "фиолетовый круг purple"),
            ("➡️", "Стрелка вправо", "стрелка вправо arrow right"),
            ("⬅️", "Стрелка влево", "стрелка влево arrow left"),
            ("⬆️", "Стрелка вверх", "стрелка вверх arrow up"),
            ("⬇️", "Стрелка вниз", "стрелка вниз arrow down"),
            ("↗️", "Стрелка вверх-вправо", "рост стрелка arrow up right"),
            ("🔄", "Обновить", "обновить цикл refresh sync"),
            ("🔥", "Огонь", "огонь топ круто fire hot lit"),
            ("⚡", "Молния", "молния быстро энергия lightning fast"),
            ("✨", "Искры", "магия блёстки искры sparkles magic"),
            ("💥", "Взрыв", "взрыв бах boom explosion"),
            ("💯", "100 баллов", "сто 100 отлично hundred"),
            ("❤️", "Красное сердце", "сердце любовь лайк heart love"),
            ("💔", "Разбитое сердце", "разбитое сердце боль broken heart"),
            ("⭐", "Звезда", "звезда избранное star favorite"),
            ("🌟", "Сияющая звезда", "звезда сияние glow star"),
            ("🎯", "Мишень", "цель точно мишень target bullseye"),
            ("🚩", "Красный флаг", "редфлаг флаг red flag"),
            ("🏁", "Финиш", "финиш гонка finish"),
            ("💬", "Облачко чата", "сообщение чат комментарий chat"),
            ("💭", "Мысль", "мысль облако thought"),
        ],
        "tech": [
            ("💻", "Ноутбук", "ноутбук комп код laptop pc"),
            ("🖥️", "Монитор", "комп экран монитор desktop monitor"),
            ("⌨️", "Клавиатура", "клавиатура клавиши keyboard"),
            ("🖱️", "Мышь", "мышка клик mouse"),
            ("📱", "Смартфон", "телефон мобильный phone mobile"),
            ("🐞", "Жук / Баг", "баг ошибка жук bug"),
            ("🐛", "Гусеница / Баг", "баг дебаг bug"),
            ("🔧", "Гаечный ключ", "фикс настройка ремонт wrench fix"),
            ("🔨", "Молоток", "сборка молоток hammer build"),
            ("⚙️", "Шестерёнка", "настройки механизм gear settings"),
            ("🔒", "Замок закрыт", "защита секрет замок lock security"),
            ("🔓", "Замок открыт", "открыто разблокировано unlock"),
            ("🔑", "Ключ", "ключ доступ пароль key access"),
            ("🛡️", "Щит", "защита безопасность антивирус shield"),
            ("🔍", "Лупа", "поиск лупа проверить search zoom"),
            ("📌", "Кнопка-гвоздик", "закрепить пин pin"),
            ("📎", "Скрепка", "файл вложение скрепка attach clip"),
            ("📁", "Папка", "папка файлы folder"),
            ("📄", "Документ", "файл документ текст file doc"),
            ("📝", "Заметка", "запись редактировать note edit"),
            ("📋", "Буфер обмена", "буфер список clipboard"),
            ("📊", "График", "статистика аналитика chart stats"),
            ("📈", "Рост", "график вверх рост stonks up"),
            ("📉", "Падение", "график вниз падение down"),
            ("💡", "Идея", "идея лампочка совет idea bulb"),
            ("🚀", "Ракета", "запуск релиз космос rocket launch"),
            ("🔔", "Колокольчик", "уведомление звонок bell notify"),
            ("⏰", "Будильник", "время дедлайн таймер alarm time"),
            ("📅", "Календарь", "дата календарь план calendar"),
            ("💾", "Дискета", "сохранить дискета save floppy"),
        ],
        "party": [
            ("🎉", "Хлопушка", "праздник ура поздравляю party tada"),
            ("🎊", "Конфетти", "праздник конфетти confetti"),
            ("🎈", "Шарик", "шарик праздник balloon"),
            ("🎁", "Подарок", "подарок сюрприз gift present"),
            ("🏆", "Кубок", "победа чемпион кубок trophy win"),
            ("🥇", "1 место", "золото первое место gold medal"),
            ("🥈", "2 место", "серебро второе место silver"),
            ("🥉", "3 место", "бронза третье место bronze"),
            ("👑", "Корона", "король корона лучший crown king"),
            ("💎", "Бриллиант", "алмаз круто дорого diamond gem"),
            ("💰", "Мешок денег", "деньги бабки profit money"),
            ("💸", "Летящие деньги", "траты деньги cash fly"),
            ("🪙", "Монета", "монета золото coin"),
            ("💳", "Карта", "оплата карта card pay"),
            ("🎮", "Геймпад", "игры гейминг джойстик game"),
            ("🕹️", "Джойстик", "ретро аркада игра joystick"),
            ("🎲", "Кубик", "рандом удача кости dice"),
            ("🎵", "Нота", "музыка звук песня music"),
            ("🎧", "Наушники", "наушники аудио музыка headphones"),
            ("🎬", "Хлопушка кино", "видео запись кино video movie"),
            ("📷", "Камера", "фото скриншот камера camera photo"),
            ("🎨", "Палитра", "дизайн цвет рисовать art palette"),
            ("💣", "Бомба", "бомба взрыв бах bomb"),
            ("🧨", "Петарда", "взрыв динамит firecracker"),
            ("🔮", "Магический шар", "магия прогноз шар magic crystal"),
            ("🧲", "Магнит", "магнит притяжение magnet"),
            ("💊", "Таблетка", "таблетка фикс pill"),
            ("🧪", "Колба", "тест эксперимент lab test"),
            ("🧬", "ДНК", "код днк наука dna"),
            ("🚩", "Флажок", "метка флаг flag"),
        ],
        "animals": [
            ("🐱", "Котик", "кот кошка котик cat"),
            ("😺", "Улыбчивый кот", "кот улыбка cat smile"),
            ("😹", "Смеющийся кот", "кот смех cat laugh"),
            ("😻", "Влюблённый кот", "кот любовь cat love"),
            ("🙀", "Кот в шоке", "кот шок cat omg"),
            ("🐶", "Собачка", "пёс собака dog"),
            ("🦊", "Лиса", "лиса хитрая fox"),
            ("🐺", "Волк", "волк ауф wolf"),
            ("🐻", "Медведь", "медведь мишка bear"),
            ("🐼", "Панда", "панда милый panda"),
            ("🐨", "Коала", "коала koala"),
            ("🐯", "Тигр", "тигр tiger"),
            ("🦁", "Лев", "лев царь lion"),
            ("🐸", "Лягушка", "лягушка пепе мем frog pepe"),
            ("🐵", "Обезьянка", "обезьяна monkey"),
            ("🙈", "Не вижу зла", "обезьяна глаза стесняюсь see no evil"),
            ("🙉", "Не слышу", "обезьяна уши hear no evil"),
            ("🙊", "Молчу", "обезьяна рот секрет speak no evil"),
            ("🐧", "Пингвин", "пингвин линукс penguin linux"),
            ("🦆", "Утка", "утка кря дебаг duck"),
            ("🦉", "Сова", "сова мудрость ночь owl"),
            ("🦅", "Орёл", "орёл свобода eagle"),
            ("🦋", "Бабочка", "бабочка красота butterfly"),
            ("🐝", "Пчела", "пчела работа bee"),
            ("🦄", "Единорог", "единорог магия unicorn"),
            ("🐉", "Дракон", "дракон огонь dragon"),
            ("🦖", "Динозавр", "динозавр рекс dino trex"),
            ("🦈", "Акула", "акула shark"),
            ("🐙", "Осьминог", "осьминог гитхаб octopus"),
            ("🐢", "Черепаха", "черепаха медленно turtle slow"),
        ],
        "food": [
            ("☕", "Кофе", "кофе утро работа coffee"),
            ("🍵", "Чай", "чай зелёный tea"),
            ("🍕", "Пицца", "пицца еда pizza"),
            ("🍔", "Бургер", "бургер фастфуд burger"),
            ("🍟", "Картошка фри", "фри картошка fries"),
            ("🌭", "Хот-дог", "хотдог hotdog"),
            ("🌮", "Тако", "тако taco"),
            ("🍣", "Суши", "суши роллы sushi"),
            ("🍜", "Рамен", "лапша рамен суп ramen"),
            ("🍩", "Пончик", "пончик сладкое donut"),
            ("🍪", "Печенька", "печенье куки cookie"),
            ("🎂", "Торт", "торт день рождения cake"),
            ("🍰", "Пирожное", "торт кусок cake"),
            ("🍦", "Мороженое", "мороженое ice cream"),
            ("🍫", "Шоколад", "шоколад сладкое chocolate"),
            ("🍿", "Попкорн", "попкорн кино драма popcorn"),
            ("🍎", "Яблоко", "яблоко фрукт apple"),
            ("🍓", "Клубника", "клубника ягода strawberry"),
            ("🍉", "Арбуз", "арбуз лето watermelon"),
            ("🥑", "Авокадо", "авокадо avocado"),
            ("🌶️", "Острый перец", "остро перец горячо spicy chili"),
            ("🍺", "Пиво", "пиво пятница beer"),
            ("🍻", "Чокнемся", "пиво тост cheers"),
            ("🥂", "Шампанское", "праздник тост champagne"),
        ],
        "nature": [
            ("☀️", "Солнце", "солнце тепло день sun"),
            ("🌙", "Луна", "луна ночь тёмная тема moon"),
            ("🌈", "Радуга", "радуга цвет rainbow"),
            ("☁️", "Облако", "облако cloud"),
            ("⛈️", "Гроза", "гроза молния дождь storm"),
            ("❄️", "Снежинка", "снег зима холод snow"),
            ("💧", "Капля", "вода капля drop"),
            ("🌊", "Волна", "море волна океан wave"),
            ("🌪️", "Торнадо", "ураган торнадо tornado"),
            ("🌍", "Земля", "планета мир интернет earth world"),
            ("🪐", "Сатурн", "космос планета planet space"),
            ("☄️", "Комета", "комета метеор comet"),
            ("🌌", "Галактика", "космос звёзды galaxy"),
            ("🌸", "Сакура", "цветок сакура весна sakura"),
            ("🌹", "Роза", "роза цветок любовь rose"),
            ("🌻", "Подсолнух", "подсолнух солнце sunflower"),
            ("🍀", "Клевер удачи", "клевер удача clover luck"),
            ("🌵", "Кактус", "кактус пустыня cactus"),
            ("🌴", "Пальма", "пальма отпуск море palm"),
            ("🌲", "Ёлка", "лес дерево ёлка tree"),
            ("🍁", "Кленовый лист", "осень лист leaf"),
            ("🍄", "Гриб", "гриб марио mushroom"),
            ("⛰️", "Горы", "горы природа mountain"),
            ("🌋", "Вулкан", "вулкан огонь volcano"),
        ],
    }

    for cat, entries in emoji_packs.items():
        for i, (char, title, kw) in enumerate(entries):
            items.append(
                StickerDef(
                    id=f"em_{cat}_{i:02d}",
                    category=cat,
                    title=title,
                    keywords=kw,
                    kind="emoji",
                    payload=char,
                )
            )
    return items


STICKER_CATALOG: List[StickerDef] = _build_catalog()
STICKER_BY_ID: Dict[str, StickerDef] = {s.id: s for s in STICKER_CATALOG}


def get_sticker(sticker_id: str) -> Optional[StickerDef]:
    return STICKER_BY_ID.get(sticker_id)


def _draw_comic_starburst(p: QPainter, rect: QRectF, spikes: int = 12) -> QPainterPath:
    cx, cy = rect.center().x(), rect.center().y()
    rx_out = rect.width() * 0.49
    ry_out = rect.height() * 0.49
    rx_in = rx_out * 0.68
    ry_in = ry_out * 0.68
    path = QPainterPath()
    total = spikes * 2
    for i in range(total):
        ang = (i * math.pi / spikes) - math.pi / 2.0
        rx = rx_out if i % 2 == 0 else rx_in
        ry = ry_out if i % 2 == 0 else ry_in
        pt = QPointF(cx + math.cos(ang) * rx, cy + math.sin(ang) * ry)
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    return path


def _draw_special_sticker(p: QPainter, payload: str, rect: QRectF) -> None:
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()

    if payload == "glasses":
        # Iconic 8-bit "Deal With It" pixel sunglasses
        cols, rows = 20, 6
        cw = w / cols
        ch = min(cw, (h * 0.55) / rows)
        ox = x
        oy = y + (h - ch * rows) / 2.0
        grid = [
            "11111111111111111111",
            "11121111111121111111",
            "01112111001112111110",
            "00111210000111211100",
            "00011100000011111000",
            "00000000000000000000",
        ]
        p.setPen(Qt.PenStyle.NoPen)
        for r_idx, row_str in enumerate(grid):
            for c_idx, ch_v in enumerate(row_str):
                if ch_v == "0":
                    continue
                p.setBrush(QColor("#FFFFFF") if ch_v == "2" else QColor("#0B0F19"))
                p.drawRect(QRectF(ox + c_idx * cw, oy + r_idx * ch, cw + 0.4, ch + 0.4))
        return

    if payload == "censor_bar":
        bh = h * 0.38
        bar = QRectF(x + w * 0.03, y + (h - bh) / 2.0, w * 0.94, bh)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 110))
        p.drawRoundedRect(bar.translated(0, max(1.5, bh * 0.08)), 3, 3)
        grad = QLinearGradient(bar.topLeft(), bar.bottomLeft())
        grad.setColorAt(0.0, QColor("#1F2937"))
        grad.setColorAt(0.35, QColor("#09090B"))
        grad.setColorAt(1.0, QColor("#000000"))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor(255, 255, 255, 55), max(1.0, bh * 0.05)))
        p.drawRoundedRect(bar, 3, 3)
        return

    if payload == "crown":
        # Royal gold crown with gems
        path = QPainterPath()
        bx0, bx1 = x + w * 0.14, x + w * 0.86
        by_bot = y + h * 0.80
        by_mid = y + h * 0.56
        by_top = y + h * 0.22
        path.moveTo(bx0, by_bot)
        path.lineTo(x + w * 0.08, y + h * 0.34)
        path.lineTo(x + w * 0.32, by_mid)
        path.lineTo(x + w * 0.50, by_top)
        path.lineTo(x + w * 0.68, by_mid)
        path.lineTo(x + w * 0.92, y + h * 0.34)
        path.lineTo(bx1, by_bot)
        path.closeSubpath()

        g = QLinearGradient(rect.topLeft(), rect.bottomRight())
        g.setColorAt(0.0, QColor("#FEF08A"))
        g.setColorAt(0.5, QColor("#F59E0B"))
        g.setColorAt(1.0, QColor("#B45309"))
        p.setPen(QPen(QColor("#78350F"), max(1.5, w * 0.03), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(g))
        p.drawPath(path)

        # Gems
        p.setPen(QPen(QColor("#FFFBEB"), max(1.0, w * 0.015)))
        r_gem = max(2.2, w * 0.055)
        for gx, gy, col in (
            (x + w * 0.50, y + h * 0.66, "#EF4444"),
            (x + w * 0.28, y + h * 0.68, "#3B82F6"),
            (x + w * 0.72, y + h * 0.68, "#10B981"),
        ):
            p.setBrush(QColor(col))
            p.drawEllipse(QPointF(gx, gy), r_gem, r_gem)
        # Crown tips pearls
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FEF08A"))
        for px, py in ((x + w * 0.08, y + h * 0.33), (x + w * 0.50, by_top), (x + w * 0.92, y + h * 0.33)):
            p.drawEllipse(QPointF(px, py), r_gem * 0.72, r_gem * 0.72)
        return

    if payload == "ribbon":
        # Crimson banner ribbon "TOP #1"
        bh = h * 0.44
        cy = y + h * 0.50
        p.setPen(Qt.PenStyle.NoPen)
        # Left & right tails
        p.setBrush(QColor("#991B1B"))
        left_tail = QPolygonF([
            QPointF(x + w * 0.02, cy - bh * 0.35),
            QPointF(x + w * 0.22, cy - bh * 0.35),
            QPointF(x + w * 0.22, cy + bh * 0.55),
            QPointF(x + w * 0.02, cy + bh * 0.55),
            QPointF(x + w * 0.09, cy + bh * 0.10),
        ])
        right_tail = QPolygonF([
            QPointF(x + w * 0.98, cy - bh * 0.35),
            QPointF(x + w * 0.78, cy - bh * 0.35),
            QPointF(x + w * 0.78, cy + bh * 0.55),
            QPointF(x + w * 0.98, cy + bh * 0.55),
            QPointF(x + w * 0.91, cy + bh * 0.10),
        ])
        p.drawPolygon(left_tail)
        p.drawPolygon(right_tail)

        main_r = QRectF(x + w * 0.14, cy - bh * 0.55, w * 0.72, bh)
        g = QLinearGradient(main_r.topLeft(), main_r.bottomRight())
        g.setColorAt(0.0, QColor("#F43F5E"))
        g.setColorAt(1.0, QColor("#BE123C"))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor("#FDE047"), max(1.2, bh * 0.06)))
        p.drawRoundedRect(main_r, 4, 4)

        f = QFont("Segoe UI", max(7, int(round(bh * 0.44))), QFont.Weight.Black)
        p.setFont(f)
        p.setPen(QColor("#FFFBEB"))
        p.drawText(main_r, Qt.AlignmentFlag.AlignCenter, "TOP #1")


def draw_sticker(painter: QPainter, sticker_id: str, target_rect: QRectF) -> None:
    """Render any sticker cleanly inside target_rect at full vector/HiDPI fidelity."""
    st = STICKER_BY_ID.get(sticker_id)
    if st is None or target_rect.width() < 4 or target_rect.height() < 4:
        return

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    if st.kind == "emoji":
        side = min(target_rect.width(), target_rect.height())
        font_px = max(10, int(round(side * 0.76)))
        font = QFont("Segoe UI Emoji")
        font.setPixelSize(font_px)
        painter.setFont(font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(target_rect, Qt.AlignmentFlag.AlignCenter, st.payload)
        painter.restore()
        return

    cx, cy = target_rect.center().x(), target_rect.center().y()
    if abs(st.angle) > 0.1:
        painter.translate(cx, cy)
        painter.rotate(st.angle)
        painter.translate(-cx, -cy)

    if st.kind == "special":
        _draw_special_sticker(painter, st.payload, target_rect)
        painter.restore()
        return

    w, h = target_rect.width(), target_rect.height()

    if st.kind == "stamp":
        # Rubber ink stamp with double distressed-style crisp border
        bh = min(h * 0.62, w * 0.44)
        box = QRectF(cx - w * 0.46, cy - bh / 2.0, w * 0.92, bh)
        # Soft drop shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 95))
        painter.drawRoundedRect(box.translated(0, max(1.5, bh * 0.07)), 7, 7)

        grad = QLinearGradient(box.topLeft(), box.bottomRight())
        grad.setColorAt(0.0, QColor(st.bg1))
        grad.setColorAt(1.0, QColor(st.bg2))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor("#FFFFFF"), max(1.5, bh * 0.06)))
        painter.drawRoundedRect(box, 7, 7)

        inner = box.adjusted(max(2.5, bh * 0.09), max(2.5, bh * 0.09), -max(2.5, bh * 0.09), -max(2.5, bh * 0.09))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 175), max(1.0, bh * 0.035), Qt.PenStyle.DashLine))
        painter.drawRoundedRect(inner, 4, 4)

        font_px = max(7, int(round(min(bh * 0.42, (w * 0.78) / max(3, len(st.payload)) * 1.45))))
        font = QFont("Segoe UI", -1, QFont.Weight.Black)
        font.setPixelSize(font_px)
        painter.setFont(font)
        painter.setPen(QColor(st.fg))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, st.payload)

    elif st.kind == "badge":
        # Modern glossy rounded pill badge with white sticker contour
        bh = min(h * 0.56, w * 0.46)
        box = QRectF(cx - w * 0.46, cy - bh / 2.0, w * 0.92, bh)
        rad = bh * 0.44

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 100))
        painter.drawRoundedRect(box.translated(0, max(1.5, bh * 0.08)), rad, rad)

        grad = QLinearGradient(box.topLeft(), box.bottomRight())
        grad.setColorAt(0.0, QColor(st.bg1))
        grad.setColorAt(1.0, QColor(st.bg2))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor("#FFFFFF"), max(1.6, bh * 0.07)))
        painter.drawRoundedRect(box, rad, rad)

        # Glossy top crescent
        gloss = QRectF(box.left() + rad * 0.35, box.top() + bh * 0.10, box.width() - rad * 0.70, bh * 0.34)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 55))
        painter.drawRoundedRect(gloss, rad * 0.4, rad * 0.4)

        font_px = max(7, int(round(min(bh * 0.46, (w * 0.76) / max(2, len(st.payload)) * 1.45))))
        font = QFont("Segoe UI", -1, QFont.Weight.Black)
        font.setPixelSize(font_px)
        painter.setFont(font)
        painter.setPen(QColor(0, 0, 0, 110))
        painter.drawText(box.translated(0, 1.0), Qt.AlignmentFlag.AlignCenter, st.payload)
        painter.setPen(QColor(st.fg))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, st.payload)

    elif st.kind == "comic":
        # Pop-art jagged starburst with bold shadow text
        burst = _draw_comic_starburst(painter, target_rect.adjusted(2, 2, -2, -2), spikes=12)
        painter.save()
        painter.translate(0, max(1.5, h * 0.04))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 120))
        painter.drawPath(burst)
        painter.restore()

        grad = QLinearGradient(target_rect.topLeft(), target_rect.bottomRight())
        grad.setColorAt(0.0, QColor(st.bg1))
        grad.setColorAt(1.0, QColor(st.bg2))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor("#FFFFFF"), max(1.8, min(w, h) * 0.04), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(burst)

        font_px = max(7, int(round(min(h * 0.28, (w * 0.62) / max(2, len(st.payload)) * 1.5))))
        font = QFont("Segoe UI", -1, QFont.Weight.Black)
        font.setPixelSize(font_px)
        painter.setFont(font)
        painter.setPen(QColor("#0F172A"))
        painter.drawText(target_rect.translated(1.2, 1.4), Qt.AlignmentFlag.AlignCenter, st.payload)
        painter.setPen(QColor(st.fg))
        painter.drawText(target_rect, Qt.AlignmentFlag.AlignCenter, st.payload)

    painter.restore()


_PREVIEW_CACHE: Dict[Tuple[str, int], QIcon] = {}


def make_sticker_preview_icon(sticker_id: str, size: int = 36) -> QIcon:
    """Create a cached crisp HiDPI preview icon for the Sticker Picker grid."""
    key = (sticker_id, size)
    cached = _PREVIEW_CACHE.get(key)
    if cached is not None:
        return cached

    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    draw_sticker(p, sticker_id, QRectF(1, 1, size - 2, size - 2))
    p.end()
    icon = QIcon(pm)
    _PREVIEW_CACHE[key] = icon
    return icon
