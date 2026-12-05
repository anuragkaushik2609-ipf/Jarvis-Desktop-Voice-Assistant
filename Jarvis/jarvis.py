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
import asyncio
import tempfile
import threading
import queue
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

try:
    import edge_tts  # free Microsoft neural voices (clear male Hindi + English)
except Exception:
    edge_tts = None

# AUDIO SETTINGS
STT_LANGUAGES = ["en-IN", "hi-IN"]  # English first, Hindi fallback (Hinglish supported)
ENERGY_SENSITIVITY = 0.6  # lower = more sensitive to soft speech (0.5 - 1.0)
CALIBRATION_SECONDS = 1.5  # one-time startup calibration (stay quiet during it)
LISTEN_TIMEOUT = 6  # seconds to wait for speech to start
PHRASE_LIMIT = 12  # max seconds for one spoken command

# WAKE WORD + CONTROL: say 'OK Jarvis' to activate, 'quiet' to stop talking, 'offline' to exit
REQUIRE_WAKE_WORD = True
ACTIVE_WINDOW = 20  # seconds after a wake word where direct commands are accepted
WAKE_WORDS = ["jarvis", "jarvish", "jarves", "jarvisu", "jervis", "jarbis", "service"]
QUIET_WORDS = ["quiet", "chup", "chup ho", "stop talking", "ruko", "ruk jao", "shant", "quiet jarvis"]
OFFLINE_WORDS = ["offline", "go offline", "off line", "offline ho ja", "band ho ja offline"]
STANDBY_WORDS = ["quit", "exit", "stop listening", "so jao", "so ja", "sleep", "sleep now",
                 "standby", "standby mode", "quit jarvis", "quit karo", "quit please", "exit please"]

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
        'ready': "Ready! Say OK Jarvis, then your command. Say quiet to stop me, quit to pause, or offline to shut down.",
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
        'no_trash_lib': "The delete tool isn't installed. Run: pip install send2trash.",
        'yes_listening': "Yes? I'm listening.",
        'quiet_ok': "Okay, I'll be quiet.",
        'standby_ok': "Okay, I'll stop listening. Say OK Jarvis when you need me.",
        'calc_result': "{} equals {}.",
        'calc_error': "I couldn't calculate that.",
        'media_done': "Done.",
        'closed': "Closed the window.",
        'note_done': "I wrote that in Sticky Notes.",
        'opening_app': "Opening {}.",
        'ai_quota': "I've used up my free AI quota for now, but I can still do your normal commands.",
        'ai_setup': "I don't know that yet. Add a free Groq API key in the dot env file to make me smarter.",
        'confirm_shutdown': "Are you sure you want to shut down the computer? Say yes or no.",
        'confirm_restart': "Are you sure you want to restart the computer? Say yes or no.",
        'cancelled': "Okay, cancelled."
    }
}

# HINDI / HINGLISH SUPPORT: map common Devanagari words to English so the
# same command router understands Hindi voice (hi-IN) output.
HI_MAP = {
    "जार्विस": "jarvis", "जारविस": "jarvis", "जार्विसू": "jarvis",
    "खोलो": "open", "खोल": "open", "खोलिए": "open", "चालू करो": "open",
    "चलाओ": "play", "बजाओ": "play", "बजा": "play", "गाना": "song", "गाने": "song",
    "बंद करो": "close", "बंद कर": "close", "बंद": "close",
    "सूची": "list", "लिस्ट": "list", "बनाओ": "make", "बना": "make",
    "हटाओ": "delete", "हटा": "delete", "डिलीट": "delete", "मिटाओ": "delete",
    "समय": "time", "वक्त": "time", "तारीख": "date", "दिनांक": "date",
    "चुप": "quiet", "रुको": "quiet", "शांत": "quiet", "ऑफलाइन": "offline", "ऑफ लाइन": "offline",
    "हाँ": "yes", "हां": "yes", "हा": "yes", "नहीं": "no", "ना": "no",
    "नोटपैड": "notepad", "कैलकुलेटर": "calculator", "क्रोम": "chrome", "कैमरा": "camera",
    "कैलेंडर": "calendar", "मेल": "mail", "नक्शे": "maps", "नक्शा": "maps", "फोटो": "photos",
    "फोटोज": "photos", "स्टोर": "store", "संगीत": "music", "यूट्यूब": "youtube", "यूट्यूब": "youtube",
    "कैलकुलेट": "calculate", "हिसाब": "calculate", "कितना": "calculate",
    "आवाज": "volume", "आवाज़": "volume", "बढ़ाओ": "up", "कम करो": "down",
    "अगला": "next", "पिछला": "previous", "रोको": "pause",
}

