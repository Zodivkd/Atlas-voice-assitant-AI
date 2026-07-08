"""
system_actions.py — Windows System Automation
===============================================
All real OS interactions live here, isolated from the AI and voice layers.

Capabilities:
  - Open / close applications
  - Open websites
  - Google search
  - Screenshot capture
  - Volume control (pycaw preferred, pyautogui fallback)
  - System power (shutdown / restart / lock / sleep)
  - Time & date
"""

import ctypes
import datetime
import logging
import os
import subprocess
import webbrowser

logger = logging.getLogger("Atlas.SystemActions")

# ── App name → executable mapping ─────────────────────────────────────────────
APP_MAP: dict[str, str] = {
    # Browsers
    "chrome":            "chrome.exe",
    "google chrome":     "chrome.exe",
    "firefox":           "firefox.exe",
    "mozilla firefox":   "firefox.exe",
    "edge":              "msedge.exe",
    "microsoft edge":    "msedge.exe",
    "brave":             "brave.exe",
    "opera":             "opera.exe",

    # Microsoft Office / productivity
    "word":              "winword.exe",
    "excel":             "excel.exe",
    "powerpoint":        "powerpnt.exe",
    "outlook":           "outlook.exe",
    "onenote":           "onenote.exe",
    "teams":             "ms-teams.exe",
    "microsoft teams":   "ms-teams.exe",

    # Dev tools
    "vs code":           "code",
    "visual studio code":"code",
    "vscode":            "code",
    "visual studio":     "devenv.exe",
    "cmd":               "cmd.exe",
    "command prompt":    "cmd.exe",
    "powershell":        "powershell.exe",
    "windows terminal":  "wt.exe",
    "notepad":           "notepad.exe",
    "notepad++":         "notepad++.exe",

    # System tools
    "task manager":      "taskmgr.exe",
    "file explorer":     "explorer.exe",
    "explorer":          "explorer.exe",
    "control panel":     "control.exe",
    "settings":          "ms-settings:",
    "registry":          "regedit.exe",
    "paint":             "mspaint.exe",
    "snipping tool":     "snippingtool.exe",
    "calculator":        "calc.exe",
    "calendar":          "outlookcal:",

    # Entertainment / communication
    "spotify":           "spotify.exe",
    "discord":           "discord.exe",
    "steam":             "steam.exe",
    "vlc":               "vlc.exe",
    "zoom":              "zoom.exe",
    "whatsapp":          "whatsapp.exe",
    "telegram":          "telegram.exe",
    "slack":             "slack.exe",
    "obs":               "obs64.exe",

    # Antivirus / utilities
    "winrar":            "winrar.exe",
    "7zip":              "7zFM.exe",
    "everything":        "everything.exe",
}

# ── Website name → URL mapping ────────────────────────────────────────────────
WEBSITE_MAP: dict[str, str] = {
    "youtube":       "https://www.youtube.com",
    "google":        "https://www.google.com",
    "gmail":         "https://mail.google.com",
    "google maps":   "https://maps.google.com",
    "google drive":  "https://drive.google.com",
    "google docs":   "https://docs.google.com",
    "facebook":      "https://www.facebook.com",
    "twitter":       "https://www.twitter.com",
    "x":             "https://www.x.com",
    "instagram":     "https://www.instagram.com",
    "github":        "https://www.github.com",
    "reddit":        "https://www.reddit.com",
    "netflix":       "https://www.netflix.com",
    "amazon":        "https://www.amazon.com",
    "linkedin":      "https://www.linkedin.com",
    "whatsapp":      "https://web.whatsapp.com",
    "whatsapp web":  "https://web.whatsapp.com",
    "chatgpt":       "https://chat.openai.com",
    "chat gpt":      "https://chat.openai.com",
    "spotify":       "https://open.spotify.com",
    "twitch":        "https://www.twitch.tv",
    "discord":       "https://discord.com/app",
    "stackoverflow": "https://stackoverflow.com",
    "wikipedia":     "https://www.wikipedia.org",
    "imdb":          "https://www.imdb.com",
    "yahoo":         "https://www.yahoo.com",
    "bing":          "https://www.bing.com",
    "outlook":       "https://outlook.live.com",
    "one drive":     "https://onedrive.live.com",
    "onedrive":      "https://onedrive.live.com",
}


