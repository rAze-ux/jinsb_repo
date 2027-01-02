#!/usr/bin/env python3
"""
build.py  -  Fetches all JINSB source repos and merges them into repo.json
Run locally:   python build.py
Run on CI:     python build.py  (GitHub Actions calls this automatically)
"""
import json, urllib.request, os, re, time, hashlib, threading
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from datetime import datetime, timezone


try:
    from deep_translator import GoogleTranslator
except ImportError:  # pip install deep-translator
    GoogleTranslator = None
    print("WARNING: deep-translator not installed, translation is disabled")

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW_BASE = "https://raw.githubusercontent.com/rAze-ux/jinsb_repo/main"
PKG_DIR = os.path.join(ROOT, "packages")                 # translated copies of tweak files
CACHE_FILE = os.path.join(ROOT, "translations_cache.json")  # text -> translation
PKG_CACHE_FILE = os.path.join(ROOT, "packages_cache.json")  # original sha256 -> translated sha256
PREF_TEXT_KEYS = ("title", "label", "placeholder", "footer", "subtitle")  # never options/default!


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


CACHE = _load(CACHE_FILE)
PKG_CACHE = _load(PKG_CACHE_FILE)
_tl = threading.local()  # per-thread count of failed translations

# Google Translate blocks fast clients ("too many requests"), so: one request at a time-ish,
# a pause between requests, and a circuit breaker that stops translating for this run when blocked.
TR_DELAY = float(os.environ.get("TR_DELAY", "1.2"))      # seconds between requests (all threads)
TR_WORKERS = int(os.environ.get("TR_WORKERS", "2"))
TR_PAUSE = float(os.environ.get("TR_PAUSE", "180"))      # pause when Google says "too many requests"
_tr_lock = threading.Lock()
_tr_next = [0.0]
_tr_state = {"streak": 0, "pauses": 0, "off": False}


def _wait_turn():
    with _tr_lock:
        wait = _tr_next[0] - time.time()
        if wait > 0:
            time.sleep(wait)
        _tr_next[0] = time.time() + TR_DELAY


def _backoff():
    with _tr_lock:  # everybody waits while we pause
        if _tr_state["off"] or _tr_state["streak"] < 6:
            return
        _tr_state["pauses"] += 1
        if _tr_state["pauses"] > 3:
            _tr_state["off"] = True
            print("Translator is rate-limited: translation stopped for this run, the next run continues.")
            return
        print(f"Rate limited: pausing {TR_PAUSE:.0f}s ({_tr_state['pauses']}/3)")
        time.sleep(TR_PAUSE)
        _tr_state["streak"] = 0
# Time budget: after it is over, the remaining tweaks are passed through untranslated and the
# next scheduled run continues (everything translated so far is cached). Protects the first,
# long run from being killed by the CI time limit before anything is saved.
DEADLINE = time.time() + float(os.environ.get("BUILD_MINUTES", "100")) * 60


def has_foreign(t):
    """True if text has letters outside ASCII (Vietnamese, Chinese, Spanish accents...)."""
    return any(c.isalpha() and ord(c) > 127 for c in (t or ""))


def has_cjk(t):
    return any("\u4e00" <= c <= "\u9fff" for c in (t or ""))


def has_cyrillic(t):
    return any("\u0400" <= c <= "\u04ff" for c in (t or ""))


def tr(text, target):
    """Translate text to `target` (en / ru / zh-CN). Cached. On failure returns the
    original text, does NOT cache it, and counts the failure so the build retries later."""
    text = (text or "").strip()
    if not text:
        return text
    key = f"{target}|{text}"
    if key in CACHE:
        return CACHE[key]
    if GoogleTranslator is not None and not _tr_state["off"]:
        for attempt in range(2):
            _wait_turn()
            try:
                out = GoogleTranslator(source="auto", target=target).translate(text[:4900]) or text
                CACHE[key] = out
                _tr_state["streak"] = 0
                return out
            except Exception as e:
                _tr_state["streak"] += 1
                if _tr_state["streak"] <= 3:
                    print(f"  translate fail: {str(e)[:70]}")
                _backoff()
                if _tr_state["off"]:
                    break
    _tl.fails = getattr(_tl, "fails", 0) + 1
    return text


def translate_prefs(prefs):
    """Translate only human-readable texts of settings. options/default/key stay untouched,
    because tweak scripts compare them literally."""
    changed = False
    for q in prefs or []:
        if not isinstance(q, dict):
            continue
        for k in PREF_TEXT_KEYS:
            if has_foreign(q.get(k)):
                q[k] = tr(q[k], "en")
                changed = True
    return changed


