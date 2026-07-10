import os
import json
import importlib
from pathlib import Path
from typing import Dict, List, Optional

from backend.app.core.logsys import logsys
from backend.app.database.db import db

logger = logsys.get_logger("kalimind.extensions")

EXTENSION_DIR = Path(__file__).parent.parent.parent / "extensions"


class ExtensionManager:
    def __init__(self):
        EXTENSION_DIR.mkdir(parents=True, exist_ok=True)

    def list_extensions(self) -> List[dict]:
        rows = db.fetchall("SELECT * FROM extensions ORDER BY installed_at DESC")
        extensions = [dict(r) for r in rows]
        for ext in extensions:
            ext["enabled"] = bool(ext["enabled"])
        return extensions

    def install_extension(self, name: str, version: str, config: dict = None) -> dict:
        import uuid, time
        ext_id = str(uuid.uuid4())
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        db.execute(
            "INSERT INTO extensions (id, name, version, enabled, installed_at, config) VALUES (?, ?, ?, ?, ?, ?)",
            (ext_id, name, version, 1, now, json.dumps(config or {}))
        )
        logger.info(f"Extension installed: {name} v{version}")
        return {"id": ext_id, "name": name, "version": version}

    def uninstall_extension(self, name: str) -> dict:
        db.execute("DELETE FROM extensions WHERE name = ?", (name,))
        return {"success": True}

    def toggle_extension(self, name: str, enabled: bool) -> dict:
        db.execute("UPDATE extensions SET enabled = ? WHERE name = ?", (1 if enabled else 0, name))
        return {"success": True}

    def get_extension_config(self, name: str) -> dict:
        row = db.fetchone("SELECT config FROM extensions WHERE name = ?", (name,))
        if row:
            try:
                return json.loads(row["config"])
            except:
                return {}
        return {}

    def update_extension_config(self, name: str, config: dict) -> dict:
        db.execute("UPDATE extensions SET config = ? WHERE name = ?", (json.dumps(config), name))
        return {"success": True}

    def get_available_extensions(self) -> List[dict]:
        return [
            {"name": "docker-manager", "version": "1.0.0", "description": "Docker container management"},
            {"name": "git-flow", "version": "1.0.0", "description": "Advanced Git workflow tools"},
            {"name": "ctf-helper", "version": "1.0.0", "description": "CTF challenge assistance"},
            {"name": "vscode-sync", "version": "1.0.0", "description": "VS Code integration"},
            {"name": "ghidra-bridge", "version": "1.0.0", "description": "Ghidra reverse engineering bridge"},
            {"name": "burp-python", "version": "1.0.0", "description": "Burp Suite Python scripting"},
            {"name": "wireshark-pcap", "version": "1.0.0", "description": "PCAP analysis tools"},
            {"name": "notion-sync", "version": "1.0.0", "description": "Notion documentation sync"},
        ]


ext_manager = ExtensionManager()
