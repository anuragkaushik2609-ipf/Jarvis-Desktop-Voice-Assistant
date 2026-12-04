import datetime
import os
import random
import subprocess
import sys
import webbrowser as wb
from pathlib import Path

import pyjokes
import pyautogui
import pyttsx3
import speech_recognition as sr
import wikipedia

try:
    import winsound  # Windows-only: short beep = "your turn to speak"
except ImportError:
    winsound = None

# AUDIO SETTINGS
STT_LANGUAGES = ["en-IN", "fr-FR"]  # tried in order; put "fr-FR" first if you mainly speak French
ENERGY_SENSITIVITY = 0.9  # lower = more sensitive to soft speech (0.5 - 1.0)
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
        'mic_error': "Micro introuvable. Vérifiez votre microphone."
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
        'mic_error': "Microphone not found. Please check your mic."
    }
}

# INIT
engine = pyttsx3.init()
voices = engine.getProperty('voices')
VOICE_MAP = {'fr': None, 'en': None}

for voice in voices:
    v_lang = str(voice.languages).lower()
    if "fr-fr" in v_lang or "french" in voice.name.lower():
        VOICE_MAP['fr'] = voice.id
    if "en-us" in v_lang or "english" in voice.name.lower():
        VOICE_MAP['en'] = voice.id

def set_voice(lang):
    if VOICE_MAP.get(lang):
        engine.setProperty('voice', VOICE_MAP[lang])

engine.setProperty('rate', 170)
engine.setProperty('volume', 1)

# One recognizer for the whole session: its noise threshold stays calibrated
# and keeps adapting, instead of resetting on every command.
recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = True
recognizer.pause_threshold = 0.8
recognizer.non_speaking_duration = 0.5

# CORE FUNCTIONS
def speak(text, lang='en'):
    global engine
    print(f"[jarvis] {text}")
    try:
        set_voice(lang)
        engine.say(text)
        engine.runAndWait()
    except Exception:
        # Re-init once if the TTS engine got stuck, so Jarvis never stays mute.
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 170)
            engine.setProperty('volume', 1)
            set_voice(lang)
            engine.say(text)
            engine.runAndWait()
        except Exception:
            pass  # text is still printed on the console

def beep(freq=880, ms=150):
    """Short cue meaning: Jarvis is listening, your turn to speak."""
    if winsound:
        try:
            winsound.Beep(freq, ms)
        except RuntimeError:
            pass
    else:
        print("\a", end="", flush=True)

def setup_mic():
    """One-time calibration at startup so soft speech is picked up later."""
    speak(STRINGS['en']['calibrating'])
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=CALIBRATION_SECONDS)
    recognizer.energy_threshold = max(120, recognizer.energy_threshold * ENERGY_SENSITIVITY)
    print(f"[mic] calibrated, energy threshold = {recognizer.energy_threshold:.0f}")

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
    print(f"[{lang}] {timer}")

def get_date(lang='en'):
    now = datetime.datetime.now()
    speak(STRINGS[lang]['date'], lang)
    date_str = f"{now.day} {now.strftime('%B')} {now.year}"
    speak(date_str, lang)
    print(f"[{lang}] {date_str}")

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
            print(f"[mic] {STRINGS['en']['listening']}")
            try:
                audio = recognizer.listen(source, timeout=LISTEN_TIMEOUT, phrase_time_limit=PHRASE_LIMIT)
            except sr.WaitTimeoutError:
                return None  # silence: keep waiting quietly, no spam
    except OSError:
        speak(STRINGS['en']['mic_error'])
        return None

    print(f"[mic] {STRINGS['en']['recognizing']}")
    for lang_code in STT_LANGUAGES:
        try:
            query = recognizer.recognize_google(audio, language=lang_code)
            print(f"[you] ({lang_code}) {query}")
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

# MAIN
if __name__ == "__main__":
    try:
        setup_mic()
    except OSError:
        print("[error] No microphone found. Check your mic and try again.")
        speak(STRINGS['en']['mic_error'])
        sys.exit(1)

    wish_me('en')
    speak(STRINGS['en']['ready'])
    beep()
    try:
        while True:
            query = take_command()
            if not query:
                continue
            if not process_query(query):
                break
            beep()  # your turn again
    except KeyboardInterrupt:
        print("\nBye!")