def localize_file(p, f0):
    """Download the tweak file, translate its settings, save a copy under a new sha256
    into packages/ and point the package at that copy."""
    orig_sha, url = p.get("sha256"), p.get("file")
    if not orig_sha or not url or not url.split("?")[0].endswith(".json"):
        return
    hit = PKG_CACHE.get(orig_sha)
    if hit == orig_sha:
        return  # nothing to translate in this file
    if hit and os.path.exists(os.path.join(PKG_DIR, hit + ".json")):
        p["file"] = f"{RAW_BASE}/packages/{hit}.json"
        p["sha256"] = hit
        return
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print(f"  pkg fail {p.get('id')}: {str(e)[:60]}")
        return  # keep original link
    if not isinstance(d, dict):
        return
    changed = translate_prefs(d.get("prefs"))
    if getattr(_tl, "fails", 0) != f0:
        return  # some translation failed: do not save half-translated file, retry next build
    if not changed:
        PKG_CACHE[orig_sha] = orig_sha
        return
    d["name"], d["description"], d["section"] = p["name"], p["description"], p["section"]
    out = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    new_sha = hashlib.sha256(out).hexdigest()
    os.makedirs(PKG_DIR, exist_ok=True)
    with open(os.path.join(PKG_DIR, new_sha + ".json"), "wb") as f:
        f.write(out)
    PKG_CACHE[orig_sha] = new_sha
    p["file"] = f"{RAW_BASE}/packages/{new_sha}.json"
    p["sha256"] = new_sha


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
]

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

# Numbered sections of the Chinese (007over) and Vietnamese collections
SECTION_MAP.update({
    "01 状态栏与灵动岛": "Status Bar",
    "02 锁屏与通知": "Lock Screen",
    "03 主屏幕": "Home Screen",
    "04 程序坞与多任务": "Dock",
    "05 控制中心": "Control Center",
    "06 应用增强 · 其他应用": "Apps",
    "06 应用增强 · Cask 滚动动画": "Cask 3 (Apps)",
    "07 隐私与隐藏": "Privacy",
    "08 效率与手势": "Gestures",
    "09 系统工具": "System",
    "10 外观动画": "Themes / UI",
    "11 趣味娱乐": "Entertainment",
    "99 特殊 · 实验/损坏/慎用": "Experimental",
})

VI_SECTION = {  # Vietnamese names WITHOUT the leading number
    "Màn hình chính": "Home Screen",
    "Thanh trạng thái và Dynamic Island": "Status Bar",
    "Màn hình khóa và thông báo": "Lock Screen",
    "Dock và đa nhiệm": "Dock",
    "Trung tâm điều khiển": "Control Center",
    "Ứng dụng · Các ứng dụng khác": "Apps",
    "Ứng dụng · Hiệu ứng cuộn Cask": "Cask 3 (Apps)",
    "Ứng dụng · WeChat": "Apps",
    "Quyền riêng tư và ẩn nội dung": "Privacy",
    "Tiện ích và cử chỉ": "Gestures",
    "Công cụ hệ thống": "System",
    "Giao diện và hiệu ứng": "Themes / UI",
    "Giải trí": "Entertainment",
    "Đặc biệt · Thử nghiệm/ Hư hại/ Sử dụng thận trọng": "Experimental",
}

