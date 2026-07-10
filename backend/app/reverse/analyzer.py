import os
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from backend.app.core.logsys import logsys

logger = logsys.get_logger("kalimind.reverse")


class ReverseEngineer:
    def file_type(self, file_path: str) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        try:
            result = subprocess.run(["file", str(path)], capture_output=True, text=True, timeout=5)
            return {"file_type": result.stdout.strip()}
        except Exception as e:
            return {"error": str(e)}

    def binary_info(self, file_path: str) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        info = {"file": str(path), "size": path.stat().st_size}
        try:
            result = subprocess.run(["file", str(path)], capture_output=True, text=True, timeout=5)
            info["file_type"] = result.stdout.strip()
        except:
            pass
        try:
            result = subprocess.run(["objdump", "-f", str(path)], capture_output=True, text=True, timeout=10)
            info["objdump_header"] = result.stdout
        except:
            pass
        try:
            result = subprocess.run(["readelf", "-h", str(path)], capture_output=True, text=True, timeout=10)
            info["elf_header"] = result.stdout
        except:
            pass
        try:
            result = subprocess.run(["nm", "-C", str(path)], capture_output=True, text=True, timeout=10)
            symbols = [l for l in result.stdout.split("\n") if l]
            info["symbols"] = symbols[:100]
            info["symbol_count"] = len(symbols)
        except:
            pass
        try:
            result = subprocess.run(["strings", str(path)], capture_output=True, text=True, timeout=10)
            info["string_count"] = len(result.stdout.split("\n"))
        except:
            pass
        return info

    def disassemble(self, file_path: str, function: str = None) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        try:
            if function:
                result = subprocess.run(
                    ["objdump", "-d", "-M", "intel", "--disassemble=" + function, str(path)],
                    capture_output=True, text=True, timeout=30
                )
            else:
                result = subprocess.run(
                    ["objdump", "-d", "-M", "intel", str(path)],
                    capture_output=True, text=True, timeout=30
                )
            return {"disassembly": result.stdout}
        except Exception as e:
            return {"error": str(e)}

    def sections(self, file_path: str) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        try:
            result = subprocess.run(["objdump", "-h", str(path)], capture_output=True, text=True, timeout=10)
            return {"sections": result.stdout}
        except Exception as e:
            try:
                result = subprocess.run(["readelf", "-S", str(path)], capture_output=True, text=True, timeout=10)
                return {"sections": result.stdout}
            except Exception as e2:
                return {"error": str(e2)}

    def imports(self, file_path: str) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        try:
            result = subprocess.run(["objdump", "-T", str(path)], capture_output=True, text=True, timeout=10)
            return {"imports": result.stdout}
        except Exception as e:
            try:
                result = subprocess.run(["readelf", "-s", str(path)], capture_output=True, text=True, timeout=10)
                return {"imports": result.stdout}
            except:
                return {"error": str(e)}

    def dependencies(self, file_path: str) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        try:
            result = subprocess.run(["ldd", str(path)], capture_output=True, text=True, timeout=10)
            deps = []
            for line in result.stdout.split("\n"):
                line = line.strip()
                if "=>" in line:
                    parts = line.split("=>")
                    name = parts[0].strip()
                    path_part = parts[1].strip().split()[0] if parts[1].strip() else "not found"
                    deps.append({"library": name, "path": path_part if path_part != "not found" else None})
                elif "statically linked" in line:
                    return {"static": True, "note": "statically linked"}
            return {"dependencies": deps, "dynamic": True}
        except Exception as e:
            return {"error": str(e)}


re_engineer = ReverseEngineer()
