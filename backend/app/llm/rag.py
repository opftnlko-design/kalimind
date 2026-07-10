import os
import json
import hashlib
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

from backend.app.core.logsys import logsys

logger = logsys.get_logger("kalimind.rag")


class RAGEngine:
    def __init__(self):
        self._index_dir = Path.home() / ".local" / "share" / "kalimind" / "embeddings"
        self._index_dir.mkdir(parents=True, exist_ok=True)
        self._index_file = self._index_dir / "file_index.json"
        self._file_index = {}
        self._load_index()

    def _load_index(self):
        if self._index_file.exists():
            try:
                self._file_index = json.loads(self._index_file.read_text())
            except:
                self._file_index = {}

    def _save_index(self):
        self._index_file.write_text(json.dumps(self._file_index, indent=2))

    def _compute_hash(self, content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def _chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[Dict]:
        chunks = []
        if not text:
            return chunks
        lines = text.split("\n")
        current_chunk = []
        current_size = 0
        chunk_id = 0
        for line in lines:
            current_chunk.append(line)
            current_size += len(line) + 1
            if current_size >= chunk_size:
                content = "\n".join(current_chunk)
                chunks.append({
                    "id": chunk_id,
                    "content": content,
                    "hash": self._compute_hash(content),
                    "size": len(content),
                })
                overlap_lines = []
                overlap_size = 0
                for l in reversed(current_chunk):
                    overlap_lines.insert(0, l)
                    overlap_size += len(l) + 1
                    if overlap_size >= overlap:
                        break
                current_chunk = overlap_lines
                current_size = overlap_size
                chunk_id += 1
        if current_chunk:
            content = "\n".join(current_chunk)
            chunks.append({
                "id": chunk_id,
                "content": content,
                "hash": self._compute_hash(content),
                "size": len(content),
            })
        return chunks

    def index_file(self, file_path: str) -> bool:
        path = Path(file_path)
        if not path.exists() or not path.is_file():
            return False
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
            chunks = self._chunk_text(content)
            stat = path.stat()
            entry = {
                "path": str(path.resolve()),
                "name": path.name,
                "extension": path.suffix,
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "chunks": len(chunks),
                "content_hash": self._compute_hash(content),
                "indexed_at": datetime.utcnow().isoformat(),
            }
            self._file_index[str(path.resolve())] = entry
            self._save_index()
            return True
        except Exception as e:
            logger.error(f"Failed to index {file_path}: {e}")
            return False

    def index_directory(self, dir_path: str, extensions: List[str] = None) -> int:
        path = Path(dir_path)
        if not path.exists():
            return 0
        if extensions is None:
            extensions = [".py", ".js", ".ts", ".jsx", ".tsx", ".rs", ".go", ".c", ".cpp",
                         ".h", ".hpp", ".java", ".rb", ".php", ".sh", ".bash", ".yaml",
                         ".yml", ".json", ".xml", ".md", ".txt", ".cfg", ".conf", ".toml",
                         ".ini", ".env", ".css", ".scss", ".html", ".vue", ".svelte"]
        count = 0
        for f in path.rglob("*"):
            if f.is_file() and (extensions is None or f.suffix in extensions):
                if self.index_file(str(f)):
                    count += 1
        return count

    def search(self, query: str, max_results: int = 5) -> List[Dict]:
        query_lower = query.lower()
        results = []
        for file_path, entry in self._file_index.items():
            score = 0
            name_lower = entry["name"].lower()
            if query_lower in name_lower:
                score += 10
            if query_lower in file_path.lower():
                score += 5
            if score > 0:
                results.append({**entry, "relevance": score})
        results.sort(key=lambda x: x["relevance"], reverse=True)
        return results[:max_results]

    def get_indexed_files(self) -> List[Dict]:
        return list(self._file_index.values())

    def remove_file(self, file_path: str) -> bool:
        resolved = str(Path(file_path).resolve())
        if resolved in self._file_index:
            del self._file_index[resolved]
            self._save_index()
            return True
        return False

    def get_context_for_query(self, query: str, max_chars: int = 4000) -> str:
        results = self.search(query)
        if not results:
            return ""
        context_parts = []
        char_count = 0
        for r in results:
            try:
                content = Path(r["path"]).read_text(encoding="utf-8", errors="replace")[:2000]
                if char_count + len(content) > max_chars:
                    content = content[:max_chars - char_count]
                context_parts.append(f"--- {r['path']} ---\n{content}")
                char_count += len(content)
                if char_count >= max_chars:
                    break
            except:
                continue
        return "\n\n".join(context_parts)


rag = RAGEngine()
