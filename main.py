"""
╔══════════════════════════════════════════════════════╗
║          ATLAS — AI Desktop Assistant v1.0           ║
║      Voice • AI • Windows Automation • Memory        ║
╚══════════════════════════════════════════════════════╝

Entry point. Run with: python main.py
Requires: config.env with API keys set.
"""

import asyncio
import logging
import sys
import os
from datetime import datetime

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("atlas.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("Atlas")

# ── Colorama for Windows colored terminal ─────────────────────────────────────
try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    HAS_COLOR = True
except ImportError:
    HAS_COLOR = False
    class Fore:
        CYAN = GREEN = YELLOW = RED = MAGENTA = WHITE = ""
    class Style:
        BRIGHT = RESET_ALL = ""

# ── Local modules ─────────────────────────────────────────────────────────────
from voice_input import VoiceInput
from voice_output import VoiceOutput
from ai_engine import AIEngine
from command_handler import CommandHandler
from memory import Memory


def print_banner():
    banner = f"""
{Fore.CYAN}{Style.BRIGHT}
  ╔═══════════════════════════════════════════════════════╗
  ║          A T L A S  •  AI Desktop Assistant           ║
  ║              Voice  •  AI  •  Windows Automation      ║
  ╚═══════════════════════════════════════════════════════╝
{Style.RESET_ALL}
  {Fore.GREEN}● Status:  Starting up...
  {Fore.YELLOW}● Wake word: Say "Hey Atlas" to activate
  {Fore.YELLOW}● Hotkey mode: Press CTRL+C to exit
{Style.RESET_ALL}
"""
    print(banner)


def print_status(label: str, value: str, color=None):
    c = color or Fore.WHITE
    print(f"  {Fore.CYAN}[{label}]{Style.RESET_ALL} {c}{value}{Style.RESET_ALL}")


class Atlas:
    """
    Core orchestrator class.
    Ties together voice input, voice output, AI engine,
    command handling, and memory into one continuous loop.
    """

    WAKE_WORDS = ["hey atlas", "atlas", "hey, atlas"]
    EXIT_WORDS  = ["goodbye", "bye", "exit", "quit", "stop", "shut down atlas"]

    def __init__(self):
        logger.info("Initializing Atlas...")

        # ── Memory (must come first, others read from it) ──────────────────────
        self.memory = Memory("memory.json")

        # ── Voice I/O ──────────────────────────────────────────────────────────
        preferred_voice = self.memory.get("preferred_voice", "male")
        self.voice_output = VoiceOutput(gender=preferred_voice)
        self.voice_input  = VoiceInput()

        # ── AI brain ──────────────────────────────────────────────────────────
        self.ai_engine = AIEngine()

        # ── Command handler ───────────────────────────────────────────────────
        self.command_handler = CommandHandler(
            ai_engine=self.ai_engine,
            voice_output=self.voice_output,
            memory=self.memory,
        )

        self.running = True
        self._pending_confirmation = None   # For shutdown/restart confirm flow

    # ─────────────────────────────────────────────────────────────────────────
    # Boot greeting
    # ─────────────────────────────────────────────────────────────────────────
    async def greet(self):
        name = self.memory.get("name", "")
        ai_status = self.ai_engine.get_status()

        if name:
            msg = f"Welcome back, {name}! Atlas is online."
        else:
            msg = "Hello! I'm Atlas, your AI desktop assistant. Ready to help."

        if ai_status["gemini"] == "available":
            msg += " AI mode is active."
        else:
            msg += " Running in offline mode — basic commands only."

        await self._say(msg)

    # ─────────────────────────────────────────────────────────────────────────
    # Main loop
    # ─────────────────────────────────────────────────────────────────────────
    async def run(self):
        await self.greet()

        while self.running:
            try:
                await self._listen_cycle()
            except KeyboardInterrupt:
                await self._say("Goodbye! Have a great day!")
                self.running = False
            except Exception as e:
                logger.error(f"Unexpected error in main loop: {e}")
                await asyncio.sleep(1)

    async def _listen_cycle(self):
        """
        One full listen → process cycle.
        Supports both wake-word and always-on modes.
        """
        wake_word_mode: bool = self.memory.get("wake_word_mode", True)

        if wake_word_mode:
            print(f"\n{Fore.YELLOW}  [Waiting for wake word: 'Hey Atlas'...]{Style.RESET_ALL}")
            raw = self.voice_input.listen(timeout=12, phrase_time_limit=5)

            if not raw:
                return   # silence timeout — loop again

            if not self._has_wake_word(raw):
                return   # heard something but not the wake word

            await self._say("Yes?")
            print(f"{Fore.GREEN}  [Atlas activated — listening for command...]{Style.RESET_ALL}")
            command = self.voice_input.listen(timeout=8, phrase_time_limit=20)
        else:
            # Always-on mode
            print(f"\n{Fore.CYAN}  [Listening...]{Style.RESET_ALL}")
            command = self.voice_input.listen(timeout=10, phrase_time_limit=20)

        if command:
            await self._process(command)

    # ─────────────────────────────────────────────────────────────────────────
    # Process a user utterance
    # ─────────────────────────────────────────────────────────────────────────
    async def _process(self, text: str):
        text = text.strip()
        print(f"\n{Fore.MAGENTA}  You:{Style.RESET_ALL} {text}")

        # ── Exit check ────────────────────────────────────────────────────────
        if any(w in text.lower() for w in self.EXIT_WORDS):
            await self._say("Goodbye! Have a great day!")
            self.running = False
            return

        # ── Shutdown / restart confirmation flow ──────────────────────────────
        if self._pending_confirmation:
            await self._handle_confirmation(text)
            return

        # ── Regular command routing ────────────────────────────────────────────
        response = await self.command_handler.handle(text)

        # Special sentinel responses from command handler
        if response == "__CONFIRM_SHUTDOWN__":
            self._pending_confirmation = "shutdown"
            response = "Are you sure you want to shut down? Say YES to confirm or NO to cancel."
        elif response == "__CONFIRM_RESTART__":
            self._pending_confirmation = "restart"
            response = "Are you sure you want to restart? Say YES to confirm or NO to cancel."
        elif response == "__TOGGLE_WAKEWORD__":
            current = self.memory.get("wake_word_mode", True)
            self.memory.set("wake_word_mode", not current)
            state = "disabled — always-on mode active" if current else "enabled"
            response = f"Wake word detection {state}."

        if response:
            print(f"{Fore.CYAN}  Atlas:{Style.RESET_ALL} {response}")
            await self._say(response)

    async def _handle_confirmation(self, text: str):
        """Handle yes/no confirmation for destructive actions."""
        from system_actions import SystemActions
        action = self._pending_confirmation
        self._pending_confirmation = None

        if "yes" in text.lower():
            sa = SystemActions()
            if action == "shutdown":
                resp = sa.execute_shutdown()
            else:
                resp = sa.execute_restart()
        else:
            resp = f"{action.capitalize()} cancelled."

        print(f"{Fore.CYAN}  Atlas:{Style.RESET_ALL} {resp}")
        await self._say(resp)

    # ─────────────────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────────────────
    def _has_wake_word(self, text: str) -> bool:
        t = text.lower()
        return any(w in t for w in self.WAKE_WORDS)

    async def _say(self, text: str):
        logger.info(f"Atlas says: {text}")
        await self.voice_output.speak(text)


# ── Entry point ───────────────────────────────────────────────────────────────
async def main():
    print_banner()

    # Verify config.env exists
    if not os.path.exists("config.env"):
        print(f"{Fore.YELLOW}  ⚠  config.env not found. Rename config.env.example → config.env and add your API keys.{Style.RESET_ALL}")
        print(f"  Running in offline mode...\n")

    atlas = Atlas()

    # Print live status
    ai_status = atlas.ai_engine.get_status()
    print_status("AI Engine", f"Gemini={ai_status['gemini']}  OpenAI={ai_status['openai']}")
    print_status("Voice Input", "Microphone ready" if atlas.voice_input.microphone else "⚠ No microphone")
    print_status("Voice Output", atlas.voice_output.engine)
    print_status("Memory", f"User={atlas.memory.get('name', 'unknown')}")
    print()

    await atlas.run()


if __name__ == "__main__":
    asyncio.run(main())
