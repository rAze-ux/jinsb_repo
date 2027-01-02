#!/usr/bin/env python3
"""
build.py  -  Fetches all JINSB source repos and merges them into repo.json
Run locally:   python build.py
Run on CI:     python build.py  (GitHub Actions calls this automatically)
"""
import json, urllib.request, os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

# ─── All source repositories (name, repo.json URL, base URL) ──────────────────
SOURCES = [
    ("Mr-P0tat00",    "https://raw.githubusercontent.com/Mr-P0tat00/jinsb-duobar/main/repo.json",
                      "https://raw.githubusercontent.com/Mr-P0tat00/jinsb-duobar/main"),
    ("jond-ie",       "https://jond-ie.github.io/jinsb-repo/repo.json",
                      "https://jond-ie.github.io/jinsb-repo"),
    ("NightVibes33",  "https://raw.githubusercontent.com/NightVibes33/jinsb/main/public/repo.json",
                      "https://raw.githubusercontent.com/NightVibes33/jinsb/main/public"),
    ("xnucade",       "https://xnucade.github.io/springboard-accents/repo.json",
                      "https://xnucade.github.io/springboard-accents"),
    ("mommy",         "https://jinsb.mommy.wiki/repo.json",
                      "https://jinsb.mommy.wiki"),
    ("nexiumdevv",    "https://nexiumdevv.github.io/nexium-repo/repo.json",
                      "https://nexiumdevv.github.io/nexium-repo"),
    ("rAze-island",   "https://raw.githubusercontent.com/rAze-ux/dynamic/main/repo.json",
                      "https://raw.githubusercontent.com/rAze-ux/dynamic/main"),
    ("xandergreer",   "https://raw.githubusercontent.com/xandergreer/jinsb-source/main/repo.json",
                      "https://raw.githubusercontent.com/xandergreer/jinsb-source/main"),
    ("rin.pink",      "https://repo.rin.pink/jinsb/repo.json",
                      "https://repo.rin.pink/jinsb"),
    ("jayybg",        "https://jayybg.github.io/jinsb-cooltweaks/repo.json",
                      "https://jayybg.github.io/jinsb-cooltweaks"),
    ("DamiienL",      "https://raw.githubusercontent.com/DamiienL/YV5B0Repo/main/repo.json",
                      "https://raw.githubusercontent.com/DamiienL/YV5B0Repo/main"),
    ("cla33ic",       "https://raw.githubusercontent.com/cla33ic/jinsb-tweaks/main/public/repo.json",
                      "https://raw.githubusercontent.com/cla33ic/jinsb-tweaks/main/public"),
    ("ezvxxx",        "https://ezvxxx.github.io/jinsb_source/repo.json",
                      "https://ezvxxx.github.io/jinsb_source"),
    ("loberjailed",   "https://loberjailed.github.io/Lober26-Source/stable-en.json",
                      "https://loberjailed.github.io/Lober26-Source"),
    ("Alaaaya",       "https://raw.githubusercontent.com/Alaaaya/jinsb/add-dockmotion/hosted-source-alaa15/repo.json",
                      "https://raw.githubusercontent.com/Alaaaya/jinsb/add-dockmotion/hosted-source-alaa15"),
    ("rAze-Hvrizxn",  "https://raw.githubusercontent.com/rAze-ux/Hvrizxn/main/jinsb_source/public/repo.json",
                      "https://raw.githubusercontent.com/rAze-ux/Hvrizxn/main/jinsb_source/public"),
    ("bernardojsm89", "https://raw.githubusercontent.com/bernardojsm89/jinsb-tweaks/main/repo.json",
                      "https://raw.githubusercontent.com/bernardojsm89/jinsb-tweaks/main"),
    ("Samae",         "https://raw.githubusercontent.com/vclbeanh-hash/Samae-Themes/refs/heads/main/Solo/repo.json",
                      "https://raw.githubusercontent.com/vclbeanh-hash/Samae-Themes/refs/heads/main/Solo"),
    ("adnan120hz",    "https://raw.githubusercontent.com/adnan120hz/jinsb-cc-fix/cc4f0b27231f04886919cad5a9782dac6d816384/public/repo.json",
                      "https://raw.githubusercontent.com/adnan120hz/jinsb-cc-fix/cc4f0b27231f04886919cad5a9782dac6d816384/public"),
    ("daokethinh",    "https://raw.githubusercontent.com/daokethinh-tech/jinsb-thinh/main/repo.json",
                      "https://raw.githubusercontent.com/daokethinh-tech/jinsb-thinh/main"),
    ("Afnas-shan",    "https://raw.githubusercontent.com/Afnas-shan/jinsb-source/main/repo.json",
                      "https://raw.githubusercontent.com/Afnas-shan/jinsb-source/main"),
    ("elixss",        "https://raw.githubusercontent.com/elixss/jinsb-source/main/public/repo.json",
                      "https://raw.githubusercontent.com/elixss/jinsb-source/main/public"),
    ("minhdepzai",    "https://minhdepzai11200-hash.github.io/John-Herry-Repo/repo.json",
                      "https://minhdepzai11200-hash.github.io/John-Herry-Repo"),
    ("LumiRepo",      "https://repo.ya-ebal.mom/repo.json",
                      "https://repo.ya-ebal.mom"),
    ("killed",        "https://jinsb.killed.wtf/repo.json",
                      "https://jinsb.killed.wtf"),
    ("YangJiiii",     "https://dangdi.dev/jinsb/repo.json",
                      "https://dangdi.dev/jinsb"),
    ("Tilcayo",       "https://vityaig1.github.io/VityaRepo/repo/repo.json",
                      "https://vityaig1.github.io/VityaRepo/repo"),
    ("meowfox",       "https://jinsb.meowfox.net/repo.json",
                      "https://jinsb.meowfox.net"),
    ("007over",       "https://raw.githubusercontent.com/007over/jinsb-zh/main/repo.json",
                      "https://raw.githubusercontent.com/007over/jinsb-zh/main"),
    ("Cyanide-terminus", "https://raw.githubusercontent.com/kolbicz/Cyanide-terminus/main/repo.json",
                      "https://raw.githubusercontent.com/kolbicz/Cyanide-terminus/main"),
    ("Jamie",         "https://raw.githubusercontent.com/jamie950315/jinsb-tweaks/main/repo.json",
                      "https://raw.githubusercontent.com/jamie950315/jinsb-tweaks/main"),
    ("QQ127",         "https://raw.githubusercontent.com/QQ127/jinsb-my-source/main/repo.json",
                      "https://raw.githubusercontent.com/QQ127/jinsb-my-source/main"),
    ("ChatHeads",     "https://thuanh8631-max.github.io/ChatHeads/repo.json",
                      "https://thuanh8631-max.github.io/ChatHeads"),
    ("Strezzy",       "https://raw.githubusercontent.com/Strezzy/jinsb-tweaks/main/repo.json",
                      "https://raw.githubusercontent.com/Strezzy/jinsb-tweaks/main"),
    ("Romashka",      "https://romashkatea.github.io/jinsb-tweaks/repo.json",
                      "https://romashkatea.github.io/jinsb-tweaks"),
    ("TrollSpeed",    "https://arsh3344.github.io/TrollSpeed-Jinsb-Source/repo.json",
                      "https://arsh3344.github.io/TrollSpeed-Jinsb-Source"),
    ("Leguan",        "https://jinsb-plugins.leguandev.com/repo.json",
                      "https://jinsb-plugins.leguandev.com"),
    ("8DCool",        "https://8dcool.github.io/jinsb/repo.json",
                      "https://8dcool.github.io/jinsb"),
    ("isaaczipperstein", "https://isaaczipperstein.com/jinsb/repo.json",
                      "https://isaaczipperstein.com/jinsb"),
    ("nguyenls3005",  "https://raw.githubusercontent.com/nguyenls3005-cell/repo/main/repo.json",
                      "https://raw.githubusercontent.com/nguyenls3005-cell/repo/main"),
    ("elixss-CameraClick", "https://raw.githubusercontent.com/elixss/CameraClick/main/repo.json",
                      "https://raw.githubusercontent.com/elixss/CameraClick/main"),
    ("aaboba979",     "https://raw.githubusercontent.com/aaboba979/jinsb-mod-repo/main/repo.json",
                      "https://raw.githubusercontent.com/aaboba979/jinsb-mod-repo/main"),
    ("johnherry-en",  "https://steep-resonance-72c7.johnherry.workers.dev/repo-en.json",
                      "https://steep-resonance-72c7.johnherry.workers.dev"),
]

