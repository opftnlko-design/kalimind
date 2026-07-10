import os
import sys
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Optional

from backend.app.core.logsys import logsys
from backend.app.llm.gemini import gemini

logger = logsys.get_logger("kalimind.compiler")

LANGUAGE_CONFIGS = {
    "python": {"ext": ".py", "compile_cmd": None, "run_cmd": "python3 {file}", "check_cmd": "python3 -m py_compile {file}"},
    "c": {"ext": ".c", "compile_cmd": "gcc -Wall -O2 -o {output} {file}", "run_cmd": "{output}", "check_cmd": "gcc -fsyntax-only {file}"},
    "cpp": {"ext": ".cpp", "compile_cmd": "g++ -Wall -O2 -std=c++17 -o {output} {file}", "run_cmd": "{output}", "check_cmd": "g++ -fsyntax-only {file}"},
    "rust": {"ext": ".rs", "compile_cmd": "rustc -O -o {output} {file}", "run_cmd": "{output}", "check_cmd": "rustc --edition 2021 -o {output} {file}"},
    "go": {"ext": ".go", "compile_cmd": "go build -o {output} {file}", "run_cmd": "{output}", "check_cmd": "go vet {file}"},
    "java": {"ext": ".java", "compile_cmd": "javac {file}", "run_cmd": "java {class}", "check_cmd": "javac {file}"},
    "typescript": {"ext": ".ts", "compile_cmd": "tsc {file}", "run_cmd": "node {output_js}", "check_cmd": "tsc --noEmit {file}"},
}