def normalize_hi(text):
    for hi, en in HI_MAP.items():
        text = text.replace(hi, en)
    return " ".join(text.split()).strip()

def has_wake(query):
    return any(w in query for w in WAKE_WORDS)

def strip_wake(query):
    for w in ["ok jarvis", "okay jarvis", "hey jarvis"] + WAKE_WORDS:
        query = query.replace(w, " ")
    return " ".join(query.split()).strip()

def is_quiet(query):
    q = query.strip()
    return any(q == w or q.startswith(w + " ") or q.endswith(" " + w) for w in QUIET_WORDS)

def is_offline(query):
    q = strip_wake(query).strip()
    return any(q == w or q.startswith(w + " ") or q.endswith(" " + w) for w in OFFLINE_WORDS)

def is_standby(query):
    q = strip_wake(query).strip()
    return any(q == w or q.startswith(w + " ") or q.endswith(" " + w) for w in STANDBY_WORDS)

# Natural-language request / capability question -> let the AI brain understand it
REQUEST_MARKERS = ["can you", "could you", "would you", "will you", "can u", "could u",
                   "will u", "would u", "kya tum", "kya aap", "kya app", "kar sakte",
                   "kar sakti", "sakte ho", "sakti ho", "karoge", "karogi",
                   "tum mere liye", "mere liye", "?"]

def _is_request(q):
    return any(m in q for m in REQUEST_MARKERS)

_mic_source = None   # set when the microphone opens; used for speech interruption
_pending = None      # a command captured while Jarvis was talking (barge-in)
_force_standby = False  # set when the AI chooses 'standby' so the loop stays silent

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
    en_candidates = []
    for voice in voices:
        v_lang = str(voice.languages).lower()
        nm = voice.name.lower()
        if "fr-fr" in v_lang or "french" in nm:
            VOICE_MAP['fr'] = voice.id
        if "en" in v_lang or "english" in nm:
            en_candidates.append(voice)
    male = [v for v in en_candidates if any(m in v.name.lower() for m in
            ("david", "guy", "prabhat", "madhur", "hemant", "male", "mark", "george", "james"))]
    pick = (male or en_candidates)
    if pick:
        VOICE_MAP['en'] = pick[0].id
    _voices_scanned = True
    log(f"[tts] {len(voices)} voices found (fallback male: {bool(male)})")

# One recognizer for the whole session: its noise threshold stays calibrated
# and keeps adapting, instead of resetting on every command.
recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = True
recognizer.pause_threshold = 0.7
recognizer.non_speaking_duration = 0.45
recognizer.dynamic_energy_adjustment_ratio = 1.2
recognizer.operation_timeout = 5  # seconds; prevents endless hangs on slow network

# CORE FUNCTIONS
def _has_devanagari(text):
    return any('\u0900' <= ch <= '\u097F' for ch in text)

