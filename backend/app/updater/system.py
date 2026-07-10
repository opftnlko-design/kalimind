import os
import json
import subprocess
from pathlib import Path
from typing import Optional

from backend.app.core.logsys import logsys
from backend.app.core.config import config

logger = logsys.get_logger("kalimind.updater")

CURRENT_VERSION = "1.0.0"
UPDATE_URL = "https://api.github.com/repos/kalimind/kalimind/releases/latest"


class UpdateSystem:
    def check_for_updates(self) -> dict:
        try:
            import urllib.request
            req = urllib.request.Request(UPDATE_URL, headers={"User-Agent": "KaliMind/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                latest = data.get("tag_name", "").lstrip("v")
                download_url = data.get("assets", [{}])[0].get("browser_download_url", "")
                return {
                    "current_version": CURRENT_VERSION,
                    "latest_version": latest,
                    "update_available": latest > CURRENT_VERSION,
                    "download_url": download_url,
                    "release_notes": data.get("body", "")[:500],
                }
        except Exception as e:
            return {"current_version": CURRENT_VERSION, "error": str(e), "update_available": False}

    def perform_update(self, download_url: str) -> dict:
        try:
            import urllib.request
            import tempfile
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".deb")
            urllib.request.urlretrieve(download_url, tmp.name)
            result = subprocess.run(["dpkg", "-i", tmp.name], capture_output=True, text=True, timeout=120)
            os.unlink(tmp.name)
            return {"success": result.returncode == 0, "output": result.stdout + result.stderr}
        except Exception as e:
            return {"success": False, "error": str(e)}


updater = UpdateSystem()