# ─── English descriptions mirror ──────────────────────────────────────────────
# The aggregate repo-en.json carries Vietnamese descriptions, but the
# per-package files it links to (packages/<id>-<version>-en.json) carry real
# English ones. We fetch those once, cache them in en_desc.json and only
# re-fetch a package when its version changes.
EN_MIRROR = "https://steep-resonance-72c7.johnherry.workers.dev"
EN_MIRROR_REPO = f"{EN_MIRROR}/repo-en.json"
DESC_CACHE_FILE = "en_desc.json"
DESC_FETCH_WORKERS = 16

# ─── Section normalisation ────────────────────────────────────────────────────
SECTION_MAP = {
    "Ứng dụng": "Apps", "Ung dung": "Apps",
    "Thanh trạng thái": "Status Bar",
    "Màn hình chính": "Home Screen",
    "Cask 3": "Cask 3 (Apps)",
    "Màn hình khoá": "Lock Screen",
    "Hệ thống": "System",
    "Giao diện": "Themes / UI",
    "Cử chỉ": "Gestures",
    "Trung tâm điều khiển": "Control Center",
    "Giải trí": "Entertainment",
    "Quyền riêng tư": "Privacy",
    "Trình chuyển ứng dụng": "App Switcher",
    "Écran d'accueil · Home Screen": "Home Screen",
    "Barre d'accueil · Home bar": "Home Bar",
    "Écran verrouillé · Lock Screen": "Lock Screen",
    "Barre d'état · Status bar": "Status Bar",
    "Multitâche · Multitasking": "Multitasking",
    "Status bar": "Status Bar",
    "06 应用增强 · 微信": "Apps",
    "SpringBoard": "System",
    "iPhone Duo": "Status Bar",
    "Browser": "Utilities",
    "Fun": "Entertainment",
    "Cửa sổ nổi": "Multitasking",
    "🎉 Bonne année 2027 🎉": "Entertainment",
    " 🎉 Bonne année 2027 🎉": "Entertainment",
}

