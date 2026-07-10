import os
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler

LOG_DIR = Path.home() / ".local" / "share" / "kalimind" / "logs"


class LogSystem:
    def __init__(self):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self._loggers = {}
        self._setup_root_logger()

    def _setup_root_logger(self):
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler = RotatingFileHandler(
            LOG_DIR / "kalimind.log",
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
        )
        handler.setFormatter(formatter)
        root = logging.getLogger()
        root.setLevel(logging.DEBUG)
        root.addHandler(handler)

    def get_logger(self, name: str) -> logging.Logger:
        if name not in self._loggers:
            logger = logging.getLogger(name)
            self._loggers[name] = logger
        return self._loggers[name]

    def log_command(self, command: str, output: str, exit_code: int,
                    execution_time: float, project: str = None, confirmed: bool = True):
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "command": command,
            "exit_code": exit_code,
            "execution_time_ms": round(execution_time * 1000, 2),
            "project": project,
            "confirmed": confirmed,
            "output_truncated": len(output) > 500,
        }
        log_file = LOG_DIR / "commands.jsonl"
        with open(log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def log_error(self, source: str, error: str, details: dict = None):
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "source": source,
            "error": error,
            "details": details or {},
        }
        log_file = LOG_DIR / "errors.jsonl"
        with open(log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def get_recent_commands(self, limit: int = 50):
        log_file = LOG_DIR / "commands.jsonl"
        if not log_file.exists():
            return []
        commands = []
        with open(log_file) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        commands.append(json.loads(line))
                    except:
                        pass
        return commands[-limit:]

    def cleanup_old_logs(self, days: int = 30):
        cutoff = datetime.utcnow() - timedelta(days=days)
        for log_file in LOG_DIR.glob("*.jsonl"):
            mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
            if mtime < cutoff:
                log_file.unlink()


logsys = LogSystem()
