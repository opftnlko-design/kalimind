import os
import shutil
import json
import hashlib
import mimetypes
import zipfile
import tarfile
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

from backend.app.core.logsys import logsys
from backend.app.core.security import security

logger = logsys.get_logger("kalimind.filesystem")


class FileSystemManager:
    def __init__(self):
        self._clipboard = {"type": None, "paths": []}
        self._recent = []

    def list_directory(self, path: str, show_hidden: bool = False) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            if not p.exists():
                return {"error": "Path does not exist", "entries": []}
            if not p.is_dir():
                return {"error": "Not a directory", "entries": []}

            entries = []
            for item in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
                if not show_hidden and item.name.startswith("."):
                    continue
                try:
                    stat = item.stat()
                    entry = {
                        "name": item.name,
                        "path": str(item),
                        "type": "directory" if item.is_dir() else "file",
                        "size": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                        "permissions": oct(stat.st_mode)[-3:],
                        "extension": item.suffix if item.is_file() else "",
                    }
                    if item.is_file():
                        entry["mime"] = mimetypes.guess_type(str(item))[0] or "application/octet-stream"
                    entries.append(entry)
                except:
                    continue

            return {
                "path": str(p.resolve()),
                "name": p.name,
                "parent": str(p.parent) if p.parent != p else None,
                "entries": entries,
                "total": len(entries),
            }
        except PermissionError as e:
            return {"error": str(e), "entries": []}
        except Exception as e:
            logger.error(f"List directory error: {e}")
            return {"error": str(e), "entries": []}

    def read_file(self, path: str, offset: int = 0, limit: int = None) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            if not p.exists() or not p.is_file():
                return {"error": "File not found"}

            max_size = 100 * 1024 * 1024
            if p.stat().st_size > max_size:
                return {"error": f"File too large ({p.stat().st_size / 1024 / 1024:.1f} MB). Max: 100 MB"}

            with open(p, "r", encoding="utf-8", errors="replace") as f:
                if offset > 0:
                    f.seek(offset)
                content = f.read(limit) if limit else f.read()

            return {
                "path": str(p),
                "name": p.name,
                "size": p.stat().st_size,
                "content": content,
                "mime": mimetypes.guess_type(str(p))[0] or "text/plain",
            }
        except Exception as e:
            return {"error": str(e)}

    def write_file(self, path: str, content: str) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            security.audit_log("file_write", {"path": str(p), "size": len(content)})
            return {"success": True, "path": str(p), "size": len(content)}
        except Exception as e:
            return {"error": str(e)}

    def create_file(self, path: str) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            if p.exists():
                return {"error": "File already exists"}
            p.parent.mkdir(parents=True, exist_ok=True)
            p.touch()
            return {"success": True, "path": str(p)}
        except Exception as e:
            return {"error": str(e)}

    def create_directory(self, path: str) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            p.mkdir(parents=True, exist_ok=True)
            return {"success": True, "path": str(p)}
        except Exception as e:
            return {"error": str(e)}

    def delete(self, path: str) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            if not p.exists():
                return {"error": "Path does not exist"}

            if p.is_file():
                size = p.stat().st_size
                p.unlink()
                security.audit_log("file_delete", {"path": str(p), "size": size})
            else:
                size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
                shutil.rmtree(p)
                security.audit_log("dir_delete", {"path": str(p), "size": size})
            return {"success": True, "path": str(p)}
        except Exception as e:
            return {"error": str(e)}

    def move(self, source: str, dest: str) -> dict:
        try:
            src = Path(security.sanitize_path(source))
            dst = Path(security.sanitize_path(dest))
            if not src.exists():
                return {"error": "Source does not exist"}
            if dst.exists():
                return {"error": "Destination already exists"}
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            security.audit_log("file_move", {"from": str(src), "to": str(dst)})
            return {"success": True, "from": str(src), "to": str(dst)}
        except Exception as e:
            return {"error": str(e)}

    def copy(self, source: str, dest: str) -> dict:
        try:
            src = Path(security.sanitize_path(source))
            dst = Path(security.sanitize_path(dest))
            if not src.exists():
                return {"error": "Source does not exist"}
            if dst.exists():
                return {"error": "Destination already exists"}
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_file():
                shutil.copy2(src, dst)
            else:
                shutil.copytree(src, dst)
            return {"success": True, "from": str(src), "to": str(dst)}
        except Exception as e:
            return {"error": str(e)}

    def rename(self, path: str, new_name: str) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            if not p.exists():
                return {"error": "Path does not exist"}
            new_path = p.parent / new_name
            p.rename(new_path)
            return {"success": True, "path": str(new_path)}
        except Exception as e:
            return {"error": str(e)}

    def search(self, path: str, pattern: str, max_results: int = 100) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            if not p.exists():
                return {"error": "Path does not exist"}
            results = []
            for f in p.rglob("*"):
                if f.is_file() and pattern.lower() in f.name.lower():
                    try:
                        results.append({
                            "name": f.name,
                            "path": str(f),
                            "type": "file",
                            "size": f.stat().st_size,
                            "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
                        })
                        if len(results) >= max_results:
                            break
                    except:
                        continue
            return {"results": results, "total": len(results)}
        except Exception as e:
            return {"error": str(e)}

    def find_in_files(self, path: str, query: str, extensions: List[str] = None, max_results: int = 50) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            matches = []
            for f in p.rglob("*"):
                if f.is_file() and (not extensions or f.suffix in extensions):
                    try:
                        if f.stat().st_size > 10 * 1024 * 1024:
                            continue
                        content = f.read_text(encoding="utf-8", errors="replace")
                        if query.lower() in content.lower():
                            lines = []
                            for i, line in enumerate(content.split("\n"), 1):
                                if query.lower() in line.lower():
                                    lines.append({"line": i, "content": line.strip()[:200]})
                            if lines:
                                matches.append({
                                    "file": str(f),
                                    "name": f.name,
                                    "matches": len(lines),
                                    "lines": lines[:5],
                                })
                                if len(matches) >= max_results:
                                    break
                    except:
                        continue
            return {"results": matches, "total": len(matches)}
        except Exception as e:
            return {"error": str(e)}

    def get_diff(self, path_a: str, path_b: str) -> dict:
        try:
            import difflib
            content_a = Path(security.sanitize_path(path_a)).read_text() if Path(path_a).exists() else ""
            content_b = Path(security.sanitize_path(path_b)).read_text() if Path(path_b).exists() else ""
            diff = list(difflib.unified_diff(
                content_a.splitlines(keepends=True),
                content_b.splitlines(keepends=True),
                fromfile=path_a, tofile=path_b
            ))
            return {"diff": "".join(diff), "lines_changed": len(diff)}
        except Exception as e:
            return {"error": str(e)}

    def compress(self, source: str, dest: str = None, fmt: str = "zip") -> dict:
        try:
            src = Path(security.sanitize_path(source))
            if not src.exists():
                return {"error": "Source does not exist"}
            if dest is None:
                dest = str(src.parent / f"{src.name}.{fmt}")
            dst = Path(dest)

            if fmt == "zip":
                with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zf:
                    if src.is_file():
                        zf.write(src, src.name)
                    else:
                        for f in src.rglob("*"):
                            zf.write(f, f.relative_to(src.parent))
            elif fmt in ("tar", "gz", "bz2"):
                mode = f"w:{fmt}" if fmt != "tar" else "w"
                with tarfile.open(dst, mode) as tf:
                    tf.add(src, arcname=src.name)
            else:
                return {"error": f"Unsupported format: {fmt}"}

            return {"success": True, "path": str(dst), "size": dst.stat().st_size}
        except Exception as e:
            return {"error": str(e)}

    def extract(self, archive: str, dest: str = None) -> dict:
        try:
            arc = Path(security.sanitize_path(archive))
            if not arc.exists():
                return {"error": "Archive not found"}
            if dest is None:
                dest = str(arc.parent / arc.stem)
            dst = Path(dest)
            dst.mkdir(parents=True, exist_ok=True)

            if zipfile.is_zipfile(arc):
                with zipfile.ZipFile(arc, "r") as zf:
                    zf.extractall(dst)
            elif tarfile.is_tarfile(arc):
                with tarfile.open(arc) as tf:
                    tf.extractall(dst)
            else:
                return {"error": "Unsupported archive format"}

            return {"success": True, "path": str(dst)}
        except Exception as e:
            return {"error": str(e)}

    def get_file_info(self, path: str) -> dict:
        try:
            p = Path(security.sanitize_path(path))
            if not p.exists():
                return {"error": "Path does not exist"}
            stat = p.st_atime
            info = {
                "name": p.name,
                "path": str(p.resolve()),
                "type": "directory" if p.is_dir() else "file",
                "size": p.stat().st_size,
                "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat(),
                "created": datetime.fromtimestamp(p.stat().st_ctime).isoformat(),
                "permissions": oct(p.stat().st_mode)[-3:],
                "owner": p.owner() if hasattr(p, "owner") else "unknown",
                "group": p.group() if hasattr(p, "group") else "unknown",
                "extension": p.suffix,
                "is_symlink": p.is_symlink(),
            }
            if p.is_symlink():
                info["symlink_target"] = str(p.readlink())
            if p.is_file():
                info["mime_type"] = mimetypes.guess_type(str(p))[0] or "application/octet-stream"
                info["lines"] = sum(1 for _ in open(p, "rb")) if p.stat().st_size > 0 else 0
            return info
        except Exception as e:
            return {"error": str(e)}

    def clipboard_copy(self, paths: List[str]):
        self._clipboard = {"type": "copy", "paths": paths}

    def clipboard_cut(self, paths: List[str]):
        self._clipboard = {"type": "cut", "paths": paths}

    def clipboard_paste(self, dest: str) -> dict:
        if not self._clipboard["paths"]:
            return {"error": "Clipboard is empty"}
        results = []
        for src in self._clipboard["paths"]:
            if self._clipboard["type"] == "copy":
                res = self.copy(src, os.path.join(dest, Path(src).name))
            else:
                res = self.move(src, os.path.join(dest, Path(src).name))
            results.append(res)
        self._clipboard = {"type": None, "paths": []}
        return {"results": results}


fs = FileSystemManager()
