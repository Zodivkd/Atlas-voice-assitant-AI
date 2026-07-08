# 🤖 Atlas — AI Desktop Assistant for Windows 11

A fully functional, voice-controlled AI desktop assistant built in Python.
Understands natural speech, executes real Windows tasks, and responds with
high-quality neural voice output — all running locally on your machine.

---

## ✨ Features

| Feature | Detail |
|---|---|
| 🎤 Voice Input | Continuous listening via microphone (Google STT online / Sphinx offline) |
| 🗣️ Voice Output | Microsoft Azure Neural TTS via `edge-tts` (natural sounding) |
| 🧠 AI Brain | Google Gemini 2.0 Flash (primary) + OpenAI GPT-3.5 (fallback) |
| ⚙️ System Tasks | Open/close apps, websites, volume, screenshots, shutdown, lock |
| 🌐 Web Automation | Google search, open any website by name |
| 💾 Memory | Remembers your name, voice preference, frequent apps (JSON) |
| 📴 Offline Mode | Basic commands work without internet or API key |
| 🔊 Wake Word | Say **"Hey Atlas"** to activate |

---

## 📁 Project Structure

```
atlas_assistant/
├── main.py              ← Entry point + main loop
├── voice_input.py       ← Microphone capture + speech-to-text
├── voice_output.py      ← Text-to-speech (edge-tts + pyttsx3 fallback)
├── ai_engine.py         ← Gemini / OpenAI API integration
├── command_handler.py   ← Intent classification + routing
├── system_actions.py    ← Windows OS automation
├── memory.py            ← Persistent JSON memory
├── config.env           ← API keys (YOU MUST EDIT THIS)
├── requirements.txt     ← Python dependencies
├── setup.bat            ← One-click Windows installer
└── run.bat              ← One-click launcher
```

---

## 🚀 Quick Start (Windows 11)

### Step 1 — Prerequisites

