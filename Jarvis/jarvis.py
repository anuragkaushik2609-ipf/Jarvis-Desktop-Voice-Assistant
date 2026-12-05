import csv
import datetime
import io
import json
import os
import re
import shutil
import random
import subprocess
import sys
import traceback
import time
import webbrowser as wb
from pathlib import Path
from urllib.parse import quote_plus

# LOGGING + CRASH REPORTING
# Everything is written next to this file so problems are visible even when
# Jarvis runs silently (pythonw) or crashes before any speech happens.
LOG_FILE = Path(__file__).resolve().parent / "jarvis_log.txt"

def log(msg):
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    try:
        if sys.stdout:  # None under pythonw (silent mode)
            print(msg)
    except Exception:
        pass

def fatal(err_text):
    """Log a startup crash and show a Windows message box (visible in silent mode)."""
    log("[FATAL]\n" + err_text)
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                err_text[-900:] + f"\n\nFull log: {LOG_FILE}",
                "Jarvis could not start",
                0x10,
            )
        except Exception:
            pass
    sys.exit(1)

try:
    import pyjokes
    import pyautogui
    import pyttsx3
    import speech_recognition as sr
    import wikipedia
except Exception:
    fatal(
        "A required library is missing or broken.\n"
        "This usually means the WRONG Python was used.\n"
        "Start Jarvis with Jarvis.bat (it uses the .venv automatically).\n\n"
        + traceback.format_exc()
    )

try:
    import winsound  # Windows-only: short beep = "your turn to speak"
except ImportError:
    winsound = None

try:
    import requests
except Exception:
    requests = None

try:
    from send2trash import send2trash
except Exception:
    send2trash = None

# AUDIO SETTINGS
STT_LANGUAGES = ["en-IN"]  # add "fr-FR" to the list if you also speak French (slower on misses)
ENERGY_SENSITIVITY = 0.6  # lower = more sensitive to soft speech (0.5 - 1.0)
CALIBRATION_SECONDS = 1.5  # one-time startup calibration (stay quiet during it)
LISTEN_TIMEOUT = 6  # seconds to wait for speech to start
PHRASE_LIMIT = 12  # max seconds for one spoken command

