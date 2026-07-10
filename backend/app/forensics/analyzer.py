import os
import json
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

from backend.app.core.logsys import logsys

logger = logsys.get_logger("kalimind.forensics")


class ForensicsAnalyzer:
    def hash_file(self, file_path: str, algorithms: List[str] = None) -> dict:
        if algorithms is None:
            algorithms = ["md5", "sha1", "sha256"]
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        results = {"file": str(path), "size": path.stat().st_size}
        for alg in algorithms:
            try:
                h = hashlib.new(alg)
                with open(path, "rb") as f:
                    for chunk in iter(lambda: f.read(65536), b""):
                        h.update(chunk)
                results[alg] = h.hexdigest()
            except:
                continue
        return results

    def file_metadata(self, file_path: str) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        stat = path.stat()
        import mimetypes
        info = {
            "name": path.name,
            "path": str(path.resolve()),
            "size": stat.st_size,
            "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "accessed": datetime.fromtimestamp(stat.st_atime).isoformat(),
            "permissions": oct(stat.st_mode)[-3:],
            "mime_type": mimetypes.guess_type(str(path))[0] or "unknown",
            "extension": path.suffix,
        }
        if hasattr(os, "getxattr"):
            try:
                attrs = {}
                for attr in os.listxattr(str(path)):
                    try:
                        attrs[attr] = os.getxattr(str(path), attr).decode("utf-8", errors="replace")
                    except:
                        pass
                if attrs:
                    info["extended_attributes"] = attrs
            except:
                pass
        return info

    def disk_usage(self, path: str = "/") -> dict:
        try:
            import psutil
            usage = psutil.disk_usage(path)
            return {
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": usage.percent,
                "mount": path,
            }
        except Exception as e:
            return {"error": str(e)}

    def list_disks(self) -> List[dict]:
        try:
            result = subprocess.run(["lsblk", "-J", "-o", "NAME,SIZE,TYPE,MOUNTPOINT,FSTYPE,MODEL"],
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                data = json.loads(result.stdout)
                return data.get("blockdevices", [])
            return [{"error": "lsblk failed"}]
        except Exception as e:
            return [{"error": str(e)}]

    def strings_analysis(self, file_path: str, min_length: int = 6) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        try:
            result = subprocess.run(["strings", "-n", str(min_length), str(path)],
                                  capture_output=True, text=True, timeout=30)
            strings_found = result.stdout.strip().split("\n")
            urls = [s for s in strings_found if s.startswith(("http://", "https://", "ftp://"))]
            ips = [s for s in strings_found if self._is_ip(s)]
            paths = [s for s in strings_found if s.startswith(("/", "./", "../")) or "\\" in s]
            return {
                "total_strings": len(strings_found),
                "urls": urls[:20],
                "ips": ips[:20],
                "paths": paths[:20],
                "all_strings": strings_found[:200],
            }
        except Exception as e:
            return {"error": str(e)}

    def _is_ip(self, s: str) -> bool:
        import re
        return bool(re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", s.strip()))

    def hex_dump(self, file_path: str, offset: int = 0, length: int = 512) -> dict:
        path = Path(file_path)
        if not path.exists():
            return {"error": "File not found"}
        try:
            result = subprocess.run(
                ["xxd", "-l", str(length), "-s", str(offset), str(path)],
                capture_output=True, text=True, timeout=10
            )
            return {"dump": result.stdout}
        except:
            try:
                with open(path, "rb") as f:
                    f.seek(offset)
                    data = f.read(length)
                hex_lines = []
                for i in range(0, len(data), 16):
                    chunk = data[i:i+16]
                    hex_str = " ".join(f"{b:02x}" for b in chunk)
                    ascii_str = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
                    hex_lines.append(f"{offset+i:08x}: {hex_str:<48} {ascii_str}")
                return {"dump": "\n".join(hex_lines)}
            except Exception as e:
                return {"error": str(e)}

    def timeline(self, directory: str) -> List[dict]:
        path = Path(directory)
        if not path.exists():
            return [{"error": "Directory not found"}]
        events = []
        for f in path.rglob("*"):
            try:
                stat = f.stat()
                events.append({
                    "path": str(f),
                    "type": "directory" if f.is_dir() else "file",
                    "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "accessed": datetime.fromtimestamp(stat.st_atime).isoformat(),
                    "size": stat.st_size,
                })
            except:
                continue
        events.sort(key=lambda x: x["modified"], reverse=True)
        return events[:1000]


forensics = ForensicsAnalyzer()
