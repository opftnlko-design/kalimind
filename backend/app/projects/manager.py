import os
import json
import uuid
import time
import shutil
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

from backend.app.database.db import db
from backend.app.core.logsys import logsys
from backend.app.core.config import config

logger = logsys.get_logger("kalimind.projects")

PROJECT_TEMPLATES = {
    "python": {
        "files": {
            "main.py": "# KaliMind Python Project\n\ndef main():\n    print('Hello from KaliMind!')\n\nif __name__ == '__main__':\n    main()\n",
            "requirements.txt": "# Dependencies\n",
            "README.md": "# Project\n\n## Description\n\n## Usage\n",
        }
    },
    "c": {
        "files": {
            "main.c": '#include <stdio.h>\n\nint main() {\n    printf("Hello from KaliMind!\\n");\n    return 0;\n}\n',
            "Makefile": "CC=gcc\nCFLAGS=-Wall -O2\n\nall: main\n\nmain: main.c\n\t$(CC) $(CFLAGS) -o main main.c\n\nclean:\n\trm -f main\n",
            "README.md": "# C Project\n",
        }
    },
    "cpp": {
        "files": {
            "main.cpp": '#include <iostream>\n\nint main() {\n    std::cout << "Hello from KaliMind!" << std::endl;\n    return 0;\n}\n',
            "Makefile": "CXX=g++\nCXXFLAGS=-Wall -O2 -std=c++17\n\nall: main\n\nmain: main.cpp\n\t$(CXX) $(CXXFLAGS) -o main main.cpp\n\nclean:\n\trm -f main\n",
            "README.md": "# C++ Project\n",
        }
    },
    "rust": {
        "files": {
            "src/main.rs": "fn main() {\n    println!(\"Hello from KaliMind!\");\n}\n",
            "Cargo.toml": "[package]\nname = \"kalimind_project\"\nversion = \"0.1.0\"\nedition = \"2021\"\n",
        }
    },
    "go": {
        "files": {
            "main.go": 'package main\n\nimport "fmt"\n\nfunc main() {\n\tfmt.Println("Hello from KaliMind!")\n}\n',
            "go.mod": "module kalimind_project\n\ngo 1.21\n",
        }
    },
    "node": {
        "files": {
            "index.js": "console.log('Hello from KaliMind!');\n",
            "package.json": '{\n  "name": "kalimind-project",\n  "version": "1.0.0",\n  "main": "index.js",\n  "scripts": {\n    "start": "node index.js"\n  }\n}\n',
        }
    },
    "bash": {
        "files": {
            "script.sh": "#!/bin/bash\n\necho \"Hello from KaliMind!\"\n",
            "README.md": "# Bash Script\n",
        }
    },
}