CAT_ORDER = [
    "Apps", "Cask 3 (Apps)", "Dynamic Island", "Status Bar",
    "Home Screen", "Lock Screen", "Dock", "Control Center",
    "Gestures", "Multitasking", "App Switcher", "Themes / UI",
    "Privacy", "Entertainment", "Home Bar", "System",
    "Notifications", "Utilities", "Buttons", "Clock",
    "Camera Control", "App Library", "Island",
]

RU_SECTION = {
    "Apps": "приложений", "Cask 3 (Apps)": "приложений",
    "Status Bar": "статус-бара", "Home Screen": "рабочего стола",
    "Lock Screen": "экрана блокировки", "Dock": "Dock",
    "System": "системы", "Dynamic Island": "Dynamic Island",
    "Control Center": "Пункта управления", "Gestures": "жестов",
    "Multitasking": "многозадачности", "App Switcher": "переключателя",
    "Themes / UI": "тем и интерфейса", "Entertainment": "развлечений",
    "Utilities": "утилит", "Notifications": "уведомлений",
    "Privacy": "конфиденциальности", "Buttons": "кнопок",
    "Camera Control": "управления камерой", "Clock": "часов",
    "App Library": "библиотеки приложений", "Island": "Island",
    "Home Bar": "полоски Home Bar",
}