class Compiler:
    def __init__(self):
        self._build_dir = Path.home() / ".cache" / "kalimind" / "builds"
        self._build_dir.mkdir(parents=True, exist_ok=True)

    def detect_language(self, file_path: str) -> Optional[str]:
        ext = Path(file_path).suffix.lower()
        ext_map = {
            ".py": "python", ".c": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
            ".rs": "rust", ".go": "go", ".java": "java", ".js": "javascript",
            ".ts": "typescript", ".jsx": "jsx", ".tsx": "tsx", ".rb": "ruby",
            ".php": "php", ".swift": "swift", ".kt": "kotlin", ".scala": "scala",
        }
        return ext_map.get(ext)

    def check_dependencies(self, language: str) -> Dict[str, bool]:
        deps = {
            "python": ["python3"],
            "c": ["gcc"],
            "cpp": ["g++"],
            "rust": ["rustc"],
            "go": ["go"],
            "java": ["javac", "java"],
            "typescript": ["tsc"],
            "node": ["node", "npm"],
        }
        available = {}
        for cmd in deps.get(language, []):
            try:
                result = subprocess.run(["which", cmd], capture_output=True, text=True)
                available[cmd] = result.returncode == 0
            except:
                available[cmd] = False
        return available

    def install_compiler(self, language: str) -> dict:
        install_cmds = {
            "c": "apt-get install -y gcc make",
            "cpp": "apt-get install -y g++ make",
            "rust": "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y",
            "go": "apt-get install -y golang-go",
            "java": "apt-get install -y default-jdk",
            "typescript": "npm install -g typescript",
        }
        cmd = install_cmds.get(language)
        if not cmd:
            return {"success": False, "error": f"No install command for {language}"}

        try:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
            return {
                "success": result.returncode == 0,
                "output": result.stdout + result.stderr,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def compile_file(self, file_path: str, output_name: str = None) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": "File not found"}

        lang = self.detect_language(str(path))
        if not lang:
            return {"success": False, "error": f"Unknown language for {path.suffix}"}

        deps = self.check_dependencies(lang)
        missing = [k for k, v in deps.items() if not v]
        if missing:
            return {
                "success": False,
                "error": f"Missing dependencies: {', '.join(missing)}",
                "missing_deps": missing,
                "language": lang,
            }

        cfg = LANGUAGE_CONFIGS.get(lang)
        if not cfg:
            return {"success": False, "error": f"No build config for {lang}"}

        output_path = self._build_dir / (output_name or f"build_{path.stem}")

        try:
            if cfg.get("compile_cmd"):
                compile_cmd = cfg["compile_cmd"].format(file=file_path, output=str(output_path))
                result = subprocess.run(compile_cmd, shell=True, capture_output=True, text=True, timeout=60)
                if result.returncode != 0:
                    return {
                        "success": False,
                        "error": "Compilation failed",
                        "output": result.stdout + result.stderr,
                        "language": lang,
                    }
                binary_path = str(output_path)
            else:
                binary_path = file_path

            run_cmd = cfg.get("run_cmd", "")
            if run_cmd:
                run_cmd = run_cmd.replace("{file}", file_path).replace("{output}", str(output_path))
                run_cmd = run_cmd.replace("{class}", path.stem).replace("{output_js}", str(output_path) + ".js")

            return {
                "success": True,
                "language": lang,
                "binary_path": binary_path,
                "run_command": run_cmd,
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Compilation timed out"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def suggest_fix(self, code: str, error: str, language: str) -> str:
        prompt = f"""I have {language} code that fails to compile with the following error:

Error:
{error}

Code:
{code}

Please suggest the fix for this code. Provide only the corrected code, no explanation."""

        return await gemini.generate(prompt)

    def run_tests(self, project_path: str, language: str = None) -> dict:
        path = Path(project_path)
        results = []

        if not language:
            if (path / "Cargo.toml").exists():
                language = "rust"
            elif (path / "go.mod").exists():
                language = "go"
            elif (path / "package.json").exists():
                language = "node"
            elif (path / "Makefile").exists() or (path / "CMakeLists.txt").exists():
                language = "c"
            elif any(path.glob("*.py")):
                language = "python"

        try:
            if language == "rust" and (path / "Cargo.toml").exists():
                r = subprocess.run(["cargo", "test"], cwd=str(path), capture_output=True, text=True, timeout=120)
                results.append({"framework": "cargo test", "success": r.returncode == 0, "output": r.stdout + r.stderr})
            elif language == "go" and (path / "go.mod").exists():
                r = subprocess.run(["go", "test", "./..."], cwd=str(path), capture_output=True, text=True, timeout=120)
                results.append({"framework": "go test", "success": r.returncode == 0, "output": r.stdout + r.stderr})
            elif language == "python":
                r = subprocess.run(["python3", "-m", "pytest", "-v", "--tb=short"],
                                 cwd=str(path), capture_output=True, text=True, timeout=120)
                if r.returncode != 0:
                    r2 = subprocess.run(["python3", "-m", "unittest", "discover", "-v"],
                                       cwd=str(path), capture_output=True, text=True, timeout=120)
                    results.append({"framework": "unittest", "success": r2.returncode == 0, "output": r2.stdout + r2.stderr})
                else:
                    results.append({"framework": "pytest", "success": True, "output": r.stdout})
            elif language == "node":
                r = subprocess.run(["npm", "test"], cwd=str(path), capture_output=True, text=True, timeout=120)
                results.append({"framework": "npm test", "success": r.returncode == 0, "output": r.stdout + r.stderr})
            else:
                results.append({"framework": "generic", "success": False, "output": "No test framework detected"})
        except Exception as e:
            results.append({"framework": "error", "success": False, "output": str(e)})

        return {"results": results, "all_passed": all(r["success"] for r in results)}

    def build_release(self, project_path: str) -> dict:
        path = Path(project_path)
        release_dir = self._build_dir / "release"
        release_dir.mkdir(parents=True, exist_ok=True)

        try:
            if (path / "Cargo.toml").exists():
                r = subprocess.run(["cargo", "build", "--release"], cwd=str(path), capture_output=True, text=True, timeout=300)
                return {"success": r.returncode == 0, "output": r.stdout + r.stderr, "type": "cargo"}
            elif (path / "go.mod").exists():
                out = release_dir / path.name
                r = subprocess.run(["go", "build", "-o", str(out), "."], cwd=str(path), capture_output=True, text=True, timeout=120)
                return {"success": r.returncode == 0, "output": r.stdout + r.stderr, "binary": str(out), "type": "go"}
            elif (path / "Makefile").exists():
                r = subprocess.run(["make", "release"], cwd=str(path), capture_output=True, text=True, timeout=120)
                if r.returncode != 0:
                    r = subprocess.run(["make"], cwd=str(path), capture_output=True, text=True, timeout=120)
                return {"success": r.returncode == 0, "output": r.stdout + r.stderr, "type": "make"}
            else:
                return {"success": False, "error": "No build system detected"}
        except Exception as e:
            return {"success": False, "error": str(e)}


compiler = Compiler()