# BASIC LANGUAGE STRINGS
STRINGS = {
    'fr': {
        'welcome': "Bon retour, monsieur !",
        'morning': "Bon matin !",
        'afternoon': "Bon après-midi !",
        'evening': "Bonsoir !",
        'night': "Bonne nuit, à demain.",
        'service': "{} à votre service. Comment puis-je vous aider ?",
        'time': "L'heure actuelle est ",
        'date': "La date d'aujourd'hui est le ",
        'screenshot': "Capture d'écran sauvegardée sous {}.",
        'listening': "À l'écoute...",
        'recognizing': "Reconnaissance...",
        'error_music': "Répertoire Musique introuvable.",
        'playing': "Lecture de {}.",
        'no_song': "Aucun morceau trouvé.",
        'ask_name': "Comment souhaitez-vous m'appeler ?",
        'name_set': "Très bien, je m'appellerai {} à partir de maintenant.",
        'wiki_search': "Recherche sur Wikipedia...",
        'no_result': "Je n'ai rien trouvé.",
        'shutdown': "Extinction du système !",
        'restart': "Redémarrage du système !",
        'offline': "Je passe en mode hors ligne. Bonne journée !",
        'calibrating': "Je règle mes oreilles. Restez silencieux un instant, s'il vous plaît.",
        'ready': "Je suis prêt ! Parlez après le bip.",
        'opening': "Ouverture de {}.",
        'taking_screenshot': "Je prends une capture d'écran.",
        'done': "Terminé.",
        'repeat': "Désolé, répétez s'il vous plaît.",
        'net_error': "Je n'arrive pas à joindre le service vocal. Vérifiez votre connexion internet.",
        'unknown': "Désolé, je ne connais pas encore cette commande.",
        'mic_error': "Micro introuvable. Vérifiez votre microphone.",
        'hear_hint': "Je suis toujours à l'écoute. Si je ne vous entends pas, parlez un peu plus près du micro après le bip."
    },
    'en': {
        'welcome': "Welcome back, sir!",
        'morning': "Good morning!",
        'afternoon': "Good afternoon!",
        'evening': "Good evening!",
        'night': "Good night, see you tomorrow.",
        'service': "{} at your service. How may I assist you?",
        'time': "The current time is ",
        'date': "The current date is ",
        'screenshot': "Screenshot saved as {}.",
        'listening': "Listening...",
        'recognizing': "Recognizing...",
        'error_music': "Music directory not found.",
        'playing': "Playing {}.",
        'no_song': "No song found.",
        'ask_name': "What would you like to name me?",
        'name_set': "Alright, I will be called {} from now on.",
        'wiki_search': "Searching Wikipedia...",
        'no_result': "I couldn't find anything.",
        'shutdown': "Shutting down system!",
        'restart': "Restarting system!",
        'offline': "Going offline. Have a good day!",
        'calibrating': "Setting up my ears. Please stay quiet for a moment.",
        'ready': "Ready! Speak after the beep.",
        'opening': "Opening {}.",
        'taking_screenshot': "Taking a screenshot.",
        'done': "Done.",
        'repeat': "Sorry, please say that again.",
        'net_error': "I can't reach the speech service. Please check your internet connection.",
        'unknown': "Sorry, I don't know that command yet.",
        'mic_error': "Microphone not found. Please check your mic.",
        'hear_hint': "I am still listening. If I miss you, speak a little closer to the microphone after the beep.",
        'app_not_found': "I don't know that app. Try notepad, cmd, calculator, chrome, or paint.",
        'app_error': "I couldn't open {}.",
        'playing_yt': "Playing {} on YouTube.",
        'what_song': "Which song should I play?",
        'fav_saved': "Saved {} as your favourite song.",
        'no_fav': "You haven't set a favourite song. Say: my favourite song is, then the song name.",
        'making_report': "Making the list. This may take a moment.",
        'report_done': "Done. I found {} installed apps. The report is saved on your Desktop as {}.",
        'report_error': "I couldn't save the report.",
        'what_file': "Which file should I delete? Say the file name.",
        'file_not_found': "I couldn't find a file named {}.",
        'multiple_files': "I found {} files with that name.",
        'which_number': "Say the number of the file to delete.",
        'confirm_delete': "Are you sure you want to delete {}? Say yes or no.",
        'cancel': "Okay, I won't delete it.",
        'deleted': "Deleted {}. It's in the Recycle Bin.",
        'delete_error': "I couldn't delete {}. It may be open or protected.",
        'retry_ask': "Should I try again?",
        'delete_failed': "Still couldn't delete it. Please close the file and try again.",
        'no_trash_lib': "The delete tool isn't installed. Run: pip install send2trash."
    }
}

# TTS: a fresh engine per utterance. Windows SAPI5 has a known bug where
# consecutive runAndWait() calls on one engine silently skip speech
# (greeting printed but never spoken). A new engine each time is reliable.
VOICE_MAP = {'fr': None, 'en': None}
_voices_scanned = False

def _scan_voices(eng):
    global _voices_scanned
    if _voices_scanned:
        return
    voices = eng.getProperty('voices')
    for voice in voices:
        v_lang = str(voice.languages).lower()
        if "fr-fr" in v_lang or "french" in voice.name.lower():
            VOICE_MAP['fr'] = voice.id
        if "en-us" in v_lang or "english" in voice.name.lower():
            VOICE_MAP['en'] = voice.id
    _voices_scanned = True
    log(f"[tts] {len(voices)} voices found")

# One recognizer for the whole session: its noise threshold stays calibrated
# and keeps adapting, instead of resetting on every command.
recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = True
recognizer.pause_threshold = 1.0
recognizer.non_speaking_duration = 0.6
recognizer.dynamic_energy_adjustment_ratio = 1.2
recognizer.operation_timeout = 5  # seconds; prevents endless hangs on slow network

# CORE FUNCTIONS
def speak(text, lang='en'):
    log(f"[jarvis] {text}")
    if not text:
        return
    try:
        eng = pyttsx3.init()
        eng.setProperty('rate', 170)
        eng.setProperty('volume', 1)
        _scan_voices(eng)
        if VOICE_MAP.get(lang):
            eng.setProperty('voice', VOICE_MAP[lang])
        eng.say(text)
        eng.runAndWait()
        eng.stop()
    except Exception as e:
        log(f"[tts] error: {e!r}")

def beep(freq=880, ms=150):
    """Short cue meaning: Jarvis is listening, your turn to speak."""
    if winsound:
        try:
            winsound.Beep(freq, ms)
        except RuntimeError:
            pass
    else:
        log("\a")