ZH_SECTION = {
    "Apps": "应用", "Cask 3 (Apps)": "应用",
    "Status Bar": "状态栏", "Home Screen": "主屏幕",
    "Lock Screen": "锁屏", "Dock": "程序坞",
    "System": "系统", "Dynamic Island": "灵动岛",
    "Control Center": "控制中心", "Gestures": "手势",
    "Multitasking": "多任务", "App Switcher": "应用切换器",
    "Themes / UI": "主题与界面", "Entertainment": "娱乐",
    "Utilities": "工具", "Notifications": "通知",
    "Privacy": "隐私", "Buttons": "按键",
    "Camera Control": "相机控制", "Clock": "时钟",
    "App Library": "App 资源库", "Island": "灵动岛",
    "Home Bar": "主屏幕横条",
}

# ─── Manual trilingual translations for key packages (EN / RU / ZH) ───────────
T = {
    "com.mrp0tat00.cask3.discord":   ("120 Hz Core Animation scrolling in Discord (9 styles).", "120 Гц прокрутка Core Animation в Discord (9 стилей).", "Discord 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.facebook":  ("120 Hz Core Animation scrolling in Facebook (9 styles).", "120 Гц прокрутка Core Animation в Facebook (9 стилей).", "Facebook 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.instagram": ("120 Hz Core Animation scrolling in Instagram (9 styles).", "120 Гц прокрутка Core Animation в Instagram (9 стилей).", "Instagram 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.reddit":    ("120 Hz Core Animation scrolling in Reddit (9 styles).", "120 Гц прокрутка Core Animation в Reddit (9 стилей).", "Reddit 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.spotify":   ("120 Hz Core Animation scrolling in Spotify (9 styles).", "120 Гц прокрутка Core Animation в Spotify (9 стилей).", "Spotify 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.telegram":  ("120 Hz Core Animation scrolling in Telegram (9 styles).", "120 Гц прокрутка Core Animation в Telegram (9 стилей).", "Telegram 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.tiktok":    ("120 Hz Core Animation scrolling in TikTok (9 styles).", "120 Гц прокрутка Core Animation в TikTok (9 стилей).", "TikTok 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.whatsapp":  ("120 Hz Core Animation scrolling in WhatsApp (9 styles).", "120 Гц прокрутка Core Animation в WhatsApp (9 стилей).", "WhatsApp 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.x":         ("120 Hz Core Animation scrolling in X/Twitter (9 styles).", "120 Гц прокрутка Core Animation в X/Twitter (9 стилей).", "X/Twitter 120Hz 滚动动画（9 种样式）。"),
    "com.mrp0tat00.cask3.youtube":   ("120 Hz Core Animation scrolling in YouTube (9 styles).", "120 Гц прокрутка Core Animation в YouTube (9 стилей).", "YouTube 120Hz 滚动动画（9 种样式）。"),
    "com.34306.duobar":              ("Two side-by-side rows in the iOS 27 status bar.", "Две строки статус-бара рядом для iOS 27.", "iOS 27 状态栏双行显示。"),
    "com.mrp0tat00.gravitylite":     ("Icons fall, bounce and slide on Home Screen tilt. Port of Gravity.", "Иконки падают, подпрыгивают и скользят при наклоне. Порт Gravity.", "主屏幕图标随倾斜下落、弹跳、滑动（Gravity 移植版）。"),
    "com.mrp0tat00.iconradius":      ("Custom icon corner radius: full circles, sharp squares, or squircle.", "Настраиваемый радиус скругления иконок: круги, квадраты, скруглённые квадраты.", "自定义图标圆角：正圆、方角或超椭圆。"),
    "com.mrp0tat00.latchkey":        ("Customize Face ID padlock on Lock Screen: move, scale, tint, hide.", "Настройка замка Face ID: позиция, размер, цвет, скрытие.", "自定义锁屏 Face ID 锁图标：位置、大小、颜色、隐藏。"),
    "com.mrp0tat00.timemover":       ("Move and scale the Lock Screen clock to any position on screen.", "Перемещайте и масштабируйте часы на экране блокировки куда угодно.", "任意移动并缩放锁屏时钟。"),
    "com.nightvibes33.noisland":     ("Disables Dynamic Island Live Activities on iOS 27 until next respring.", "Отключает Live Activities Dynamic Island на iOS 27 до рестарта.", "在下次重启前禁用 iOS 27 灵动岛实时活动。"),
    "com.nightvibes33.notodayview":  ("Prevents swipe past first Home Screen page into Today View.", "Блокирует переход в Today View свайпом за первую страницу.", "禁止从主屏幕第一页滑动进入今日视图。"),
    "com.local.islandbreath":        ("Dynamic Island shows real-time topographic contour lines.", "Dynamic Island отображает топографические линии рельефа.", "灵动岛显示实时等高线效果。"),
    "com.alaaya.arcdock":            ("Arc-shaped floating Dock bar at the bottom of the screen.", "Дугообразная плавающая панель Dock внизу экрана.", "屏幕底部弧形悬浮程序坞。"),
    "com.alaaya.dockmotion":         ("Gentle dock animation: bob, pulse or wobble. Cleared by respring.", "Мягкая анимация Dock: покачивание, пульсация, дрожание.", "程序坞轻柔动画：浮动、脉动或抖动（重启后失效）。"),
    "com.alaaya.lockclockx":         ("Reposition and restyle Lock Screen clock: font, size, colour, position.", "Перемещение и изменение стиля часов: шрифт, размер, цвет, позиция.", "重新定位并美化锁屏时钟：字体、大小、颜色、位置。"),
    "com.alaaya.floatingnotifs":     ("Floating banner notifications above content instead of from top.", "Плавающие уведомления-баннеры поверх контента.", "悬浮通知横幅，显示在内容之上而非顶部。"),
    "com.alaaya.switcherstyle":      ("Restyle the App Switcher: grid, carousel or compact layout.", "Стиль переключателя: сетка, карусель или компактный вид.", "自定义应用切换器样式：网格、轮播或紧凑布局。"),
    "local.flexclock":               ("Lock screen clock made of images: Anime, Pixel, CRT and Sakura digits.", "Часы из картинок: аниме, пиксельные, CRT и сакура.", "图片锁屏时钟：动漫、像素、CRT 与樱花数字。"),
    "local.glassisland":             ("Dynamic Island as clear Liquid Glass, small and expanded.", "Dynamic Island в виде чистого Liquid Glass.", "灵动岛变为通透液态玻璃（收起与展开）。"),
    "local.gravity":                 ("Icons fall, bounce and follow phone tilt on Home Screen.", "Иконки падают, подпрыгивают и следуют за наклоном.", "主屏幕图标随手机倾斜下落、弹跳并跟随。"),
    "local.iconshapes":              ("App icons as circles, hearts, stars and more, in Dock and App Switcher too.", "Иконки в форме кругов, сердец, звёзд — везде.", "图标变为圆形、爱心、星星等形状（程序坞与切换器同步生效）。"),
    "local.islandglow":              ("Coloured glow around Dynamic Island when it shows an activity.", "Цветное свечение вокруг Dynamic Island при активности.", "灵动岛显示活动时呈现彩色光晕。"),
    "local.lineageqs":               ("Android quick settings replace Control Center: brightness, tiles and more.", "Быстрые настройки Android вместо Пункта управления.", "Android 风格快捷设置替换控制中心：亮度、磁贴等。"),
    "local.snowrain":                ("Falling snow, rain or both on Lock Screen and Home Screen.", "Снег, дождь или оба эффекта на экране блокировки и рабочем столе.", "锁屏与主屏幕飘雪、下雨或两者同时。"),
    "local.ipaddock":                ("SpringBoard's own floating iPad Dock with recent apps and App Library.", "Родной плавающий iPad Dock с недавними приложениями.", "SpringBoard 原生 iPad 悬浮程序坞，含最近应用与 App 资源库。"),
    "reynard-default":               ("BrowserRedirect: opens web links in preferred browser instead of Safari.", "BrowserRedirect: открывает ссылки в предпочтительном браузере.", "BrowserRedirect：使用首选浏览器打开链接，替代 Safari。"),
    "com.yangjiii.island":           ("Notisland: show notifications inside Dynamic Island as compact badges.", "Notisland: уведомления внутри Dynamic Island в виде значков.", "Notisland：在灵动岛内以紧凑徽标显示通知。"),
}


def norm_section(s):
    return SECTION_MAP.get(s, s) if s else "System"


def make_bilingual(pkg, sec):
    """Returns description in three languages: English / Russian / Chinese."""
    pid = pkg.get("id", "")
    orig = pkg.get("description", "")
    if pid in T:
        en, ru, zh = T[pid]
        return f"{en} / {ru} / {zh}"
    ru_sec = RU_SECTION.get(sec, "iOS 27")
    zh_sec = ZH_SECTION.get(sec, "iOS 27")
    # Original description is already English
    if orig and all(ord(c) < 0x0300 for c in orig):
        return f"{orig} / Твик для {ru_sec} на iOS 27. / 适用于 iOS 27 {zh_sec}的插件。"
    # Original is non-English (Vietnamese, Chinese, etc.) - build a readable stub
    name_en = pid.split(".")[-1].replace("-", " ").replace("_", " ").title()
    return (f"{name_en} tweak for {sec} on iOS 27. "
            f"/ Твик {name_en} для {ru_sec} на iOS 27. "
            f"/ 适用于 iOS 27 {zh_sec}的 {name_en} 插件。")


def cat_key(p):
    sec = p.get("section", "System")
    try:
        idx = CAT_ORDER.index(sec)
    except ValueError:
        idx = len(CAT_ORDER)
    return (idx, p.get("name", "").lower())


# ─── English descriptions from the EN mirror ──────────────────────────────────

def _http_get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def _script_dir():
    return os.path.dirname(os.path.abspath(__file__))


def clean_en_desc(desc):
    """Strip the 'By <author> — ' credit and keep the English body."""
    if not desc:
        return None
    d = desc.strip()
    body = d.split("—", 1)[1].strip() if d.lower().startswith("by ") and "—" in d else d
    for ch, rep in (("\u2014", "-"), ("\u2013", "-"), ("\u201c", '"'), ("\u201d", '"'),
                    ("\u2018", "'"), ("\u2019", "'"), ("\u2026", "...")):
        body = body.replace(ch, rep)
    return body if body and all(ord(c) < 0x0300 for c in body) else None


def clean_en_name(name):
    """Extract the English name from the mirror's 'VN\nEN · ZH' format."""
    if not name:
        return None
    n = name.strip()
    if "\n" in n:
        rest = n.split("\n", 1)[1].strip()
        if not rest:
            return None
        part = rest.split("·", 1)[0].strip()
        return part if part and all(ord(c) < 0x0300 for c in part) else None
    # No newline: keep it only if it is already plain English
    return n if n and all(ord(c) < 0x0300 for c in n) else None


def refresh_en_descriptions():
    """Return ({id: English description}, {id: English name}) from the EN mirror.
    Cached in en_desc.json next to build.py; a package is re-fetched when its
    version changes, when it is new, or when the cache entry predates name storage."""
    path = os.path.join(_script_dir(), DESC_CACHE_FILE)
    cache = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                cache = json.load(f)
        except Exception:
            cache = {}
    try:
        mirror = json.loads(_http_get(EN_MIRROR_REPO))
        entries = {p["id"]: p for p in mirror.get("packages", []) if p.get("id")}
    except Exception as e:
        print(f"ERR  EN mirror: {str(e)[:60]}")
        return ({k: v["en"] for k, v in cache.items() if v.get("en")},
                {k: v["name"] for k, v in cache.items() if v.get("name")})

    todo = [(pid, cur) for pid, cur in entries.items()
            if not (pid in cache and cache[pid].get("v") == cur.get("version")
                    and "name" in cache[pid])]

    def job(item):
        pid, cur = item
        f = cur.get("file", "")
        if not f:
            return None
        url = f if f.startswith("http") else f"{EN_MIRROR}/{f}"
        try:
            d = json.loads(_http_get(url))
            return (pid, cur.get("version"),
                    clean_en_desc(d.get("description", "")),
                    clean_en_name(d.get("name", "")))
        except Exception:
            return None

    fetched = 0
    if todo:
        with ThreadPoolExecutor(max_workers=DESC_FETCH_WORKERS) as ex:
            for res in ex.map(job, todo):
                if res is None:
                    continue
                pid, ver, en, name = res
                cache[pid] = {"v": ver, "en": en, "name": name}
                if en:
                    fetched += 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)
    print(f"EN descriptions: {sum(1 for v in cache.values() if v.get('en'))} available, "
          f"EN names: {sum(1 for v in cache.values() if v.get('name'))} "
          f"(fetched {fetched} this run, {len(todo)} checked)")
    return ({k: v["en"] for k, v in cache.items() if v.get("en")},
            {k: v["name"] for k, v in cache.items() if v.get("name")})


def fetch_all():
    all_packages = []
    seen_ids = set()
    for name, url, base_url in SOURCES:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode("utf-8"))
            pkgs = data.get("packages", [])
            new = 0
            for pkg in pkgs:
                pid = pkg.get("id", "")
                if pid and pid not in seen_ids:
                    seen_ids.add(pid)
                    p = dict(pkg)
                    # Make file and icon paths absolute
                    if "file" in p and not p["file"].startswith("http"):
                        p["file"] = f"{base_url}/{p['file']}"
                    if "icon" in p and not p["icon"].startswith("http"):
                        p["icon"] = f"{base_url}/{p['icon']}"
                    all_packages.append(p)
                    new += 1
            print(f"OK  +{new:3d}  {name}")
        except Exception as e:
            print(f"ERR  ---  {name}: {str(e)[:60]}")
    return all_packages


def build(raw_packages, en_desc=None, en_name=None):
    final = []
    for pkg in raw_packages:
        p = dict(pkg)
        pid = p.get("id", "")
        if en_desc and pid in en_desc:
            p["description"] = en_desc[pid]
        if en_name and pid in en_name:
            p["name"] = en_name[pid]
        p["section"] = norm_section(p.get("section", ""))
        p["description"] = make_bilingual(p, p["section"])
        final.append(p)
    final.sort(key=cat_key)
    return final


if __name__ == "__main__":
    print(f"Starting build at {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"Fetching {len(SOURCES)} repositories...")
    raw = fetch_all()
    print(f"\n{len(raw)} unique packages collected.")
    en_desc, en_name = refresh_en_descriptions()
    final = build(raw, en_desc, en_name)
    secs = Counter(p["section"] for p in final)
    result = {
        "name": "Merged JINSB Repo",
        "description": f"{len(final)} unique packages from {len(SOURCES)} repositories • trilingual EN/RU/ZH • sorted by function • updated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "packages": final,
    }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\nSaved: {out}")
    print(f"Total: {len(final)} packages in {len(secs)} categories")
    for s, c in sorted(secs.items(), key=lambda x: -x[1]):
        print(f"  {c:4d}  {s}")
