import datetime
import os
import random
import subprocess
import sys
import traceback
import time
import webbrowser as wb
from pathlib import Path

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
        'hear_hint': "I am still listening. If I miss you, speak a little closer to the microphone after the beep."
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

def process_query(query):
    """Handle one command with spoken feedback. Returns False to stop Jarvis."""
    query = query.replace("you tube", "youtube")
    lang = 'fr' if any(w in query for w in ["heure", "date", "musique", "ouvre", "extinction", "redémarrage"]) else 'en'
    s = STRINGS[lang]

    if any(w in query for w in ["heure", "time"]):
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
        if not process_query(query):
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
