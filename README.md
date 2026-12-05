# Jarvis Desktop Voice Assistant🔥

<img src="https://giffiles.alphacoders.com/212/212508.gif" alt="">

**Have you ever wondered how cool it would be to have your own assistant? Imagine how easier it would be doing Wikipedia searches without opening web browsers, and performing many other daily tasks like playing music with the help of a single voice command, opening different browsers in just a voice command.**

**This project is simple desktop voice assistant built with python named as “Jarvis Desktop Voice Assistant”. This project is fully completed and error free. It was compiled in VS Code Editor.**

**🔸 Let's be honest, it's not as intelligent as in the movie, but it can do a lot of cool things and automate your daily tasks you do on your personal computers/laptops.**

## 📌Built with

<code><img height="30" src="https://raw.githubusercontent.com/github/explore/80688e429a7d4ef2fca1e82350fe8e3517d3494d/topics/python/python.png"></code>

## 📌 Features

Jarvis is now more powerful and bilingual! Some of its key features include:

- **Bilingual Support (FR/EN)**: Native ability to understand and respond in both French and English.
- **Cross-Platform**: Fully compatible with Linux (Fedora, Ubuntu/Debian) and Windows.
- **Greet User**: Greets you based on the time of day.
- **Time & Date**: Tells you the current time and date in the chosen language.
- **System Control**: Restart or Shut down your system via voice commands.
- **Web Browsing**: Open YouTube, Google, or any website.
- **Wikipedia**: Search for information and get a voice summary.
- **Entertainment**: Play music from your local library or tell jokes.
- **Productivity**: Take screenshots and save notes.

## 🎙️ Voice Commands

**Wake word:** say **"OK Jarvis"** (or just "Jarvis") to activate — like "OK Google". For 20 seconds
after that you can give commands directly. English, Hindi and Hinglish all work.

**Control words (no wake word needed):**
- **"quiet"** / "chup" → Jarvis stops talking and listens to you
- **"quit"** / "exit" → Jarvis **pauses** (stops listening) but stays running — say "OK Jarvis" to wake it again
- **"offline"** → the only word that fully shuts Jarvis down
- While Jarvis is speaking a long answer, just speak — it stops and takes your new command (change/cancel mid-task)

| Say | What happens |
|---|---|
| `ok jarvis` | "Yes? I'm listening." — then give your command |
| `open notepad` / `open cmd` / `open calculator` / `open chrome` / `open paint` | Opens that app |
| `open 3d viewer` / `alarms` / `camera` / `calendar` / `copilot` / `cortana` | Opens Windows apps |
| `open groove music` / `maps` / `mail` / `microsoft store` / `photos` / `phone link` | More Windows apps |
| `open spotify` / `sticky notes` / `voice recorder` / `tips` / `lively wallpaper` | Store / desktop apps |
| `open <any app name>` | Finds and opens it via Windows Start search |
| `calculate 5 plus 3` / `kitna hota hai 12 times 4` | Speaks the answer |
| `pause` / `next song` / `previous song` | Controls music in any player |
| `volume up` / `volume down` / `mute` | System volume |
| `close this window` / `band karo` | Closes the active window |
| `write note buy milk` / `note likho ...` | Types it into Sticky Notes |
| `open file explorer` / `open settings` / `open task manager` | Opens Windows tools |
| `play kesariya on youtube` | Finds the song and **auto-plays** it on YouTube |
| `open youtube and play tu jana na piya` | Opens YouTube and plays the song |
| `my favourite song is tu jana na piya` | Saves your favourite song |
| `play my favourite song` | Plays the saved favourite |
| `make a list` / `list banao` / `kitne app install kiye` | Builds a report: installed apps + running apps + storage usage, saves it to your Desktop and opens it |
| `how much storage is used` / `kaun sa app khola hai` | Same system report |
| `delete notes.txt` / `notes file delete karo` | Finds the file, **asks yes/no**, then moves it to the Recycle Bin (safe). Asks to retry if it's locked |
| `time` / `date` / `screenshot` / `wikipedia <topic>` | Classic helpers |
| `open youtube` / `open google` / `open gmail` | Opens the site in your browser |
| `quit` / `exit` / `so jao` | Pauses listening (stays running, silent) — say "OK Jarvis" to wake |
| `offline` | The only word that fully stops Jarvis |