class ProjectManager:
    def __init__(self):
        self._workspace_dir = Path(config.get("workspace_dir", str(Path.home() / "KaliMind")))
        self._workspace_dir.mkdir(parents=True, exist_ok=True)

    def create_project(self, name: str, language: str = "python",
                       description: str = "", template: str = None) -> dict:
        project_id = str(uuid.uuid4())
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        project_path = self._workspace_dir / name

        if project_path.exists():
            return {"error": f"Project '{name}' already exists"}

        project_path.mkdir(parents=True, exist_ok=True)

        if template and template in PROJECT_TEMPLATES:
            tpl = PROJECT_TEMPLATES[template]
            for filepath, content in tpl["files"].items():
                fp = project_path / filepath
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(content)

        db.execute(
            "INSERT INTO projects (id, name, path, language, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (project_id, name, str(project_path), language, description, now, now)
        )

        logger.info(f"Created project: {name} (id={project_id})")
        return {
            "id": project_id,
            "name": name,
            "path": str(project_path),
            "language": language,
            "description": description,
            "created_at": now,
        }

    def open_project(self, project_id: str) -> dict:
        row = db.fetchone("SELECT * FROM projects WHERE id = ?", (project_id,))
        if not row:
            return {"error": "Project not found"}
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        db.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
        return dict(row)

    def open_project_by_path(self, path: str) -> dict:
        row = db.fetchone("SELECT * FROM projects WHERE path = ?", (str(Path(path).resolve()),))
        if row:
            return dict(row)
        name = Path(path).name
        return self.create_project(name, "python", "", None)

    def list_projects(self, pinned_only: bool = False) -> List[dict]:
        if pinned_only:
            rows = db.fetchall("SELECT * FROM projects WHERE pinned = 1 ORDER BY updated_at DESC")
        else:
            rows = db.fetchall("SELECT * FROM projects ORDER BY pinned DESC, updated_at DESC")
        return [dict(r) for r in rows]

    def delete_project(self, project_id: str) -> dict:
        row = db.fetchone("SELECT path FROM projects WHERE id = ?", (project_id,))
        if not row:
            return {"error": "Project not found"}
        path = Path(row["path"])
        if path.exists():
            shutil.rmtree(path)
        db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        db.execute("DELETE FROM conversations WHERE project_id = ?", (project_id,))
        db.execute("DELETE FROM tasks WHERE project_id = ?", (project_id,))
        db.execute("DELETE FROM notes WHERE project_id = ?", (project_id,))
        return {"success": True}

    def pin_project(self, project_id: str, pinned: bool = True) -> dict:
        db.execute("UPDATE projects SET pinned = ? WHERE id = ?", (1 if pinned else 0, project_id))
        return {"success": True}

    def update_project(self, project_id: str, data: dict) -> dict:
        fields = []
        values = []
        for k in ["name", "language", "description"]:
            if k in data:
                fields.append(f"{k} = ?")
                values.append(data[k])
        if fields:
            values.append(project_id)
            now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
            fields.append("updated_at = ?")
            values.append(now)
            db.execute(f"UPDATE projects SET {', '.join(fields)} WHERE id = ?", tuple(values))
        return {"success": True}

    def get_project_files(self, project_id: str) -> dict:
        row = db.fetchone("SELECT path FROM projects WHERE id = ?", (project_id,))
        if not row:
            return {"error": "Project not found"}
        from backend.app.filesystem.manager import fs
        return fs.list_directory(row["path"])

    def get_templates(self) -> dict:
        return {"templates": list(PROJECT_TEMPLATES.keys())}

    def create_note(self, project_id: str, title: str, content: str = "") -> dict:
        note_id = str(uuid.uuid4())
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        db.execute(
            "INSERT INTO notes (id, project_id, title, content, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (note_id, project_id, title, content, now, now)
        )
        return {"id": note_id, "title": title}

    def get_notes(self, project_id: str) -> List[dict]:
        rows = db.fetchall("SELECT * FROM notes WHERE project_id = ? ORDER BY updated_at DESC", (project_id,))
        return [dict(r) for r in rows]

    def create_task(self, project_id: str, title: str, description: str = "",
                    priority: str = "medium") -> dict:
        task_id = str(uuid.uuid4())
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        db.execute(
            "INSERT INTO tasks (id, project_id, title, description, priority, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (task_id, project_id, title, description, priority, now)
        )
        return {"id": task_id, "title": title}

    def get_tasks(self, project_id: str) -> List[dict]:
        rows = db.fetchall("SELECT * FROM tasks WHERE project_id = ? ORDER BY created_at DESC", (project_id,))
        return [dict(r) for r in rows]

    def update_task_status(self, task_id: str, status: str) -> dict:
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        if status == "completed":
            db.execute("UPDATE tasks SET status = ?, completed_at = ? WHERE id = ?", (status, now, task_id))
        else:
            db.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
        return {"success": True}

    def get_workspace_info(self) -> dict:
        rows = db.fetchall("SELECT * FROM projects ORDER BY updated_at DESC LIMIT 5")
        return {
            "workspace_dir": str(self._workspace_dir),
            "recent_projects": [dict(r) for r in rows],
            "total_projects": db.fetchone("SELECT COUNT(*) as count FROM projects")["count"],
        }


project_manager = ProjectManager()
