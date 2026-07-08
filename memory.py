"""
memory.py — Persistent Memory Module
======================================
Stores user data to disk as JSON so Atlas remembers things between sessions.

Stored data:
  - name          : user's name
  - preferred_voice : "male" | "female"
  - wake_word_mode : bool
  - frequent_apps  : { app_name: count }
  - history        : list of { role, text, timestamp }
  - created_at     : ISO datetime of first run

File: memory.json (in working directory, next to main.py)
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Optional

logger = logging.getLogger("Atlas.Memory")


class Memory:
    """
    Key-value store backed by a JSON file.

    Usage:
        mem = Memory()
        mem.set("name", "Arush")
        print(mem.get("name"))          # "Arush"
        mem.add_to_history("user", "open chrome")
        history = mem.get_history(5)
    """

    DEFAULTS: dict[str, Any] = {
        "name":             "",
        "preferred_voice":  "male",
        "wake_word_mode":   True,
        "frequent_apps":    {},
        "history":          [],
        "created_at":       "",
    }

    def __init__(self, filepath: str = "memory.json"):
        self.filepath = filepath
        self._data: dict = {}
        self._load()

    # ─────────────────────────────────────────────────────────────────────────
    # Persistence
    # ─────────────────────────────────────────────────────────────────────────
    def _load(self):
        """Load from disk, merge with defaults for any missing keys."""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # Start with defaults, then override with saved values
                self._data = {**self.DEFAULTS, **loaded}
                logger.info("Memory loaded from %s", self.filepath)
                return
            except (json.JSONDecodeError, IOError) as e:
                logger.warning("Could not load memory file: %s — starting fresh.", e)

        # First run: initialise with defaults
        self._data = {**self.DEFAULTS, "created_at": datetime.now().isoformat()}
        self._save()
        logger.info("New memory file created at %s", self.filepath)

    def _save(self):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, default=str, ensure_ascii=False)
        except IOError as e:
            logger.error("Could not save memory: %s", e)

    # ─────────────────────────────────────────────────────────────────────────
    # Core key-value API
    # ─────────────────────────────────────────────────────────────────────────
    def get(self, key: str, default: Any = None) -> Any:
        """Retrieve a value. Returns default if key absent."""
        return self._data.get(key, default)

    def set(self, key: str, value: Any):
        """Store a value and persist to disk immediately."""
        self._data[key] = value
        self._save()

    def delete(self, key: str):
        """Remove a key from memory."""
        if key in self._data:
            del self._data[key]
            self._save()

    def clear(self):
        """Reset to defaults (wipe user data but keep structure)."""
        self._data = {
            **self.DEFAULTS,
            "created_at": self._data.get("created_at", datetime.now().isoformat()),
        }
        self._save()
        logger.info("Memory cleared.")

    def get_all(self) -> dict:
        """Return a copy of all memory data."""
        return dict(self._data)

    # ─────────────────────────────────────────────────────────────────────────
    # Conversation history
    # ─────────────────────────────────────────────────────────────────────────
    def add_to_history(self, role: str, text: str, max_entries: int = 200):
        """
        Append a chat turn to history.

        Args:
            role: "user" or "atlas"
            text: The spoken/transcribed text
            max_entries: Trim history to this many entries (FIFO)
        """
        if "history" not in self._data:
            self._data["history"] = []

        entry = {
            "role":      role,
            "text":      text,
            "timestamp": datetime.now().isoformat(),
        }
        self._data["history"].append(entry)

        # Keep memory bounded
        if len(self._data["history"]) > max_entries:
            self._data["history"] = self._data["history"][-max_entries:]

        self._save()

    def get_history(self, n: int = 10) -> list[dict]:
        """Return the last n history entries."""
        return self._data.get("history", [])[-n:]

    def clear_history(self):
        """Wipe only the conversation history."""
        self._data["history"] = []
        self._save()

    def export_history(self, filepath: str = "chat_history.txt"):
        """Export readable chat history to a text file."""
        history = self._data.get("history", [])
        if not history:
            return "No history to export."
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("=== Atlas Chat History ===\n\n")
                for entry in history:
                    ts = entry.get("timestamp", "")[:19].replace("T", " ")
                    role = entry.get("role", "?").upper()
                    text = entry.get("text", "")
                    f.write(f"[{ts}] {role}: {text}\n")
            logger.info("History exported to %s", filepath)
            return f"History exported to {filepath}."
        except IOError as e:
            logger.error("Export failed: %s", e)
            return "Couldn't export history."

    # ─────────────────────────────────────────────────────────────────────────
    # App usage tracking
    # ─────────────────────────────────────────────────────────────────────────
    def track_app_usage(self, app_name: str):
        """Increment usage count for an app."""
        freq = self._data.setdefault("frequent_apps", {})
        freq[app_name] = freq.get(app_name, 0) + 1
        self._save()

    def get_frequent_apps(self, n: int = 5) -> list[str]:
        """Return top-n apps by usage count."""
        freq = self._data.get("frequent_apps", {})
        ranked = sorted(freq.items(), key=lambda x: x[1], reverse=True)
        return [app for app, _ in ranked[:n]]

    # ─────────────────────────────────────────────────────────────────────────
    # Debug
    # ─────────────────────────────────────────────────────────────────────────
    def __repr__(self) -> str:
        name  = self._data.get("name", "unknown")
        voice = self._data.get("preferred_voice", "male")
        hist  = len(self._data.get("history", []))
        return f"Memory(name={name!r}, voice={voice!r}, history_entries={hist})"