CAT_ORDER = [
    "Apps", "Cask 3 (Apps)", "Dynamic Island", "Status Bar",
    "Home Screen", "Lock Screen", "Dock", "Control Center",
    "Gestures", "Multitasking", "App Switcher", "Themes / UI",
    "Privacy", "Entertainment", "Home Bar", "System",
    "Notifications", "Utilities", "Buttons", "Clock",
    "Camera Control", "App Library", "Island", "Experimental",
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
    if not s:
        return "System"
    s = s.strip()
    if s in SECTION_MAP:
        return SECTION_MAP[s]
    stripped = re.sub(r"^\d+\s*", "", s)  # drop the leading number "03 "
    if stripped in VI_SECTION:
        return VI_SECTION[stripped]
    if stripped in SECTION_MAP:
        return SECTION_MAP[stripped]
    if has_foreign(s):  # unknown foreign section: translate it, and tell me to add it to the maps
        en = tr(stripped, "en")
        print(f"  unmapped section: {s!r} -> {en!r}")
        return en
    return s


EN_WORDS = {"the", "and", "of", "to", "in", "for", "with", "is", "on", "your", "you", "it", "an",
            "or", "from", "this", "that", "by", "as", "are", "when", "into", "can", "all", "not"}


def is_english(t):
    """ASCII text that looks like English (ASCII-only Spanish/Portuguese etc. is not English)."""
    if has_foreign(t):
        return False
    words = re.findall(r"[a-z]+", (t or "").lower())
    return len(words) <= 3 or bool(EN_WORDS.intersection(words))


def text_rank(t):
    """Which text is the best source for translation: original English first, then Chinese
    (the Vietnamese texts are machine translations of the Chinese ones), then anything else."""
    t = (t or "").strip()
    if not t:
        return 9
    if has_cyrillic(t) and has_cjk(t):
        return -1  # already EN / RU / ZH
    if is_english(t):
        return 0
    return 1 if has_cjk(t) else 2


def make_bilingual(pkg, sec, orig=None):
    """Returns description in three languages: English / Russian / Chinese."""
    pid = pkg.get("id", "")
    if orig is None:
        orig = pkg.get("description")
    orig = (orig or "").replace("\u2047", "").strip()  # drop junk "⁇"
    if pid in T:
        en, ru, zh = T[pid]
        return f"{en} / {ru} / {zh}"
    if orig:
        if text_rank(orig) == -1:
            return orig
        en = orig if is_english(orig) else tr(orig, "en")
        ru = tr(orig, "ru")  # every language is translated straight from the source text
        cjk = sum("\u4e00" <= c <= "\u9fff" for c in orig)
        zh = orig if cjk > sum(c.isascii() and c.isalpha() for c in orig) else tr(orig, "zh-CN")
        return f"{en} / {ru} / {zh}"
    # no description at all: build it from the (already English) name
    en = pkg.get("name") or pid.split(".")[-1].replace("-", " ").replace("_", " ").title()
    return f"{en} / {tr(en, 'ru')} / {tr(en, 'zh-CN')}"


def cat_key(p):
    sec = p.get("section", "System")
    try:
        idx = CAT_ORDER.index(sec)
    except ValueError:
        idx = len(CAT_ORDER)
    return (idx, p.get("name", "").lower())


def fetch_all():
    all_packages = []
    seen_ids = set()
    alts = {}  # id -> [(name, description)] from ALL sources, used to pick the best text to translate
    for name, url, base_url in SOURCES:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode("utf-8"))
            pkgs = data.get("packages", [])
            new = 0
            for pkg in pkgs:
                pid = pkg.get("id", "")
                if pid:
                    alts.setdefault(pid, []).append((pkg.get("name", ""), pkg.get("description", "")))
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
    for p in all_packages:
        p["_alts"] = alts.get(p.get("id", ""), [])
    return all_packages


def process(pkg):
    p = dict(pkg)
    f0 = getattr(_tl, "fails", 0)
    alts = p.pop("_alts", [])
    p["section"] = norm_section(p.get("section", ""))
    if time.time() > DEADLINE or _tr_state["off"]:
        return p  # out of time / rate-limited: keep the source texts, translate on the next run
    names = [p.get("name", "")] + [a[0] for a in alts]
    name_src = min((n for n in names if n and n.strip()), key=text_rank, default="")
    p["name"] = tr(name_src, "en") if has_foreign(name_src) else name_src  # name: English only
    descs = [p.get("description", "")] + [a[1] for a in alts]
    desc_src = min((d for d in descs if d and d.strip()), key=text_rank, default="")
    p["description"] = make_bilingual(p, p["section"], desc_src)
    if isinstance(p.get("prefs"), list):  # settings stored right in repo.json
        p["prefs"] = json.loads(json.dumps(p["prefs"]))
        translate_prefs(p["prefs"])
    if getattr(_tl, "fails", 0) == f0:  # only if everything above translated fine
        localize_file(p, f0)
    return p


def build(raw_packages):
    with ThreadPoolExecutor(max_workers=TR_WORKERS) as ex:
        final = list(ex.map(process, raw_packages))
    final.sort(key=cat_key)
    return final


if __name__ == "__main__":
    print(f"Starting build at {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"Fetching {len(SOURCES)} repositories...")
    raw = fetch_all()
    print(f"\n{len(raw)} unique packages collected.")
    final = build(raw)
    secs = Counter(p["section"] for p in final)
    result = {
        "name": "Merged JINSB Repo",
        "description": f"{len(final)} unique packages from {len(SOURCES)} repositories • trilingual EN/RU/ZH • sorted by function • updated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "packages": final,
    }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    for path, data in ((CACHE_FILE, CACHE), (PKG_CACHE_FILE, PKG_CACHE)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    used = {p["sha256"] + ".json" for p in final if p.get("sha256")}
    if os.path.isdir(PKG_DIR):  # remove copies of outdated tweak versions
        for fn in os.listdir(PKG_DIR):
            if fn not in used:
                os.remove(os.path.join(PKG_DIR, fn))
    print(f"\nSaved: {out}")
    print(f"Total: {len(final)} packages in {len(secs)} categories")
    for s, c in sorted(secs.items(), key=lambda x: -x[1]):
        print(f"  {c:4d}  {s}")
