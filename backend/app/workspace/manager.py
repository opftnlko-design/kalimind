import os
import json
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from backend.app.core.logsys import logsys

logger = logsys.get_logger("kalimind.workspace")

WORKSPACE_STATE_DIR = Path.home() / ".local" / "share" / "kalimind" / "workspaces"


class Workspace:
    def __init__(self, wid: str, name: str, layout: dict = None):
        self.id = wid
        self.name = name
        self.layout = layout or {
            "sidebar_open": True,
            "active_tab": "dashboard",
            "open_tabs": [],
            "terminal_sessions": [],
            "split_layout": "single",
            "panel_sizes": {},
        }
        self.state_file = WORKSPACE_STATE_DIR / f"{wid}.json"

    def save(self):
        WORKSPACE_STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps({
            "id": self.id,
            "name": self.name,
            "layout": self.layout,
        }, indent=2))

    def delete(self):
        if self.state_file.exists():
            self.state_file.unlink()


class WorkspaceManager:
    def __init__(self):
        WORKSPACE_STATE_DIR.mkdir(parents=True, exist_ok=True)
        self._workspaces: Dict[str, Workspace] = {}
        self._load_workspaces()

    def _load_workspaces(self):
        for f in WORKSPACE_STATE_DIR.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                w = Workspace(data["id"], data["name"], data.get("layout"))
                self._workspaces[w.id] = w
            except:
                continue
        if not self._workspaces:
            self.create_workspace("default")

    def create_workspace(self, name: str) -> Workspace:
        wid = str(uuid.uuid4())[:8]
        w = Workspace(wid, name)
        w.save()
        self._workspaces[wid] = w
        logger.info(f"Created workspace: {name} ({wid})")
        return w

    def get_workspace(self, wid: str) -> Optional[Workspace]:
        return self._workspaces.get(wid)

    def list_workspaces(self) -> List[dict]:
        return [{"id": w.id, "name": w.name, "layout": w.layout} for w in self._workspaces.values()]

    def delete_workspace(self, wid: str) -> bool:
        w = self._workspaces.pop(wid, None)
        if w:
            w.delete()
            return True
        return False

    def rename_workspace(self, wid: str, name: str) -> bool:
        w = self._workspaces.get(wid)
        if w:
            w.name = name
            w.save()
            return True
        return False

    def update_layout(self, wid: str, layout: dict) -> bool:
        w = self._workspaces.get(wid)
        if w:
            w.layout.update(layout)
            w.save()
            return True
        return False


workspace_manager = WorkspaceManager()
