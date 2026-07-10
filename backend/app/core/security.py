import os
import json
import hashlib
import secrets
import subprocess
from pathlib import Path
from datetime import datetime

AUDIT_LOG = Path.home() / ".local" / "share" / "kalimind" / "logs" / "audit.jsonl"

PRIVILEGED_COMMANDS = [
    "apt install", "apt remove", "dpkg", "pacman", "yum",
    "rm -rf", "mkfs", "dd", "fdisk", "parted", "mount",
    "chmod 777", "chown", "passwd", "useradd", "usermod",
    "systemctl", "service", "iptables", "ufw",
    "docker run --privileged", "docker exec",
    "wget", "curl", "chmod +x", "sudo",
]


class SecurityManager:
    def __init__(self):
        self._sandbox_enabled = True

    def requires_confirmation(self, command: str) -> bool:
        cmd_lower = command.lower().strip()
        for privileged in PRIVILEGED_COMMANDS:
            if cmd_lower.startswith(privileged):
                return True
        return any(c in cmd_lower for c in ["> /dev", "| sh", "| bash", "eval", "exec"])

    def is_dangerous(self, command: str) -> bool:
        cmd_lower = command.lower().strip()
        dangerous = [
            "rm -rf /", "rm -rf --no-preserve-root", ":(){ :|:& };:",
            "chmod -R 000", "dd if=/dev/zero", "> /dev/sda",
            "mkfs.ext4 /dev/sda", "format c:", "del /f /s /q",
        ]
        return any(d in cmd_lower for d in dangerous)

    def sanitize_path(self, path: str) -> str:
        path = os.path.normpath(path)
        blocked = ["/etc/shadow", "/etc/passwd", "/etc/sudoers",
                   "/root/", "/boot/", "/sys/", "/proc/"]
        for b in blocked:
            if path.startswith(b) or path == b:
                raise PermissionError(f"Access denied: {path}")
        return path

    def audit_log(self, action: str, details: dict):
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "user": os.environ.get("USER", "unknown"),
            "details": details,
        }
        AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(AUDIT_LOG, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def hash_command(self, command: str) -> str:
        return hashlib.sha256(command.encode()).hexdigest()[:16]

    def generate_nonce(self) -> str:
        return secrets.token_hex(16)

    def verify_confirmation_token(self, token: str, expected: str) -> bool:
        return token == expected


security = SecurityManager()
