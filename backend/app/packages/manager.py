import os
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from backend.app.core.logsys import logsys

logger = logsys.get_logger("kalimind.packages")

PACKAGE_MANAGERS = {
    "apt": {"check": "apt list --installed 2>/dev/null | grep -i {pkg}", "install": "apt-get install -y {pkg}", "search": "apt-cache search {pkg}"},
    "pip": {"check": "pip3 show {pkg} 2>/dev/null", "install": "pip3 install {pkg}", "search": "pip3 search {pkg} 2>/dev/null || pip3 index versions {pkg} 2>/dev/null"},
    "npm": {"check": "npm list -g {pkg} 2>/dev/null", "install": "npm install -g {pkg}", "search": "npm search {pkg} 2>/dev/null"},
    "cargo": {"check": "cargo install --list 2>/dev/null | grep {pkg}", "install": "cargo install {pkg}", "search": "cargo search {pkg} 2>/dev/null"},
    "gem": {"check": "gem list {pkg} 2>/dev/null", "install": "gem install {pkg}", "search": "gem search {pkg} 2>/dev/null"},
    "go": {"check": "go list {pkg} 2>/dev/null", "install": "go install {pkg}@latest", "search": ""},
    "flatpak": {"check": "flatpak list 2>/dev/null | grep {pkg}", "install": "flatpak install -y {pkg}", "search": "flatpak search {pkg} 2>/dev/null"},
    "snap": {"check": "snap list 2>/dev/null | grep {pkg}", "install": "snap install {pkg}", "search": "snap find {pkg} 2>/dev/null"},
}


class PackageManager:
    def __init__(self):
        self._history = []

    def check_installed(self, package: str, manager: str = "apt") -> dict:
        cfg = PACKAGE_MANAGERS.get(manager)
        if not cfg:
            return {"installed": False, "error": f"Unknown package manager: {manager}"}
        try:
            cmd = cfg["check"].format(pkg=package)
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
            return {"installed": result.returncode == 0, "manager": manager}
        except Exception as e:
            return {"installed": False, "error": str(e)}

    def install(self, package: str, manager: str = "apt") -> dict:
        cfg = PACKAGE_MANAGERS.get(manager)
        if not cfg:
            return {"success": False, "error": f"Unknown package manager: {manager}"}

        check = self.check_installed(package, manager)
        if check.get("installed"):
            return {"success": True, "already_installed": True, "manager": manager}

        try:
            cmd = cfg["install"].format(pkg=package)
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)

            entry = {
                "package": package,
                "manager": manager,
                "success": result.returncode == 0,
                "timestamp": __import__("time").strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            self._history.append(entry)

            return {
                "success": result.returncode == 0,
                "output": result.stdout + result.stderr,
                "manager": manager,
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Installation timed out", "manager": manager}
        except Exception as e:
            return {"success": False, "error": str(e), "manager": manager}

    def search(self, query: str, manager: str = "apt") -> dict:
        cfg = PACKAGE_MANAGERS.get(manager)
        if not cfg or not cfg.get("search"):
            return {"results": [], "manager": manager}
        try:
            cmd = cfg["search"].format(pkg=query)
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
            lines = [l for l in result.stdout.strip().split("\n") if l]
            return {"results": lines[:30], "manager": manager}
        except Exception as e:
            return {"results": [], "error": str(e), "manager": manager}

    def auto_detect_missing(self, file_path: str) -> List[dict]:
        path = Path(file_path)
        if not path.exists():
            return []

        missing = []
        content = path.read_text(encoding="utf-8", errors="replace")

        imports = {
            "python": {"re": None, "json": None, "os": None, "sys": None,
                       "requests": "pip", "flask": "pip", "django": "pip",
                       "numpy": "pip", "pandas": "pip", "pillow": "pip",
                       "cryptography": "pip", "torch": "pip", "tensorflow": "pip"},
            "node": {"express": "npm", "axios": "npm", "lodash": "npm",
                     "react": "npm", "vue": "npm"},
            "rust": {"serde": "cargo", "tokio": "cargo", "reqwest": "cargo"},
        }

        lang_map = {".py": "python", ".js": "node", ".ts": "node", ".rs": "rust"}
        lang = lang_map.get(path.suffix)
        if not lang:
            return []

        for lib, mgr in imports.get(lang, {}).items():
            if lib in content.lower():
                check = self.check_installed(lib, mgr or "pip")
                if not check.get("installed"):
                    missing.append({"package": lib, "manager": mgr or "pip"})

        return missing

    def batch_install(self, packages: List[dict]) -> List[dict]:
        results = []
        for pkg in packages:
            result = self.install(pkg["package"], pkg.get("manager", "apt"))
            results.append({**pkg, **result})
        return results

    def list_available_managers(self) -> List[str]:
        return list(PACKAGE_MANAGERS.keys())

    def get_history(self) -> List[dict]:
        return self._history[-50:]

    def update_system(self) -> dict:
        try:
            result = subprocess.run(["apt-get", "update"], capture_output=True, text=True, timeout=120)
            return {"success": result.returncode == 0, "output": result.stdout + result.stderr}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def upgrade_system(self) -> dict:
        try:
            result = subprocess.run(["apt-get", "upgrade", "-y"], capture_output=True, text=True, timeout=300)
            return {"success": result.returncode == 0, "output": result.stdout + result.stderr}
        except Exception as e:
            return {"success": False, "error": str(e)}


pkg_manager = PackageManager()