> ⚠️ `shutdown` / `restart` now ask "are you sure? say yes or no" first. File delete always asks for confirmation and uses the Recycle Bin, so nothing is lost permanently.

## 🧠 Groq AI — free, natural language (Step 3)

Jarvis understands **English, Hindi and Hinglish** naturally using Groq's free AI. It is
**quota-smart**: all the normal commands above run locally with **zero API calls**; Groq is
only called when a command isn't understood locally or you ask a question / chat.

**Free model used:** `openai/gpt-oss-20b` (fast, completely free, no credit card). Free tier is
about **1,000 requests/day** — plenty, since most commands never touch the API.

### Setup (one time)
1. Go to **[console.groq.com/keys](https://console.groq.com/keys)** and sign in (Google/GitHub).
2. Click **Create API Key**, copy it (starts with `gsk_...`).
3. In the `Jarvis` folder, copy `.env.example` to a new file named **`.env`** and paste your key:
   ```
   GROQ_API_KEY=gsk_your_key_here
   GROQ_MODEL=openai/gpt-oss-20b
   ```
4. Run Jarvis. The key stays only on your PC — `.env` is git-ignored and never uploaded.

Now you can say things like:
- `jarvis notepad kholo aur cmd bhi` (Hinglish, multi-step)
- `jarvis bhai mausam kaisa hai` / `jarvis tell me a fun fact`
- `jarvis meri favourite song bajao`
- `jarvis 12 guna 8 kitna hota hai`

**Natural requests are understood, not searched.** If you ask *"can you open YouTube for me?"*
or *"kya tum mere liye YouTube khol sakte ho?"*, Jarvis answers **"Haan…"** and actually opens
YouTube in your browser — it no longer types your sentence into Windows/Google search.
Sites like YouTube, Google, Gmail, Instagram, Amazon, etc. always open in the browser.

Without a key, Jarvis still does every local command (and opens websites); it just can't do
open-ended AI chat.

## 🔊 Voice — clear male Hindi + English (free)

Jarvis speaks with **free Microsoft neural voices** (via `edge-tts`): a natural **male** voice
that reads **Hindi (Devanagari)** clearly and Indian-English smoothly — no more robotic,
hard-to-understand Hindi.

- Hindi reply → `hi-IN-MadhurNeural` (male)
- English / Hinglish reply → `en-IN-PrabhatNeural` (male)

**Smooth & fast:** the reply is synthesized in a pipeline — the first part starts speaking
right away while the next part is prepared in the background, so speech is **continuous**
(no ruk-ruk / gaps) and starts quickly. Saying **"quiet" / "quit" / "offline"** still stops it
mid-sentence.

Needs internet for the neural voice. If it's unavailable, Jarvis automatically falls back to
the built-in offline Windows voice, so it never goes silent. You can change the voice in
`Jarvis/.env`:

```
TTS_ENGINE=edge                 # edge (neural) or pyttsx3 (offline only)
JARVIS_VOICE_EN=en-IN-PrabhatNeural   # or en-US-AndrewMultilingualNeural / en-US-GuyNeural
JARVIS_VOICE_HI=hi-IN-MadhurNeural
JARVIS_VOICE_RATE=+10%          # snappy default; +0% normal, +20% faster
```

> Install the new voice dependency once: `.venv\Scripts\python.exe -m pip install -r requirements.txt`

## 📌 Key Advantages

Why choose this version of Jarvis?

1.  **Seamless Bilingualism**: No need to manually switch languages. Jarvis detects the intent and adapts its voice and vocabulary dynamically.
2.  **Linux Ready**: Optimized for modern Linux environments using `systemctl` for power management and `xdg-open` for media.
3.  **Modular Architecture**: Built with a centralized translation system (`STRINGS` dictionary), making it extremely easy to add new languages or modify existing ones.
4.  **Zero-Latency Logic**: Optimized command handling replacing complex decision trees with a lean, mapping-based approach.
5.  **Clean & Maintainable**: Refactored according to NASA-inspired coding standards for maximum reliability.

## Requirements

Python 3.10 – 3.13 (3.12 recommended)

> ⚠️ Avoid Python 3.14+: PyAudio's prebuilt Windows wheels are only available up to Python 3.13. On newer versions pip tries to compile from source and fails without Visual C++ Build Tools.

## 📌Installation

1. **Fork The Repository**
   - Click the "Fork" button on the top right corner of the repository page.

2. **Clone The Repository**
   - Clone the forked repository to your local machine:
     ```bash
     git clone <URL>
     cd Jarvis-Desktop-Voice-Assistant
     ```

3.  **Create and Activate a Virtual Environment**
     - Create a virtual environment:
     ```bash
     python -m venv .venv
     ```
   - Activate the virtual environment:
     - For Windows:
       ```bash
       .venv\Scripts\activate
       ```
     - For macOS/Linux:
       ```bash
       source .venv/bin/activate
       ```
   - This activates the virtual environment and should look like `(venv) directory/of/your/project>`

### 4. Install Requirements

- Install all the requirements given in **[requirements.txt](https://github.com/kishanrajput23/Jarvis-Desktop-Voice-Assistant/blob/main/requirements.txt)** by running the command `pip install -r requirements.txt`

### 5. System Prerequisites (Linux Only)

Before running Jarvis on Linux, you need to install some system dependencies:

- **For Ubuntu/Debian:**
  ```bash
  sudo apt-get install -y python3-tk python3-dev scrot
  ```
- **For Fedora:**
  ```bash
  sudo dnf install -y python3-tkinter python3-devel scrot
  ```

### 6. Install PyAudio (microphone support)
   - On Windows with Python 3.10–3.13, a prebuilt wheel installs directly:
     ```bash
     pip install pyaudio
     ```
   - On Linux, install the PortAudio headers first, then PyAudio:
     ```bash
     sudo apt-get install -y portaudio19-dev   # Ubuntu/Debian
     pip install pyaudio
     ```
   - If pip tries to build from source and asks for "Microsoft Visual C++ 14.0", your Python is too new (3.14+). Install Python 3.12 and recreate the virtual environment with it.

6. **Run the Assistant**
  - Run the main script:
    ```bash
    python jarvis.py
    ```
  - Now Enjoy with your own assistant !!!!

7. **Deactivate the Virtual Environment**
   - After you're done, deactivate the virtual environment:
     ```bash
     deactivate
     ```

## 📌Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.

## 📌Author

👤 **Kishan Kumar Rai**

- Twitter: [@kishan_rajput23](https://twitter.com/kishan_rajput23)
- Github: [@kishanrajput23](https://github.com/kishanrajput23)
- LinkedIn: [@kishan-kumar-rai](https://linkedin.com/in/kishan-kumar-rai-23112000)

## 📌Show your support

Please ⭐️ this repository if this project helped you!

## 📌License

This project is [MIT](https://choosealicense.com/licenses/mit/) licensed.

## 📌Learning Resources to Extend This Project

To build this project further and enhance its capabilities, a strong understanding of the following areas is recommended:

### 🐍 Python Fundamentals
Python is the core language behind this project. A solid grasp of syntax, control flow, functions, and error handling will help you modify and extend the assistant’s functionality.  
👉 [Python Programming Course](https://www.mygreatlearning.com/academy/premium/master-python-programming)

### 🎙️ Voice Processing & NLP
Voice commands are processed using speech and text-based techniques. Understanding Natural Language Processing (NLP) concepts such as tokenization and text analysis can help improve voice interaction.  
👉 [Introduction to NLP](https://www.mygreatlearning.com/academy/learn-for-free/courses/introduction-to-natural-language-processing)

### 🤖 Intelligence & Generative AI
Currently, the assistant follows predefined logic. By integrating Generative AI concepts, it can be enhanced into a conversational assistant capable of generating intelligent responses and performing web-based tasks.  
👉 [Introduction to Generative AI](https://www.mygreatlearning.com/academy/premium/master-generative-ai)

### 👁️ Computer Vision
To make the assistant more advanced, computer vision can be introduced for features like face detection and gesture control. Learning image and video processing fundamentals is a good starting point.  
👉 [Computer Vision Essentials](https://www.mygreatlearning.com/academy/learn-for-free/courses/computer-vision-essentials)

### 📄 Related Reading
For a conceptual overview of building voice assistants in Python, you can refer to this article: [CLICK HERE](https://www.mygreatlearning.com/blog/jarvis-desktop-assistant-python-project/)

---

> *Some learning resources mentioned above are shared as part of an educational collaboration.*
