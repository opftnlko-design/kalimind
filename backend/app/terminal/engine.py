import os
import sys
import json
import asyncio
import subprocess
import signal
import time
import re
from typing import Optional
from pathlib import Path

from backend.app.core.logsys import logsys
from backend.app.core.security import security
from backend.app.core.config import config
from backend.app.llm.memory import memory

logger = logsys.get_logger("kalimind.terminal")


class TerminalSession:
    def __init__(self, session_id: str, shell: str = "/bin/bash", cwd: str = None):
        self.session_id = session_id
        self.shell = shell
        self.cwd = cwd or str(Path.home())
        self.process: Optional[subprocess.Popen] = None
        self.running = False
        self.buffer = ""
        self.pid = None
        self.start_time = None

    async def start(self):
        try:
            self.process = subprocess.Popen(
                [self.shell],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                cwd=self.cwd,
                text=True,
                bufsize=1,
                env={**os.environ, "TERM": "xterm-256color", "KALIMIND": "1"},
            )
            self.running = True
            self.pid = self.process.pid
            self.start_time = time.time()
            logger.info(f"Terminal session {self.session_id} started (pid={self.pid})")
            return True
        except Exception as e:
            logger.error(f"Failed to start terminal: {e}")
            return False

    async def execute_command(self, command: str) -> dict:
        start = time.time()
        security.audit_log("terminal_exec", {"command": command[:200], "session": self.session_id})

        if not self.process or self.process.poll() is not None:
            await self.start()
            await asyncio.sleep(0.1)

        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

        output = ""
        try:
            while True:
                line = self.process.stdout.readline()
                if not line:
                    break
                output += line
                if time.time() - start > 30:
                    break
        except:
            pass

        exit_code = self.process.poll() or 0
        elapsed = time.time() - start

        memory.learn_from_command(command, exit_code, output)
        logsys.log_command(command, output, exit_code, elapsed)

        error_detected = exit_code != 0 or any(w in output.lower() for w in ["error:", "traceback", "failed", "permission denied"])

        return {
            "output": output,
            "exit_code": exit_code,
            "execution_time": round(elapsed, 3),
            "error_detected": error_detected,
            "session_id": self.session_id,
        }

    def write(self, data: str):
        if self.process and self.process.stdin:
            self.process.stdin.write(data)
            self.process.stdin.flush()

    def resize(self, cols: int, rows: int):
        if self.process and self.process.pid:
            try:
                import struct, fcntl, termios
                size = struct.pack("HHHH", rows, cols, 0, 0)
                fcntl.ioctl(self.process.stdout.fileno(), termios.TIOCSWINSZ, size)
            except:
                pass

    def stop(self):
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except:
                self.process.kill()
            self.running = False
            logger.info(f"Terminal session {self.session_id} stopped")

    def is_alive(self) -> bool:
        return self.process is not None and self.process.poll() is None


class TerminalManager:
    def __init__(self):
        self._sessions: dict[str, TerminalSession] = {}
        self._counter = 0

    def create_session(self, cwd: str = None) -> TerminalSession:
        self._counter += 1
        session_id = f"term-{self._counter}"
        shell = config.get("default_shell", "/bin/bash")
        session = TerminalSession(session_id, shell, cwd)
        self._sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> Optional[TerminalSession]:
        return self._sessions.get(session_id)

    def remove_session(self, session_id: str):
        session = self._sessions.pop(session_id, None)
        if session:
            session.stop()

    def get_sessions(self) -> list:
        return [{"id": sid, "pid": s.pid, "running": s.running, "cwd": s.cwd}
                for sid, s in self._sessions.items()]

    async def execute_raw(self, command: str, cwd: str = None) -> dict:
        start = time.time()
        security.audit_log("command_exec", {"command": command[:200]})

        if security.is_dangerous(command):
            return {
                "output": "⚠️ Blocked: This command is potentially destructive.\nPlease confirm execution through the UI.",
                "exit_code": -1,
                "execution_time": 0,
                "error_detected": True,
            }

        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=60,
                env={**os.environ, "KALIMIND": "1"},
            )
            output = result.stdout + result.stderr
            exit_code = result.returncode
            elapsed = time.time() - start

            memory.learn_from_command(command, exit_code, output)
            logsys.log_command(command, output, exit_code, elapsed)

            return {
                "output": output,
                "exit_code": exit_code,
                "execution_time": round(elapsed, 3),
                "error_detected": exit_code != 0,
            }
        except subprocess.TimeoutExpired:
            return {
                "output": "⏱️ Command timed out after 60 seconds.",
                "exit_code": -1,
                "execution_time": 60.0,
                "error_detected": True,
            }
        except Exception as e:
            return {
                "output": f"Error: {str(e)}",
                "exit_code": -1,
                "execution_time": 0,
                "error_detected": True,
            }

    def cleanup(self):
        for session in list(self._sessions.values()):
            session.stop()
        self._sessions.clear()


terminal_manager = TerminalManager()