def _drain_mic(source):
    """Discard audio buffered while Jarvis was speaking, so it never hears itself."""
    stream = getattr(source, "stream", None)
    if stream is None:
        return
    ps = getattr(stream, "pyaudio_stream", None)
    if ps is not None:
        try:
            n = ps.get_read_available()
            if n > 0:
                ps.read(n, exception_on_overflow=False)
        except Exception:
            pass
        return
    buf = getattr(stream, "_buffer", None)  # older SpeechRecognition versions
    if buf is not None:
        try:
            buf.clear()
        except Exception:
            pass

def setup_mic(source):
    """One-time calibration at startup so soft speech is picked up later."""
    speak(STRINGS['en']['calibrating'])
    _drain_mic(source)  # discard Jarvis's own voice before calibrating
    recognizer.adjust_for_ambient_noise(source, duration=CALIBRATION_SECONDS)
    recognizer.energy_threshold = max(80, recognizer.energy_threshold * ENERGY_SENSITIVITY)
    log(f"[mic] calibrated, energy threshold = {recognizer.energy_threshold:.0f}")

def open_media(path):
    cmd = "xdg-open" if sys.platform != "win32" else "start"
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.call([cmd, str(path)])

def get_time(lang='en'):
    timer = datetime.datetime.now().strftime("%H:%M:%S")
    speak(STRINGS[lang]['time'], lang)
    speak(timer, lang='en')

def get_date(lang='en'):
    now = datetime.datetime.now()
    speak(STRINGS[lang]['date'], lang)
    date_str = f"{now.day} {now.strftime('%B')} {now.year}"
    speak(date_str, lang)

def wish_me(lang='en'):
    hour = datetime.datetime.now().hour
    if 4 <= hour < 12: key = 'morning'
    elif 12 <= hour < 18: key = 'afternoon'
    elif 18 <= hour < 24: key = 'evening'
    else: key = 'night'
    name = load_name()
    greeting = "{} {} {}".format(
        STRINGS[lang]['welcome'], STRINGS[lang][key], STRINGS[lang]['service'].format(name))
    speak(greeting, lang)

def take_screenshot(lang='en'):
    pictures = Path.home() / "Pictures"
    pictures.mkdir(parents=True, exist_ok=True)
    path = pictures / "screenshot.png"
    pyautogui.screenshot().save(str(path))
    speak(STRINGS[lang]['screenshot'].format(path), lang)

def take_command(source):
    _drain_mic(source)
    log(f"[mic] {STRINGS['en']['listening']}")
    try:
        audio = recognizer.listen(source, timeout=LISTEN_TIMEOUT, phrase_time_limit=PHRASE_LIMIT)
    except sr.WaitTimeoutError:
        log("[mic] silence (nothing captured)")
        return None

    log(f"[mic] {STRINGS['en']['recognizing']}")
    for lang_code in STT_LANGUAGES:
        try:
            query = recognizer.recognize_google(audio, language=lang_code)
            log(f"[you] ({lang_code}) {query}")
            return query.lower()
        except sr.UnknownValueError:
            continue  # try the next language
        except sr.RequestError:
            speak(STRINGS['en']['net_error'])
            return None
    speak(STRINGS['en']['repeat'])
    return None

def music_player(query, lang='en'):
    music_dir = Path.home() / "Music"
    if not music_dir.exists():
        return speak(STRINGS[lang]['error_music'], lang)

    songs = [f for f in music_dir.iterdir() if f.is_file()]
    q_clean = query.replace("joue de la musique", "").replace("play music", "").strip()
    if q_clean:
        songs = [s for s in songs if q_clean in s.name.lower()]

    if songs:
        song = random.choice(songs)
        open_media(song)
        speak(STRINGS[lang]['playing'].format(song.name), lang)
    else:
        speak(STRINGS[lang]['no_song'], lang)

def wiki_search(query, lang='en'):
    speak(STRINGS[lang]['wiki_search'], lang)
    try:
        wikipedia.set_lang(lang)
        summary = wikipedia.summary(query, sentences=2)
        speak(summary, lang)
    except Exception:
        speak(STRINGS[lang]['no_result'], lang)

def load_name():
    try:
        return Path("assistant_name.txt").read_text().strip()
    except Exception:
        return "Jarvis"

# ================= STEP 2: APPS, YOUTUBE, REPORT, DELETE =================
CONFIG_FILE = Path(__file__).resolve().parent / "jarvis_config.json"
SEARCH_DIRS = ["Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos"]