def _play_mp3(path):
    """Play an MP3 on Windows via built-in MCI. Smooth, continuous playback.

    A background watcher listens for a spoken control word (quiet/quit/offline)
    and sets a stop flag; the main loop only polls MCI status, so playback is
    never blocked by the speech-recognition call (no gaps between chunks).
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        winmm = ctypes.windll.winmm
        alias = "jarvis_tts"
        winmm.mciSendStringW(f'close {alias}', None, 0, 0)
        r = winmm.mciSendStringW(f'open "{path}" type mpegvideo alias {alias}', None, 0, 0)
        if r != 0:
            log(f"[tts] mci open failed ({r})")
            return False
        winmm.mciSendStringW(f'play {alias}', None, 0, 0)  # non-blocking -> smooth
        stop_flag = threading.Event()

        def watcher():
            while not stop_flag.is_set():
                if _mic_source is not None and _control_interrupt():
                    stop_flag.set()
                    return
                stop_flag.wait(0.4)

        if _mic_source is not None:
            threading.Thread(target=watcher, daemon=True).start()
        buf = ctypes.create_unicode_buffer(64)
        while True:
            winmm.mciSendStringW(f'status {alias} mode', buf, 64, 0)
            if buf.value.strip() != "playing":
                break
            if stop_flag.is_set():
                winmm.mciSendStringW(f'stop {alias}', None, 0, 0)
                break
            time.sleep(0.04)
        stop_flag.set()
        winmm.mciSendStringW(f'close {alias}', None, 0, 0)
        return True
    except Exception as e:
        log(f"[tts] mci error: {e!r}")
        return False

def _edge_synth(text, voice):
    """Synthesize one chunk to a temp MP3. Returns the path, or None on failure."""
    if edge_tts is None:
        return None
    path = None
    try:
        fd, path = tempfile.mkstemp(suffix=".mp3", prefix="jarvis_")
        os.close(fd)
        comm = edge_tts.Communicate(text, voice, rate=EDGE_RATE,
                                    connect_timeout=8, receive_timeout=15)
        asyncio.run(asyncio.wait_for(comm.save(path), timeout=20))
        if os.path.getsize(path) == 0:
            return None
        return path
    except Exception as e:
        log(f"[tts] edge error: {e!r}")
        if path:
            try:
                os.remove(path)
            except Exception:
                pass
        return None

def _split_chunks(text, limit=220, first_limit=110):
    """Group sentences into chunks. The FIRST chunk is kept short so speech
    starts quickly; later chunks are larger and synthesized while it plays."""
    parts = re.split(r'(?<=[.!?।])\s+', text)
    chunks, cur = [], ""
    for part in parts:
        cap = first_limit if not chunks else limit
        if cur and len(cur) + len(part) + 1 > cap:
            chunks.append(cur)
            cur = part
        else:
            cur = (cur + " " + part).strip()
    if cur:
        chunks.append(cur)
    return chunks or [text]

_TTS_DONE = object()

def _edge_speak(text, voice):
    """Pipelined neural speech: synthesize the next chunk while the current one
    plays, so playback is continuous (no gaps) and starts fast. Returns True if
    anything was spoken."""
    chunks = _split_chunks(text)
    q = queue.Queue()
    stop = threading.Event()

    def producer():
        for ch in chunks:
            if stop.is_set():
                break
            q.put(_edge_synth(ch, voice))
        q.put(_TTS_DONE)

    threading.Thread(target=producer, daemon=True).start()
    played = False
    try:
        while True:
            item = q.get()
            if item is _TTS_DONE:
                break
            if item:
                ok = _play_mp3(item)
                try:
                    os.remove(item)
                except Exception:
                    pass
                if ok:
                    played = True
                elif not played:
                    break  # playback unsupported -> fall back to offline voice
            if _pending or stop.is_set():
                break
    finally:
        stop.set()
        while True:
            try:
                leftover = q.get_nowait()
            except queue.Empty:
                break
            if leftover and leftover is not _TTS_DONE:
                try:
                    os.remove(leftover)
                except Exception:
                    pass
    return played

def _say_once(text, lang='en'):
    """Offline fallback: local Windows SAPI voice, whole line at once."""
    log("[tts] using offline SAPI voice (neural unavailable)")
    try:
        eng = pyttsx3.init()
        eng.setProperty('rate', 175)
        eng.setProperty('volume', 1)
        _scan_voices(eng)
        if VOICE_MAP.get(lang):
            eng.setProperty('voice', VOICE_MAP[lang])
        eng.say(text)
        eng.runAndWait()
        eng.stop()
    except Exception as e:
        log(f"[tts] error: {e!r}")

def _control_interrupt():
    """During playback, stop only on a spoken control word (quiet/quit/offline)."""
    global _pending
    try:
        _drain_mic(_mic_source)
        audio = recognizer.listen(_mic_source, timeout=0.3, phrase_time_limit=2)
    except Exception:
        return False
    try:
        q = normalize_hi(recognizer.recognize_google(audio, language=STT_LANGUAGES[0]).lower())
    except Exception:
        return False
    if not q:
        return False
    # STRICT exact match only: Jarvis's own sentences contain words like 'quiet',
    # so a loose match would make it stop on its own voice. Exact words only.
    if q in QUIET_WORDS or q in STANDBY_WORDS or q in OFFLINE_WORDS:
        log(f"[interrupt] {q}")
        _pending = q
        return True
    return False

def speak(text, lang='en'):
    log(f"[jarvis] {text}")
    if not text:
        return
    # Neural voice: synthesize the entire line in ONE call and play it
    # continuously -> fast, smooth, natural (no sentence-by-sentence gaps).
    if TTS_ENGINE != "pyttsx3" and edge_tts is not None:
        voice = EDGE_VOICE_HI if _has_devanagari(text) else EDGE_VOICE_EN
        if _edge_speak(text, voice):
            return
    # Offline fallback: speak the whole line at once (still continuous).
    _say_once(text, lang)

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

def take_command(source, prompt=False):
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
            return normalize_hi(query.lower())
        except sr.UnknownValueError:
            continue  # try the next language
        except sr.RequestError:
            if prompt:
                speak(STRINGS['en']['net_error'])
            else:
                log("[mic] network error (silent)")
            return None
    if prompt:
        speak(STRINGS['en']['repeat'])
    else:
        log("[mic] unclear audio (ignored)")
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

APP_COMMANDS = {  # direct launches (exe / URI)
    "command prompt": "cmd", "file explorer": "explorer", "google chrome": "chrome",
    "visual studio code": "code", "vs code": "code", "task manager": "taskmgr",
    "control panel": "control", "notepad": "notepad", "cmd": "cmd", "terminal": "cmd",
    "calculator": "calc", "calc": "calc", "paint": "mspaint", "chrome": "chrome",
    "browser": "chrome", "edge": "msedge", "firefox": "firefox", "explorer": "explorer",
    "files": "explorer", "settings": "ms-settings:", "word": "winword", "excel": "excel",
    "powerpoint": "powerpnt", "vlc": "vlc", "code": "code",
}

APP_NAMES = {  # UWP / Store apps opened via Start Menu search (works for any installed app)
    "3d viewer": "3D Viewer", "3d": "3D Viewer", "alarms": "Alarms & Clock", "alarm": "Alarms & Clock",
    "clock": "Alarms & Clock", "calendar": "Calendar", "camera": "Camera", "copilot": "Copilot",
    "cortana": "Cortana", "groove music": "Groove Music", "groove": "Groove Music",
    "maps": "Maps", "map": "Maps", "mail": "Mail", "email": "Mail",
    "microsoft store": "Microsoft Store", "store": "Microsoft Store", "photos": "Photos", "photo": "Photos",
    "phone link": "Phone Link", "phone": "Phone Link", "spotify": "Spotify",
    "sticky notes": "Sticky Notes", "sticky": "Sticky Notes", "voice recorder": "Sound Recorder",
    "sound recorder": "Sound Recorder", "recorder": "Sound Recorder", "tips": "Tips",
    "lively wallpaper": "Lively Wallpaper", "lively": "Lively Wallpaper",
    "whatsapp": "WhatsApp", "telegram": "Telegram",
}

WEBSITES = {  # opened in the browser (not Start-search)
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com", "twitter": "https://twitter.com",
    "reddit": "https://www.reddit.com", "amazon": "https://www.amazon.in",
    "flipkart": "https://www.flipkart.com", "github": "https://github.com",
    "stackoverflow": "https://stackoverflow.com", "wikipedia": "https://www.wikipedia.org",
    "chatgpt": "https://chat.openai.com", "linkedin": "https://www.linkedin.com",
    "whatsapp web": "https://web.whatsapp.com", "netflix": "https://www.netflix.com",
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

def _start_search(name):
    """Open any installed app by typing its name into the Windows Start Menu."""
    try:
        pyautogui.press('win')
        time.sleep(0.5)
        pyautogui.write(name, interval=0.02)
        time.sleep(0.7)
        pyautogui.press('enter')
        return True
    except Exception as e:
        log(f"[app] start search error: {e!r}")
        return False

def open_app(query, lang='en'):
    q = query.lower()
    matched = next((n for n in sorted(APP_COMMANDS, key=len, reverse=True) if n in q), None)
    if matched:
        target = APP_COMMANDS[matched]
        speak(STRINGS['en']['opening_app'].format(matched), lang)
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
        return
    site = next((n for n in sorted(WEBSITES, key=len, reverse=True) if n in q), None)
    if site:
        speak(STRINGS['en']['opening'].format(site), lang)
        wb.open(WEBSITES[site])
        speak(STRINGS['en']['done'], lang)
        return
    named = next((n for n in sorted(APP_NAMES, key=len, reverse=True) if n in q), None)
    if named:
        speak(STRINGS['en']['opening_app'].format(named), lang)
        _start_search(APP_NAMES[named])
        speak(STRINGS['en']['done'], lang)
        return
    # generic: search whatever app name the user said
    parts = re.split(r"\b(?:open|kholo|khol|launch|start)\b", q, 1)
    name = parts[-1].strip() if len(parts) > 1 else q
    name = " ".join(w for w in name.split() if w not in ("the", "app", "please", "my"))
    if name:
        speak(STRINGS['en']['opening_app'].format(name), lang)
        _start_search(name)
        speak(STRINGS['en']['done'], lang)
    else:
        speak(STRINGS['en']['app_not_found'], lang)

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

def get_desktop():
    """Real Desktop folder (handles OneDrive-redirected Desktop)."""
    if sys.platform == "win32":
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
            val = os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0])
            winreg.CloseKey(k)
            p = Path(val)
            if p.exists():
                return p
        except Exception:
            pass
    return Path.home() / "Desktop"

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
    desktop = get_desktop()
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
        idx = _parse_number(take_command(source, prompt=True))
        if idx is None or not (1 <= idx <= len(matches)):
            speak(STRINGS['en']['cancel'], lang)
            return
        target = matches[idx - 1]
    else:
        target = matches[0]
    speak(STRINGS['en']['confirm_delete'].format(target.name), lang)
    if not _is_yes(take_command(source, prompt=True)):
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
        if _is_yes(take_command(source, prompt=True)):
            try:
                send2trash(str(target))
                speak(STRINGS['en']['deleted'].format(target.name), lang)
            except Exception as e2:
                log(f"[delete] retry error: {e2!r}")
                speak(STRINGS['en']['delete_failed'], lang)

# ================= IN-APP CONTROL (work inside opened apps) =================
NUM_WORDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
             "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11",
             "twelve": "12", "thirteen": "13", "fourteen": "14", "fifteen": "15", "sixteen": "16",
             "seventeen": "17", "eighteen": "18", "nineteen": "19", "twenty": "20"}

def calculate(expr, lang='en'):
    e = " " + expr.lower() + " "
    for w, n in NUM_WORDS.items():
        e = re.sub(r"\b" + w + r"\b", n, e)
    for w, r in {"plus": "+", "minus": "-", "times": "*", "multiplied by": "*",
                 "divided by": "/", "into": "*", "x": "*"}.items():
        e = re.sub(r"\b" + re.escape(w) + r"\b", r, e)
    e = re.sub(r"[^0-9+\-*/(). ]", "", e).strip()
    if not e:
        speak(STRINGS['en']['calc_error'], lang)
        return
    try:
        result = eval(e, {"__builtins__": {}}, {})
        speak(STRINGS['en']['calc_result'].format(expr.strip(), result), lang)
    except Exception:
        speak(STRINGS['en']['calc_error'], lang)

def media_key(action, lang='en'):
    keys = {"pause": "playpause", "resume": "playpause", "stop": "playpause",
            "next": "nexttrack", "previous": "prevtrack"}
    try:
        pyautogui.press(keys.get(action, "playpause"))
        speak(STRINGS['en']['media_done'], lang)
    except Exception as e:
        log(f"[media] {e!r}")

def volume_control(action, lang='en'):
    try:
        if action == "up":
            for _ in range(5):
                pyautogui.press('volumeup')
        elif action == "down":
            for _ in range(5):
                pyautogui.press('volumedown')
        else:
            pyautogui.press('volumemute')
        speak(STRINGS['en']['media_done'], lang)
    except Exception as e:
        log(f"[volume] {e!r}")

def close_window(lang='en'):
    try:
        pyautogui.hotkey('alt', 'f4')
        speak(STRINGS['en']['closed'], lang)
    except Exception as e:
        log(f"[close] {e!r}")

def type_note(text, lang='en'):
    try:
        _start_search("Sticky Notes")
        time.sleep(1.0)
        pyautogui.hotkey('ctrl', 'n')
        time.sleep(0.4)
        pyautogui.write(text, interval=0.02)
        speak(STRINGS['en']['note_done'], lang)
    except Exception as e:
        log(f"[note] {e!r}")

# ================= STEP 3: GROQ AI (free, quota-smart fallback) =================
# Local commands above run WITHOUT any API. Groq is called only when a command
# is not understood locally, or for open conversation. Key lives in .env (git-ignored).
def _load_env():
    cfg = {}
    try:
        for line in (Path(__file__).resolve().parent / ".env").read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:
        pass
    return cfg

_ENV = _load_env()
GROQ_API_KEY = _ENV.get("GROQ_API_KEY") or os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = _ENV.get("GROQ_MODEL") or os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")

# Voice: free Microsoft neural voices via edge-tts (male, clear Hindi + English).
TTS_ENGINE = (_ENV.get("TTS_ENGINE") or os.environ.get("TTS_ENGINE", "edge")).lower()
EDGE_VOICE_EN = _ENV.get("JARVIS_VOICE_EN") or os.environ.get("JARVIS_VOICE_EN", "en-IN-PrabhatNeural")
EDGE_VOICE_HI = _ENV.get("JARVIS_VOICE_HI") or os.environ.get("JARVIS_VOICE_HI", "hi-IN-MadhurNeural")
EDGE_RATE = _ENV.get("JARVIS_VOICE_RATE") or os.environ.get("JARVIS_VOICE_RATE", "+10%")

GROQ_SYSTEM_PROMPT = (
    "You are Jarvis, a Windows desktop voice assistant. The user speaks English, Hindi or Hinglish. "
    "Understand the request and reply with ONLY a JSON object, no other text.\n"
    "For a computer command use one of these actions:\n"
    '{"action":"open_app","args":{"app":"name"}}\n'
    '{"action":"play_youtube","args":{"song":"name"}}\n'
    '{"action":"play_favourite","args":{}}\n'
    '{"action":"set_favourite","args":{"song":"name"}}\n'
    '{"action":"make_report","args":{}} (installed/running apps, storage list)\n'
    '{"action":"delete_file","args":{"name":"file name"}}\n'
    '{"action":"calculate","args":{"expr":"5+3*2"}}\n'
    '{"action":"media","args":{"key":"pause|next|previous"}}\n'
    '{"action":"volume","args":{"key":"up|down|mute"}}\n'
    '{"action":"close_window","args":{}}\n'
    '{"action":"type_note","args":{"text":"note"}}\n'
    '{"action":"get_time","args":{}}\n'
    '{"action":"get_date","args":{}}\n'
    '{"action":"screenshot","args":{}}\n'
    '{"action":"wikipedia","args":{"topic":"topic"}}\n'
    '{"action":"open_website","args":{"url":"domain"}}\n'
    '{"action":"shutdown","args":{}}\n'
    '{"action":"restart","args":{}}\n'
    '{"action":"standby","args":{}}\n'
    '{"action":"offline","args":{}}\n'
    "For a question or conversation answer briefly (1-2 sentences): "
    '{"action":"reply","args":{},"say":"short answer"}\n'
    "For websites like YouTube, Google, Gmail, use open_website with the domain "
    "(e.g. youtube.com). Do NOT use open_app for websites.\n"
    "If the user asks whether you CAN do something (can you / kya tum ... kar sakte ho), "
    "actually perform it and confirm briefly, e.g. say \"Haan, YouTube khol raha hoon\".\n"
    "Reply in the SAME language and script the user used: Hindi in Devanagari if they spoke "
    "Hindi, otherwise Hinglish or English. Keep replies short, warm and natural.\n"
    "You may add a short say acknowledgment (under 12 words) to any command. "
    "Never invent actions outside this list. If unsure or unsafe, use reply."
)

def groq_ask(query):
    """Ask Groq to interpret a command / answer a question. Returns a dict or None."""
    if not GROQ_API_KEY or requests is None:
        return None
    try:
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": "Bearer " + GROQ_API_KEY, "Content-Type": "application/json"},
            json={"model": GROQ_MODEL,
                  "messages": [{"role": "system", "content": GROQ_SYSTEM_PROMPT},
                               {"role": "user", "content": query}],
                  "temperature": 0.2, "max_tokens": 200},
            timeout=15)
        if resp.status_code == 429:
            log("[groq] rate limited (daily quota)")
            speak(STRINGS['en']['ai_quota'])
            return None
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"].strip()
        m = re.search(r"\{.*\}", content, re.DOTALL)
        if m:
            try:
                return json.loads(m.group())
            except Exception:
                pass
        return {"action": "reply", "say": content}
    except Exception as e:
        log(f"[groq] error: {e!r}")
        return None

def _confirm(source, question, lang='en'):
    speak(question, lang)
    return _is_yes(take_command(source, prompt=True))

def execute_ai_action(parsed, source, lang='en'):
    """Run the action Groq chose. Returns False if Jarvis should stop."""
    action = str(parsed.get("action", "reply")).lower()
    args = parsed.get("args") or {}
    say = parsed.get("say", "")
    if say and action != "reply":
        speak(say, lang)
    if action == "reply":
        speak(say or "I'm not sure about that.", lang)
    elif action == "open_app":
        open_app("open " + str(args.get("app", "")), lang)
    elif action == "play_youtube":
        play_youtube(str(args.get("song", "")), lang)
    elif action == "play_favourite":
        play_favourite(lang)
    elif action == "set_favourite":
        set_favourite(str(args.get("song", "")), lang)
    elif action == "make_report":
        make_report(lang)
    elif action == "delete_file":
        delete_file("delete " + str(args.get("name", "")), source, lang)
    elif action == "calculate":
        calculate(str(args.get("expr", "")), lang)
    elif action == "media":
        media_key(str(args.get("key", "pause")), lang)
    elif action == "volume":
        volume_control(str(args.get("key", "mute")), lang)
    elif action == "close_window":
        close_window(lang)
    elif action == "type_note":
        type_note(str(args.get("text", "")), lang)
    elif action == "get_time":
        get_time(lang)
    elif action == "get_date":
        get_date(lang)
    elif action == "screenshot":
        take_screenshot(lang)
    elif action == "wikipedia":
        wiki_search(str(args.get("topic", "")), lang)
    elif action == "open_website":
        url = str(args.get("url", ""))
        if url:
            speak(STRINGS['en']['opening'].format(url), lang)
            wb.open(url if "://" in url else "https://" + url)
    elif action == "shutdown":
        if _confirm(source, STRINGS['en']['confirm_shutdown'], lang):
            speak(STRINGS['en']['shutdown'], lang)
            os.system("systemctl poweroff" if sys.platform != "win32" else "shutdown /s /f /t 1")
            return False
        speak(STRINGS['en']['cancelled'], lang)
    elif action == "restart":
        if _confirm(source, STRINGS['en']['confirm_restart'], lang):
            speak(STRINGS['en']['restart'], lang)
            os.system("systemctl reboot" if sys.platform != "win32" else "shutdown /r /f /t 1")
            return False
        speak(STRINGS['en']['cancelled'], lang)
    elif action == "standby":
        global _force_standby
        _force_standby = True
        speak(STRINGS['en']['standby_ok'], lang)
    elif action == "offline":
        speak(STRINGS['en']['offline'], lang)
        return False
    else:
        speak(say or STRINGS['en']['unknown'], lang)
    return True

def process_query(query, source=None):
    """Handle one command with spoken feedback. Returns False to stop Jarvis."""
    query = query.replace("you tube", "youtube")
    lang = 'fr' if any(w in query for w in ["heure", "date", "musique", "ouvre", "extinction", "redémarrage"]) else 'en'
    s = STRINGS[lang]

    # Natural-language requests / capability questions -> AI brain understands + acknowledges.
    if GROQ_API_KEY and _is_request(query):
        parsed = groq_ask(query)
        if parsed is not None:
            return execute_ai_action(parsed, source, lang)

    # --- in-app control (checked first) ---
    if any(w in query for w in ["pause", "resume", "next song", "previous song", "next track",
                                  "previous track", "stop music", "pause music", "gaana band", "gana band"]):
        action = "next" if "next" in query else "previous" if "previous" in query else "pause"
        media_key(action, lang)
    elif any(w in query for w in ["volume up", "volume down", "volume badhao", "volume kam", "mute",
                                    "unmute", "sound up", "sound down", "awaaz badhao", "awaaz kam"]):
        action = "up" if ("up" in query or "badhao" in query) else "down" if ("down" in query or "kam" in query) else "mute"
        volume_control(action, lang)
    elif any(w in query for w in ["calculate", "kitna hota", "hisab", "how much is"]):
        expr = re.split(r"\b(?:calculate|kitna hota hai|kitna hota|hisab|how much is)\b", query, 1)[-1]
        calculate(expr, lang)
    elif any(w in query for w in ["close this", "close window", "close app", "close it", "band karo", "isko band"]):
        close_window(lang)
    elif any(w in query for w in ["write note", "note likho", "take note", "sticky note"]):
        text = re.split(r"\b(?:write note|note likho|take note|sticky note)\b", query, 1)[-1].strip()
        type_note(text, lang)
    # --- Step 2 commands ---
    elif "favourite song is" in query or "favorite song is" in query:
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
    elif query.strip() in ("open youtube", "youtube kholo", "ouvre youtube"):
        speak(s['opening'].format("YouTube"), lang); wb.open("youtube.com"); speak(s['done'], lang)
    elif query.strip() in ("open google", "google kholo", "ouvre google"):
        speak(s['opening'].format("Google"), lang); wb.open("google.com"); speak(s['done'], lang)
    elif any(w in query for w in ["open", "kholo", "khol", "launch", "start"]):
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
    elif any(w in query for w in ["capture", "screenshot"]):
        speak(s['taking_screenshot'], lang)
        take_screenshot(lang)
    elif "extinction" in query or "shutdown" in query:
        if _confirm(source, STRINGS['en']['confirm_shutdown'], lang):
            speak(s['shutdown'], lang)
            os.system("systemctl poweroff" if sys.platform != "win32" else "shutdown /s /f /t 1")
            return False
        speak(STRINGS['en']['cancelled'], lang)
    elif "redémarrage" in query or "restart" in query:
        if _confirm(source, STRINGS['en']['confirm_restart'], lang):
            speak(s['restart'], lang)
            os.system("systemctl reboot" if sys.platform != "win32" else "shutdown /r /f /t 1")
            return False
        speak(STRINGS['en']['cancelled'], lang)
    elif any(w in query for w in ["offline"]):
        speak(s['offline'], lang)
        return False
    elif "joke" in query:
        try:
            speak(pyjokes.get_joke(), lang)
        except Exception:
            speak("Why do programmers prefer dark mode? Because light attracts bugs!", lang)
    elif any(w in query for w in ["how are you", "kaise ho", "kaisa hai"]):
        speak("I'm doing great, ready to help!", lang)
    elif any(w in query for w in ["who are you", "your name", "tum kaun", "tumhara naam"]):
        speak("I'm " + load_name() + ", your desktop voice assistant.", lang)
    elif any(w in query for w in ["thank you", "thanks", "shukriya", "dhanyavad"]):
        speak("You're welcome!", lang)
    else:
        parsed = groq_ask(query)
        if parsed is not None:
            return execute_ai_action(parsed, source, lang)
        if not GROQ_API_KEY:
            speak(STRINGS['en']['ai_setup'], lang)
        else:
            speak(s['unknown'], lang)
    return True

def listen_loop(source):
    """Wake-word listening: 'OK Jarvis' activates, 'quiet' stops speech, 'offline' exits."""
    global _pending, _force_standby
    timeouts = 0
    hinted = False
    active_until = 0.0
    while True:
        active = time.time() < active_until
        if _pending:  # a command captured while Jarvis was talking (barge-in)
            query = _pending
            _pending = None
        else:
            query = take_command(source, prompt=active)
        if not query:
            timeouts += 1
            if active and timeouts >= 5 and not hinted:
                speak(STRINGS['en']['hear_hint'])
                hinted = True
            continue
        timeouts = 0
        if is_quiet(query):  # stop talking, keep listening (no wake word needed)
            speak(STRINGS['en']['quiet_ok'])
            continue
        if is_standby(query):  # quit/exit: stop listening but stay alive
            active_until = 0.0
            speak(STRINGS['en']['standby_ok'])
            continue
        if is_offline(query):  # only 'offline' fully stops Jarvis
            speak(STRINGS['en']['offline'])
            return False
        if REQUIRE_WAKE_WORD:
            if has_wake(query):
                active_until = time.time() + ACTIVE_WINDOW
                cmd = strip_wake(query)
                if not cmd:
                    speak(STRINGS['en']['yes_listening'])
                    continue
                query = cmd
            elif time.time() < active_until:
                pass  # inside the active window: accept a direct command
            else:
                log(f"[mic] (no wake word, ignored) {query}")
                continue
        if not process_query(query, source):
            return False
        if _force_standby:  # AI chose standby: stay silent, wait for wake word
            _force_standby = False
            active_until = 0.0
            continue
        active_until = time.time() + ACTIVE_WINDOW
        beep()  # your turn again

def main():
    log(f"[start] python {sys.version.split()[0]} at {sys.executable}")
    greeted = False
    while True:
        try:
            with sr.Microphone() as source:
                global _mic_source
                _mic_source = source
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
