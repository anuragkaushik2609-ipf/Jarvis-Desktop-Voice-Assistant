import datetime
import os
import random
import subprocess
import sys
import traceback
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
STT_LANGUAGES = ["en-IN", "fr-FR"]  # tried in order; put "fr-FR" first if you mainly speak French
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
        'repeat': "Je n'ai pas bien entendu. Répétez, s'il vous plaît.",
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
        'repeat': "I couldn't hear that properly. Please say it again.",
        'net_error': "I can't reach the speech service. Please check your internet connection.",
        'unknown': "Sorry, I don't know that command yet.",
        'mic_error': "Microphone not found. Please check your mic.",
        'hear_hint': "I am still listening. If I miss you, speak a little closer to the microphone after the beep."
    }
}

# TTS INIT (lazy: created on first speak, inside the crash guard)
engine = None
VOICE_MAP = {'fr': None, 'en': None}

def init_tts():
    global engine
    engine = pyttsx3.init()
    voices = engine.getProperty('voices')
    for voice in voices:
        v_lang = str(voice.languages).lower()
        if "fr-fr" in v_lang or "french" in voice.name.lower():
            VOICE_MAP['fr'] = voice.id
        if "en-us" in v_lang or "english" in voice.name.lower():
            VOICE_MAP['en'] = voice.id
    engine.setProperty('rate', 170)
    engine.setProperty('volume', 1)
    log(f"[tts] initialized ({len(voices)} voices found)")

def set_voice(lang):
    if VOICE_MAP.get(lang):
        engine.setProperty('voice', VOICE_MAP[lang])

# One recognizer for the whole session: its noise threshold stays calibrated
# and keeps adapting, instead of resetting on every command.
recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = True
recognizer.pause_threshold = 1.0
recognizer.non_speaking_duration = 0.6
recognizer.dynamic_energy_adjustment_ratio = 1.2

# CORE FUNCTIONS
def speak(text, lang='en'):
    global engine
    log(f"[jarvis] {text}")
    try:
        if engine is None:
            init_tts()
        set_voice(lang)
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        log(f"[tts] error: {e!r} - reinitializing")
        # Re-init once if the TTS engine got stuck, so Jarvis never stays mute.
        try:
            engine = None
            init_tts()
            set_voice(lang)
            engine.say(text)
            engine.runAndWait()
        except Exception as e2:
            log(f"[tts] failed again: {e2!r}")

def beep(freq=880, ms=150):
    """Short cue meaning: Jarvis is listening, your turn to speak."""
    if winsound:
        try:
            winsound.Beep(freq, ms)
        except RuntimeError:
            pass
    else:
        log("\a")

def setup_mic():
    """One-time calibration at startup so soft speech is picked up later."""
    speak(STRINGS['en']['calibrating'])
    with sr.Microphone() as source:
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
    speak(STRINGS[lang]['welcome'], lang)
    hour = datetime.datetime.now().hour
    if 4 <= hour < 12: key = 'morning'
    elif 12 <= hour < 18: key = 'afternoon'
    elif 18 <= hour < 24: key = 'evening'
    else: key = 'night'
    speak(STRINGS[lang][key], lang)
    name = load_name()
    speak(STRINGS[lang]['service'].format(name), lang)

def take_screenshot(lang='en'):
    pictures = Path.home() / "Pictures"
    pictures.mkdir(parents=True, exist_ok=True)
    path = pictures / "screenshot.png"
    pyautogui.screenshot().save(str(path))
    speak(STRINGS[lang]['screenshot'].format(path), lang)

def take_command():
    try:
        with sr.Microphone() as source:
            log(f"[mic] {STRINGS['en']['listening']}")
            try:
                audio = recognizer.listen(source, timeout=LISTEN_TIMEOUT, phrase_time_limit=PHRASE_LIMIT)
            except sr.WaitTimeoutError:
                log("[mic] silence (nothing captured)")
                return None
    except OSError:
        speak(STRINGS['en']['mic_error'])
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

def main():
    log(f"[start] python {sys.version.split()[0]} at {sys.executable}")
    try:
        setup_mic()
    except OSError:
        log("[error] No microphone found. Check your mic and try again.")
        speak(STRINGS['en']['mic_error'])
        sys.exit(1)

    wish_me('en')
    speak(STRINGS['en']['ready'])
    beep()
    timeouts = 0
    hinted = False
    while True:
        query = take_command()
        if not query:
            timeouts += 1
            if timeouts >= 5 and not hinted:
                speak(STRINGS['en']['hear_hint'])
                hinted = True
            continue
        timeouts = 0
        if not process_query(query):
            break
        beep()  # your turn again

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