APP_COMMANDS = {
    "command prompt": "cmd", "file explorer": "explorer", "google chrome": "chrome",
    "visual studio code": "code", "vs code": "code", "task manager": "taskmgr",
    "control panel": "control", "notepad": "notepad", "cmd": "cmd", "terminal": "cmd",
    "calculator": "calc", "calc": "calc", "paint": "mspaint", "chrome": "chrome",
    "browser": "chrome", "edge": "msedge", "firefox": "firefox", "explorer": "explorer",
    "files": "explorer", "settings": "ms-settings:", "word": "winword", "excel": "excel",
    "powerpoint": "powerpnt", "vlc": "vlc", "spotify": "spotify", "whatsapp": "whatsapp",
    "telegram": "telegram", "code": "code",
}

def load_config():
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_config(cfg):
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except Exception as e:
        log(f"[config] save error: {e!r}")

def open_app(query, lang='en'):
    q = query.lower()
    matched = next((n for n in sorted(APP_COMMANDS, key=len, reverse=True) if n in q), None)
    if not matched:
        speak(STRINGS['en']['app_not_found'], lang)
        return
    target = APP_COMMANDS[matched]
    speak(STRINGS['en']['opening'].format(matched), lang)
    try:
        if sys.platform == "win32":
            try:
                os.startfile(target)
            except OSError:
                subprocess.Popen(f'start "" "{target}"', shell=True)
        else:
            subprocess.Popen(target, shell=True)
        speak(STRINGS['en']['done'], lang)
    except Exception as e:
        log(f"[app] error: {e!r}")
        speak(STRINGS['en']['app_error'].format(matched), lang)

def _clean_song(text):
    for noise in ["on youtube", "in youtube", "youtube", "the song", "song", "please", "for me"]:
        text = text.replace(noise, " ")
    return " ".join(text.split()).strip()

def _extract_song(query):
    q = query.split("play", 1)[1] if "play" in query else query
    return _clean_song(q)

def play_youtube(song, lang='en'):
    song = song.strip()
    if not song:
        speak(STRINGS['en']['what_song'], lang)
        return
    speak(STRINGS['en']['playing_yt'].format(song), lang)
    url = "https://www.youtube.com/results?search_query=" + quote_plus(song)
    try:
        if requests is None:
            raise RuntimeError("requests library missing")
        html = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"}).text
        m = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"', html)
        wb.open("https://www.youtube.com/watch?v=" + m.group(1) if m else url)
    except Exception as e:
        log(f"[youtube] {e!r}")
        wb.open(url)
    speak(STRINGS['en']['done'], lang)

def set_favourite(song, lang='en'):
    song = song.strip()
    if not song:
        speak(STRINGS['en']['what_song'], lang)
        return
    cfg = load_config()
    cfg['favourite_song'] = song
    save_config(cfg)
    speak(STRINGS['en']['fav_saved'].format(song), lang)

def play_favourite(lang='en'):
    song = load_config().get('favourite_song')
    if not song:
        speak(STRINGS['en']['no_fav'], lang)
        return
    play_youtube(song, lang)

def get_installed_apps():
    if sys.platform != "win32":
        return ["(installed-app listing is Windows-only for now)"]
    ps = ("Get-ItemProperty "
          "HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*,"
          "HKLM:\\Software\\Wow6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*,"
          "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\* "
          "-ErrorAction SilentlyContinue | Where-Object { $_.DisplayName } | "
          "Select-Object -ExpandProperty DisplayName | Sort-Object -Unique")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=30).stdout
        apps = [l.strip() for l in out.splitlines() if l.strip()]
        return apps or ["(none found)"]
    except Exception as e:
        log(f"[report] installed apps error: {e!r}")
        return ["(could not read installed apps)"]

def get_running_apps():
    try:
        if sys.platform == "win32":
            out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                                 capture_output=True, text=True, timeout=20).stdout
            names = {}
            for row in csv.reader(io.StringIO(out)):
                if row:
                    names[row[0]] = names.get(row[0], 0) + 1
            return [f"{n} (x{c})" if c > 1 else n for n, c in sorted(names.items())]
        out = subprocess.run(["ps", "-eo", "comm"], capture_output=True, text=True, timeout=15).stdout
        return sorted(set(l.strip() for l in out.splitlines()[1:] if l.strip()))
    except Exception as e:
        log(f"[report] running apps error: {e!r}")
        return ["(could not read running apps)"]

def _folder_size(path):
    total = 0
    for root, dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total

def _fmt_size(n):
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"

