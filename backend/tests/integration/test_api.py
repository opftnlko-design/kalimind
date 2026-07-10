import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


class TestAPI:
    def test_health(self):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["version"] == "1.0.0"

    def test_config(self):
        resp = client.get("/api/config")
        assert resp.status_code == 200
        data = resp.json()
        assert "theme" in data
        assert data["theme"] == "dark-kali"

    def test_chat_conversations(self):
        resp = client.get("/api/chat/conversations")
        assert resp.status_code == 200

    def test_terminal_sessions(self):
        resp = client.get("/api/terminal/sessions")
        assert resp.status_code == 200

    def test_projects(self):
        resp = client.get("/api/projects")
        assert resp.status_code == 200

    def test_templates(self):
        resp = client.get("/api/templates")
        assert resp.status_code == 200
        data = resp.json()
        assert "templates" in data

    def test_package_managers(self):
        resp = client.get("/api/packages/managers")
        assert resp.status_code == 200
        data = resp.json()
        assert "managers" in data

    def test_workspaces(self):
        resp = client.get("/api/workspaces")
        assert resp.status_code == 200

    def test_extensions_available(self):
        resp = client.get("/api/extensions/available")
        assert resp.status_code == 200
        data = resp.json()
        assert "extensions" in data

    def test_chat_usage(self):
        resp = client.get("/api/chat/usage")
        assert resp.status_code == 200

    def test_update_check(self):
        resp = client.get("/api/update/check")
        assert resp.status_code == 200
