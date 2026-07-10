import os
import json
import base64
import secrets
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


CONFIG_DIR = Path.home() / ".config" / "kalimind"
CONFIG_FILE = CONFIG_DIR / "config.json"
KEY_FILE = CONFIG_DIR / ".key"
WORKSPACE_DIR = Path.home() / "KaliMind"
LOG_DIR = Path.home() / ".local" / "share" / "kalimind" / "logs"


class Config:
    def __init__(self):
        self._data = {}
        self._key = None
        self._fernet = None
        self._ensure_dirs()
        self._load_or_create_key()
        self._load_config()
        self._ensure_defaults()

    def _ensure_dirs(self):
        for d in [CONFIG_DIR, WORKSPACE_DIR, LOG_DIR]:
            d.mkdir(parents=True, exist_ok=True)

    def _load_or_create_key(self):
        if KEY_FILE.exists():
            self._key = KEY_FILE.read_bytes()
        else:
            self._key = secrets.token_bytes(32)
            KEY_FILE.write_bytes(self._key)
        kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b"kalimind", iterations=100000)
        self._fernet = Fernet(base64.urlsafe_b64encode(kdf.derive(self._key)))

    def _load_config(self):
        if CONFIG_FILE.exists():
            try:
                self._data = json.loads(CONFIG_FILE.read_text())
            except:
                self._data = {}

    def _ensure_defaults(self):
        defaults = {
            "theme": "dark-kali",
            "language": "en",
            "font_size": 14,
            "terminal_font": "Fira Code",
            "editor_font": "Fira Code",
            "gemini_model": "gemini-2.0-flash",
            "gemini_api_key": "",
            "temperature": 0.7,
            "max_tokens": 8192,
            "streaming": True,
            "auto_save": True,
            "auto_update": True,
            "telemetry": False,
            "workspace_dir": str(WORKSPACE_DIR),
            "default_shell": "/bin/bash",
            "projects_recent": [],
            "pinned_projects": [],
            "installed_plugins": [],
            "extensions_enabled": [],
            "keyboard_shortcuts": {},
            "voice_enabled": False,
            "voice_wake_word": "kalimind",
            "voice_push_to_talk": True,
            "voice_language": "en-US",
            "logs_retention_days": 30,
            "sandbox_risky_commands": True,
            "require_confirmation": True,
            "audit_logging": True,
        }
        for k, v in defaults.items():
            if k not in self._data:
                self._data[k] = v
        self.save()

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value
        self.save()

    def save(self):
        CONFIG_FILE.write_text(json.dumps(self._data, indent=2))

    def get_gemini_key(self):
        enc = self._data.get("gemini_api_key", "")
        if enc and self._fernet:
            try:
                return self._fernet.decrypt(enc.encode()).decode()
            except:
                return ""
        return ""

    def set_gemini_key(self, key):
        if self._fernet:
            enc = self._fernet.encrypt(key.encode()).decode()
            self._data["gemini_api_key"] = enc
            self.save()

    def get_all(self):
        safe = dict(self._data)
        if "gemini_api_key" in safe:
            safe["gemini_api_key"] = "***"
        return safe


config = Config()