def get_storage_info():
    lines = []
    drive = "C:\\" if sys.platform == "win32" else "/"
    try:
        du = shutil.disk_usage(drive)
        lines.append(f"Drive {drive} total={_fmt_size(du.total)} used={_fmt_size(du.used)} free={_fmt_size(du.free)}")
    except Exception as e:
        lines.append(f"(drive info unavailable: {e})")
    lines.append("Your folders, largest first:")
    home = Path.home()
    sizes = [(n, _folder_size(home / n)) for n in SEARCH_DIRS if (home / n).exists()]
    for name, sz in sorted(sizes, key=lambda x: x[1], reverse=True):
        lines.append(f"  {name:<12} {_fmt_size(sz)}")
    return lines

def make_report(lang='en'):
    speak(STRINGS['en']['making_report'], lang)
    installed = get_installed_apps()
    running = get_running_apps()
    storage = get_storage_info()
    now = datetime.datetime.now()
    lines = ["JARVIS SYSTEM REPORT", "Generated: " + now.strftime("%Y-%m-%d %H:%M:%S"), "=" * 50, "",
             f"INSTALLED APPS ({len(installed)}):"]
    lines += ["  " + a for a in installed]
    lines += ["", f"RUNNING APPS ({len(running)}):"]
    lines += ["  " + a for a in running]
    lines += ["", "STORAGE USAGE:"]
    lines += ["  " + l for l in storage]
    desktop = Path.home() / "Desktop"
    desktop.mkdir(exist_ok=True)
    path = desktop / f"Jarvis_Report_{now:%Y%m%d_%H%M%S}.txt"
    try:
        path.write_text("\n".join(lines), encoding="utf-8")
    except Exception as e:
        log(f"[report] save error: {e!r}")
        speak(STRINGS['en']['report_error'], lang)
        return
    try:
        if sys.platform == "win32":
            subprocess.Popen(["notepad", str(path)])
            subprocess.Popen(["explorer", f"/select,{path}"])
        else:
            open_media(path)
    except Exception as e:
        log(f"[report] open error: {e!r}")
    speak(STRINGS['en']['report_done'].format(len(installed), path.name), lang)

def find_files(name):
    name = name.lower().strip()
    home = Path.home()
    seen, uniq = set(), []
    for d in [home] + [home / x for x in SEARCH_DIRS]:
        if not d.exists():
            continue
        try:
            for f in d.iterdir():
                if f.is_file() and name in f.name.lower() and str(f) not in seen:
                    seen.add(str(f))
                    uniq.append(f)
        except OSError:
            pass
    return uniq

def _is_yes(reply):
    if not reply:
        return False
    return any(w in reply for w in ["yes", "yeah", "yep", "haan", "han", "confirm", "delete", "ok", "okay", "sure", "karo", "kar do"])

def _parse_number(reply):
    if not reply:
        return None
    m = re.search(r"\d+", reply)
    if m:
        return int(m.group())
    for w, n in {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "first": 1, "second": 2, "third": 3}.items():
        if w in reply:
            return n
    return None

def delete_file(query, source, lang='en'):
    q = query.replace(" dot ", ".")
    q = re.sub(r"\b(delete|remove|karo|kar do|file|the|please|named|called|ko|this|that)\b", " ", q)
    name = " ".join(q.split()).strip()
    if not name:
        speak(STRINGS['en']['what_file'], lang)
        return
    matches = find_files(name)
    if not matches:
        speak(STRINGS['en']['file_not_found'].format(name), lang)
        return
    if len(matches) > 1:
        speak(STRINGS['en']['multiple_files'].format(len(matches)), lang)
        for i, m in enumerate(matches[:5], 1):
            speak(f"{i}: {m.name}", lang)
        speak(STRINGS['en']['which_number'], lang)
        idx = _parse_number(take_command(source))
        if idx is None or not (1 <= idx <= len(matches)):
            speak(STRINGS['en']['cancel'], lang)
            return
        target = matches[idx - 1]
    else:
        target = matches[0]
    speak(STRINGS['en']['confirm_delete'].format(target.name), lang)
    if not _is_yes(take_command(source)):
        speak(STRINGS['en']['cancel'], lang)
        return
    if send2trash is None:
        speak(STRINGS['en']['no_trash_lib'], lang)
        return
    try:
        send2trash(str(target))
        speak(STRINGS['en']['deleted'].format(target.name), lang)
    except Exception as e:
        log(f"[delete] error: {e!r}")
        speak(STRINGS['en']['delete_error'].format(target.name), lang)
        speak(STRINGS['en']['retry_ask'], lang)
        if _is_yes(take_command(source)):
            try:
                send2trash(str(target))
                speak(STRINGS['en']['deleted'].format(target.name), lang)
            except Exception as e2:
                log(f"[delete] retry error: {e2!r}")
                speak(STRINGS['en']['delete_failed'], lang)