class SystemActions:
    """All Windows system automation actions."""

    # ─────────────────────────────────────────────────────────────────────────
    # App control
    # ─────────────────────────────────────────────────────────────────────────
    def open_app(self, app_name: str) -> str:
        key = app_name.lower().strip()
        executable = APP_MAP.get(key)

        if executable:
            return self._launch(executable, app_name)

        # Fuzzy: check if any map key is a substring of the spoken name
        for map_key, exe in APP_MAP.items():
            if map_key in key or key in map_key:
                return self._launch(exe, app_name)

        # Last resort: try running the word directly
        return self._launch(app_name, app_name)

    def _launch(self, executable: str, friendly_name: str) -> str:
        """Launch an executable. Handles URI schemes, .exe, and bare commands."""
        try:
            if executable.endswith(":"):
                # Windows URI scheme (ms-settings:, outlookcal:, …)
                subprocess.Popen(["start", executable], shell=True)
            else:
                subprocess.Popen(executable, shell=True)
            logger.info("Launched: %s", executable)
            return f"Opening {friendly_name}."
        except FileNotFoundError:
            return f"I couldn't find {friendly_name}. Make sure it's installed."
        except Exception as e:
            logger.error("Launch error for %s: %s", executable, e)
            return f"Failed to open {friendly_name}."

    def close_app(self, app_name: str) -> str:
        key = app_name.lower().strip()
        exe = APP_MAP.get(key, f"{key}.exe")
        exe = os.path.basename(exe)   # ensure just filename

        try:
            result = subprocess.run(
                ["taskkill", "/F", "/IM", exe],
                capture_output=True, text=True
            )
            if result.returncode == 0:
                return f"Closed {app_name}."
            return f"Couldn't close {app_name}. It may not be running."
        except Exception as e:
            logger.error("Close error: %s", e)
            return f"Failed to close {app_name}."

    # ─────────────────────────────────────────────────────────────────────────
    # Web
    # ─────────────────────────────────────────────────────────────────────────
    def open_website(self, site: str) -> str:
        key = site.lower().strip()
        url = WEBSITE_MAP.get(key)

        if not url:
            # Build URL from name
            if key.startswith("http"):
                url = key
            elif "." in key:
                url = f"https://{key}"
            else:
                url = f"https://www.{key}.com"

        try:
            webbrowser.open(url)
            logger.info("Opened website: %s", url)
            return f"Opening {site}."
        except Exception as e:
            logger.error("Website open error: %s", e)
            return f"Couldn't open {site}."

    def search_google(self, query: str) -> str:
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
        try:
            webbrowser.open(url)
            return f"Searching Google for: {query}."
        except Exception as e:
            logger.error("Search error: %s", e)
            return "Couldn't perform the search."

    # ─────────────────────────────────────────────────────────────────────────
    # Screenshot
    # ─────────────────────────────────────────────────────────────────────────
    def take_screenshot(self) -> str:
        try:
            import pyautogui
            from PIL import Image   # noqa: F401 — confirms Pillow installed

            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            os.makedirs(desktop, exist_ok=True)

            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"screenshot_{ts}.png"
            filepath = os.path.join(desktop, filename)

            img = pyautogui.screenshot()
            img.save(filepath)
            logger.info("Screenshot saved: %s", filepath)
            return f"Screenshot saved to Desktop as {filename}."
        except ImportError:
            # Fallback: Windows Snipping Tool
            subprocess.Popen("snippingtool", shell=True)
            return "Opened Snipping Tool for you."
        except Exception as e:
            logger.error("Screenshot error: %s", e)
            return "Couldn't take screenshot."

    # ─────────────────────────────────────────────────────────────────────────
    # Volume control
    # ─────────────────────────────────────────────────────────────────────────
    def volume_up(self, delta: float = 0.10) -> str:
        return self._set_volume_delta(+delta, "increased")

    def volume_down(self, delta: float = 0.10) -> str:
        return self._set_volume_delta(-delta, "decreased")

    def _set_volume_delta(self, delta: float, label: str) -> str:
        # ── Method 1: pycaw (best — precise % control) ────────────────────
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            vol = cast(interface, POINTER(IAudioEndpointVolume))

            current = vol.GetMasterVolumeLevelScalar()
            new_vol = max(0.0, min(1.0, current + delta))
            vol.SetMasterVolumeLevelScalar(new_vol, None)
            return f"Volume {label} to {int(new_vol * 100)}%."
        except ImportError:
            pass
        except Exception as e:
            logger.warning("pycaw volume error: %s", e)

        # ── Method 2: pyautogui key press ─────────────────────────────────
        try:
            import pyautogui
            key = "volumeup" if delta > 0 else "volumedown"
            steps = max(1, int(abs(delta) * 20))   # ~5% per press ≈ 2 presses for 10%
            for _ in range(steps):
                pyautogui.press(key)
            return f"Volume {label}."
        except Exception as e:
            logger.error("pyautogui volume error: %s", e)
            return "Couldn't adjust volume."

    def mute_volume(self) -> str:
        # ── pycaw ─────────────────────────────────────────────────────────
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            vol = cast(interface, POINTER(IAudioEndpointVolume))

            muted = vol.GetMute()
            vol.SetMute(not muted, None)
            return "Muted." if not muted else "Unmuted."
        except ImportError:
            pass
        except Exception as e:
            logger.warning("pycaw mute error: %s", e)

        # ── pyautogui fallback ────────────────────────────────────────────
        try:
            import pyautogui
            pyautogui.press("volumemute")
            return "Volume toggled."
        except Exception:
            return "Couldn't toggle mute."

    # ─────────────────────────────────────────────────────────────────────────
    # System power
    # ─────────────────────────────────────────────────────────────────────────
    def execute_shutdown(self, delay: int = 5) -> str:
        os.system(f"shutdown /s /t {delay}")
        return f"Shutting down in {delay} seconds."

    def execute_restart(self, delay: int = 5) -> str:
        os.system(f"shutdown /r /t {delay}")
        return f"Restarting in {delay} seconds."

    def lock_screen(self) -> str:
        try:
            ctypes.windll.user32.LockWorkStation()
            return "Screen locked."
        except Exception as e:
            logger.error("Lock error: %s", e)
            return "Couldn't lock the screen."

    def sleep_mode(self) -> str:
        try:
            # /h = hibernate, without /h = sleep
            subprocess.run(["powercfg", "/h", "off"], capture_output=True)
            os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
            return "Going to sleep."
        except Exception as e:
            logger.error("Sleep error: %s", e)
            return "Couldn't enter sleep mode."

    # ─────────────────────────────────────────────────────────────────────────
    # Time & date
    # ─────────────────────────────────────────────────────────────────────────
    def get_time(self) -> str:
        return f"The current time is {datetime.datetime.now().strftime('%I:%M %p')}."

    def get_date(self) -> str:
        return f"Today is {datetime.datetime.now().strftime('%A, %B %d, %Y')}."
