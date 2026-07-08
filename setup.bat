@echo off
:: ============================================================
::  Atlas AI Assistant — Windows Setup Script
::  Run once to install all dependencies
:: ============================================================

title Atlas AI Assistant — Setup
color 0B

echo.
echo  ===============================================
echo   ATLAS AI ASSISTANT — SETUP
echo  ===============================================
echo.

:: Check Python version
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found. Install Python 3.10+ from python.org
    pause
    exit /b 1
)

echo  [1/5] Upgrading pip...
python -m pip install --upgrade pip --quiet

echo  [2/5] Installing core dependencies...
pip install SpeechRecognition PyAudio edge-tts pygame pyttsx3 --quiet

echo  [3/5] Installing AI libraries...
pip install google-generativeai python-dotenv --quiet

echo  [4/5] Installing system automation libraries...
pip install pyautogui Pillow pycaw comtypes colorama --quiet

echo  [5/5] Optional: OpenAI (skip if no OpenAI key)...
pip install openai --quiet 2>nul

echo.
echo  ===============================================
echo   SETUP COMPLETE
echo  ===============================================
echo.
echo  NEXT STEPS:
echo  1. Open config.env in Notepad
echo  2. Replace 'your_gemini_api_key_here' with your real Gemini key
echo     Get one FREE at: https://aistudio.google.com/app/apikey
echo  3. Run Atlas:  run.bat  (or: python main.py)
echo.

:: Check if config.env has been filled in
findstr /C:"your_gemini_api_key_here" config.env >nul 2>&1
if not errorlevel 1 (
    echo  [WARNING] config.env still has placeholder key — Atlas will run in offline mode.
    echo  Edit config.env and add your Gemini API key for full AI features.
    echo.
)

pause