def process_query(query, source=None):
    """Handle one command with spoken feedback. Returns False to stop Jarvis."""
    query = query.replace("you tube", "youtube")
    lang = 'fr' if any(w in query for w in ["heure", "date", "musique", "ouvre", "extinction", "redémarrage"]) else 'en'
    s = STRINGS[lang]

    # --- Step 2 commands (checked first) ---
    if "favourite song is" in query or "favorite song is" in query:
        song = re.split(r"(?:favourite song is|favorite song is)", query, 1)[-1]
        set_favourite(_clean_song(song), lang)
    elif ("my favourite song" in query or "my favorite song" in query) and "play" in query:
        after = _clean_song(re.split(r"(?:favourite song|favorite song)", query, 1)[-1])
        if after:
            cfg = load_config(); cfg['favourite_song'] = after; save_config(cfg)
            play_youtube(after, lang)
        else:
            play_favourite(lang)
    elif "play" in query and any(w in query for w in ["youtube", "song", "gaana", "gana"]):
        play_youtube(_extract_song(query), lang)
    elif any(w in query for w in ["make a list", "make list", "list banao", "banao list", "system report",
                                  "installed app", "kitne app", "storage", "system info", "report banao",
                                  "show report", "system list", "app list", "running app", "which app", "what app",
                                  "open apps", "apps are open", "apps are running", "kaun sa", "kon sa", "koun sa"]):
        make_report(lang)
    elif any(w in query for w in ["delete", "remove file", "file delete", "file remove"]):
        delete_file(query, source, lang)
    elif any(w in query for w in ["open", "kholo", "launch", "start"]) and any(n in query for n in APP_COMMANDS):
        open_app(query, lang)
    # --- original commands ---
    elif any(w in query for w in ["heure", "time"]):
        get_time(lang)
    elif "date" in query:
        get_date(lang)
    elif "wikipedia" in query:
        wiki_search(query.replace("wikipedia", "").strip(), lang)
    elif any(w in query for w in ["musique", "music"]):
        music_player(query, lang)
    elif any(w in query for w in ["ouvre youtube", "open youtube"]):
        speak(s['opening'].format("YouTube"), lang)
        wb.open("youtube.com")
        speak(s['done'], lang)
    elif any(w in query for w in ["ouvre google", "open google"]):
        speak(s['opening'].format("Google"), lang)
        wb.open("google.com")
        speak(s['done'], lang)
    elif any(w in query for w in ["capture", "screenshot"]):
        speak(s['taking_screenshot'], lang)
        take_screenshot(lang)
    elif "extinction" in query or "shutdown" in query:
        speak(s['shutdown'], lang)
        os.system("systemctl poweroff" if sys.platform != "win32" else "shutdown /s /f /t 1")
        return False
    elif "redémarrage" in query or "restart" in query:
        speak(s['restart'], lang)
        os.system("systemctl reboot" if sys.platform != "win32" else "shutdown /r /f /t 1")
        return False
    elif any(w in query for w in ["repos", "offline", "exit"]):
        speak(s['offline'], lang)
        return False
    else:
        speak(s['unknown'], lang)
    return True

def listen_loop(source):
    """Continuous listening on an already-open microphone. Returns False to stop."""
    timeouts = 0
    hinted = False
    while True:
        query = take_command(source)
        if not query:
            timeouts += 1
            if timeouts >= 5 and not hinted:
                speak(STRINGS['en']['hear_hint'])
                hinted = True
            continue
        timeouts = 0
        if not process_query(query, source):
            return False
        beep()  # your turn again

def main():
    log(f"[start] python {sys.version.split()[0]} at {sys.executable}")
    greeted = False
    while True:
        try:
            with sr.Microphone() as source:
                setup_mic(source)
                if not greeted:
                    wish_me('en')
                    speak(STRINGS['en']['ready'])
                    greeted = True
                beep()
                listen_loop(source)
                return  # exit / shutdown command
        except OSError:
            log("[mic] device error - reopening microphone in 2 seconds")
            speak(STRINGS['en']['mic_error'])
            time.sleep(2)

# MAIN
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Bye!")
    except SystemExit:
        raise
    except Exception:
        fatal(traceback.format_exc())
