import json
import time
import hashlib
from typing import List, Dict, Optional
from pathlib import Path

from backend.app.database.db import db
from backend.app.core.logsys import logsys

logger = logsys.get_logger("kalimind.memory")

MEMORY_TYPES = ["general", "project", "preference", "command", "code_style", "tool", "workspace"]


class MemorySystem:
    def __init__(self):
        self._cache = {}

    def remember(self, key: str, value: str, mem_type: str = "general") -> bool:
        import uuid
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        existing = db.fetchone("SELECT id FROM memory WHERE key = ?", (key,))
        if existing:
            db.execute(
                "UPDATE memory SET value = ?, type = ?, updated_at = ? WHERE key = ?",
                (value, mem_type, now, key)
            )
        else:
            db.execute(
                "INSERT INTO memory (id, key, value, type, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), key, value, mem_type, now, now)
            )
        self._cache[key] = value
        return True

    def recall(self, key: str) -> Optional[str]:
        if key in self._cache:
            return self._cache[key]
        row = db.fetchone("SELECT value FROM memory WHERE key = ?", (key,))
        if row:
            self._cache[key] = row["value"]
            return row["value"]
        return None

    def forget(self, key: str) -> bool:
        db.execute("DELETE FROM memory WHERE key = ?", (key,))
        self._cache.pop(key, None)
        return True

    def search(self, query: str, mem_type: str = None) -> List[dict]:
        like = f"%{query}%"
        if mem_type:
            rows = db.fetchall(
                "SELECT key, value, type, updated_at FROM memory WHERE (key LIKE ? OR value LIKE ?) AND type = ? ORDER BY updated_at DESC LIMIT 20",
                (like, like, mem_type)
            )
        else:
            rows = db.fetchall(
                "SELECT key, value, type, updated_at FROM memory WHERE key LIKE ? OR value LIKE ? ORDER BY updated_at DESC LIMIT 20",
                (like, like)
            )
        return [dict(r) for r in rows]

    def get_project_memory(self, project_id: str) -> Dict[str, str]:
        rows = db.fetchall(
            "SELECT key, value FROM memory WHERE key LIKE ?",
            (f"project:{project_id}:%",)
        )
        return {r["key"].split(":", 2)[2]: r["value"] for r in rows}

    def set_project_memory(self, project_id: str, key: str, value: str):
        full_key = f"project:{project_id}:{key}"
        self.remember(full_key, value, "project")

    def learn_from_command(self, command: str, exit_code: int, output: str):
        cmd_hash = hashlib.md5(command.encode()).hexdigest()[:12]
        key = f"cmd:{cmd_hash}"
        existing = self.recall(key)
        entry = {
            "command": command,
            "exit_code": exit_code,
            "timestamp": time.time(),
            "success": exit_code == 0,
        }
        if existing:
            try:
                history = json.loads(existing)
                if len(history) > 10:
                    history = history[-9:]
                history.append(entry)
                self.remember(key, json.dumps(history), "command")
            except:
                self.remember(key, json.dumps([entry]), "command")
        else:
            self.remember(key, json.dumps([entry]), "command")

        if exit_code != 0:
            err_key = f"err:{cmd_hash}"
            self.remember(err_key, output[:500], "command")

    def get_command_history(self, command: str) -> List[dict]:
        cmd_hash = hashlib.md5(command.encode()).hexdigest()[:12]
        data = self.recall(f"cmd:{cmd_hash}")
        if data:
            try:
                return json.loads(data)
            except:
                return []
        return []

    def get_all_memory(self, mem_type: str = None) -> List[dict]:
        if mem_type:
            rows = db.fetchall("SELECT key, value, type, updated_at FROM memory WHERE type = ? ORDER BY updated_at DESC", (mem_type,))
        else:
            rows = db.fetchall("SELECT key, value, type, updated_at FROM memory ORDER BY updated_at DESC")
        return [dict(r) for r in rows]


memory = MemorySystem()