- Python 3.10 or newer → [python.org/downloads](https://python.org/downloads)
- A working microphone
- Internet connection (for AI features)

### Step 2 — Install Dependencies

Double-click **`setup.bat`**, or run in a terminal:

```bat
pip install -r requirements.txt
```

> **PyAudio note**: If PyAudio fails to install, download the correct `.whl`
> for your Python version from [pypi.org/project/PyAudio](https://pypi.org/project/PyAudio/)
> and install with:
> ```
> pip install PyAudio‑0.2.14‑cpXX‑cpXX‑win_amd64.whl
> ```

### Step 3 — Get a Free Gemini API Key

1. Visit [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
2. Sign in with your Google account
3. Click **Create API Key** → copy it

**Free tier limits:** 60 requests/minute, 1,500 requests/day — more than enough for personal use.

### Step 4 — Configure API Keys

Open `config.env` in Notepad and replace the placeholder:

```env
GEMINI_API_KEY=AIzaSy...your_real_key_here...
```

Save the file.

### Step 5 — Run Atlas

Double-click **`run.bat`**, or:

```bat
python main.py
```

---

## 🎤 Voice Commands Reference

### System Control

| Say | Action |
|---|---|
| `"Open Chrome"` | Launches Google Chrome |
| `"Open VS Code"` | Launches Visual Studio Code |
| `"Open Notepad"` | Launches Notepad |
| `"Open Task Manager"` | Opens Task Manager |
| `"Close Notepad"` | Closes the app |
| `"Take a screenshot"` | Saves PNG to Desktop |
| `"Volume up"` / `"Volume down"` | Adjusts system volume by 10% |
| `"Mute"` | Toggles mute |
| `"Lock screen"` | Locks the PC |
| `"Shutdown"` | Asks for confirmation, then shuts down |
| `"Restart"` | Asks for confirmation, then restarts |

### Web & Search

| Say | Action |
|---|---|
| `"Open YouTube"` | Opens youtube.com |
| `"Open Gmail"` | Opens mail.google.com |
| `"Search Python tutorials"` | Google search |
| `"Search for news today"` | Google search |
| `"Go to github.com"` | Opens that URL |

### Time & Date

| Say | Action |
|---|---|
| `"What's the time?"` | Speaks current time |
| `"What's today's date?"` | Speaks current date |

### Memory & Settings

| Say | Action |
|---|---|
| `"My name is Arush"` | Remembers your name |
| `"What's my name?"` | Recalls your name |
| `"Female voice"` | Switches to female TTS voice |
| `"Male voice"` | Switches to male TTS voice |
| `"Speak slower"` / `"Speak faster"` | Adjusts speech speed |
| `"Forget everything"` | Clears all memory |

### AI Queries (requires internet + API key)

| Say | Action |
|---|---|
| `"What is machine learning?"` | Gemini answers |
| `"Write a Python function to sort a list"` | Code help |
| `"Tell me a joke"` | Entertainment |
| `"Explain quantum computing"` | Any question |
| `"Reset conversation"` | Clears AI chat context |

### Meta

| Say | Action |
|---|---|
| `"Help"` | Lists capabilities |
| `"Atlas status"` | Shows AI / memory status |
| `"Toggle wake word"` | Switches between wake-word and always-on mode |
| `"Goodbye"` / `"Exit"` | Shuts Atlas down |

---

## ⚙️ Configuration

### Wake Word Mode (default: ON)

Atlas listens for **"Hey Atlas"** before activating.  
Say `"Toggle wake word"` to switch to **always-on** mode (listens continuously).

### Voice Gender

- Say `"Female voice"` or `"Male voice"` — saved to `memory.json`
- Or set in `config.env`: `ATLAS_VOICE=female`

### Speed

Say `"Speak slower"`, `"Speak faster"`, or `"Normal speed"`.

---

## 🏗️ Architecture

```
User speaks
    │
    ▼
voice_input.py          ← Captures audio, runs speech-to-text
    │
    ▼
command_handler.py      ← Classifies intent using regex patterns
    │
    ├──► system_actions.py   ← OS commands (open app, volume, etc.)
    │
    ├──► ai_engine.py        ← Gemini / OpenAI API call
    │
    └──► memory.py           ← Store/recall user data
    │
    ▼
voice_output.py         ← edge-tts → MP3 → pygame playback
    │
    ▼
User hears response     ← Loop continues
```

---

## 🛠️ Troubleshooting

### "No microphone available"
- Check Windows Settings → Privacy → Microphone → allow apps
- Try a different USB port for your microphone
- Run `python -c "import speech_recognition as sr; print(sr.Microphone.list_microphone_names())"` to list devices

### "PyAudio install failed"
- Install [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
- Or download the pre-built wheel from [PyPI](https://pypi.org/project/PyAudio/)

### "Gemini API error"
- Check your key is correct in `config.env`
- Verify you have internet access
- Atlas automatically falls back to offline mode

### "edge-tts not working"
- Requires internet (streams audio from Microsoft servers)
- Atlas falls back to `pyttsx3` (offline Windows SAPI voices)

### Volume commands not working
- `pycaw` requires Windows — make sure you're not in a VM without audio
- Fallback uses `pyautogui` key presses — ensure no other app captures media keys

---

## 📋 Memory File

`memory.json` is auto-created in the project folder:

```json
{
  "name": "Arush",
  "preferred_voice": "male",
  "wake_word_mode": true,
  "frequent_apps": {
    "chrome": 12,
    "vs code": 8,
    "youtube": 5
  },
  "history": [ ... ],
  "created_at": "2025-01-01T10:00:00"
}
```

Delete this file to reset all memory.

---

## 🔐 Security Notes

- API keys are stored in `config.env` — **never commit this file to Git**
- Add `config.env` and `memory.json` to your `.gitignore` if sharing code
- Atlas does not send your conversation to any third party beyond the AI API you configure

---

## 📦 License

MIT — free for personal use.
