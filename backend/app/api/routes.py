from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List
import json
import asyncio
import time
import uuid

from backend.app.core.config import config
from backend.app.core.logsys import logsys
from backend.app.core.security import security
from backend.app.database.db import db
from backend.app.llm.gemini import gemini
from backend.app.llm.memory import memory
from backend.app.llm.rag import rag
from backend.app.terminal.engine import terminal_manager
from backend.app.filesystem.manager import fs
from backend.app.projects.manager import project_manager
from backend.app.compiler.builder import compiler
from backend.app.packages.manager import pkg_manager
from backend.app.networking.diagnostics import network
from backend.app.forensics.analyzer import forensics
from backend.app.reverse.analyzer import re_engineer
from backend.app.malware.analyzer import malware_analyzer
from backend.app.plugins.system import plugin_system
from backend.app.extensions.manager import ext_manager
from backend.app.voice.assistant import voice
from backend.app.workspace.manager import workspace_manager
from backend.app.updater.system import updater

router = APIRouter(prefix="/api")

logger = logsys.get_logger("kalimind.api")


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    project_id: Optional[str] = None
    stream: bool = True


class ExecuteRequest(BaseModel):
    command: str
    cwd: Optional[str] = None
    session_id: Optional[str] = None
    confirmed: bool = False
    confirmation_token: Optional[str] = None


# ─── AI Chat ────────────────────────────────────────────────────

@router.post("/chat")
async def chat(req: ChatRequest):
    if req.stream:
        return StreamingResponse(
            gemini.chat_stream(req.message, req.conversation_id, req.project_id),
            media_type="text/event-stream",
        )
    full = ""
    async for chunk in gemini.chat_stream(req.message, req.conversation_id, req.project_id):
        full += chunk
    return {"response": full}


@router.post("/chat/conversation")
async def create_conversation(data: dict):
    cid = gemini.create_conversation(data.get("title", "New Chat"), data.get("project_id"))
    return {"id": cid}


@router.get("/chat/conversations")
async def list_conversations(project_id: Optional[str] = None):
    return {"conversations": gemini.get_conversations(project_id)}


@router.delete("/chat/conversation/{conversation_id}")
async def delete_conversation(conversation_id: str):
    gemini.delete_conversation(conversation_id)
    return {"success": True}


@router.get("/chat/usage")
async def token_usage():
    return gemini.get_usage_stats()


# ─── Terminal ───────────────────────────────────────────────────

@router.post("/terminal/execute")
async def execute_command(req: ExecuteRequest):
    if req.session_id:
        session = terminal_manager.get_session(req.session_id)
        if not session:
            session = terminal_manager.create_session(req.cwd)
        result = await session.execute_command(req.command)
    else:
        result = await terminal_manager.execute_raw(req.command, req.cwd)
    return result


@router.post("/terminal/session")
async def create_terminal_session(data: dict):
    session = terminal_manager.create_session(data.get("cwd"))
    started = await session.start()
    return {"id": session.session_id, "started": started}


@router.get("/terminal/sessions")
async def list_sessions():
    return {"sessions": terminal_manager.get_sessions()}


@router.delete("/terminal/session/{session_id}")
async def close_session(session_id: str):
    terminal_manager.remove_session(session_id)
    return {"success": True}


@router.post("/terminal/confirm")
async def confirm_command(data: dict):
    command = data.get("command", "")
    token = data.get("token", "")
    expected = security.hash_command(command)
    if token == expected:
        return {"confirmed": True}
    return {"confirmed": False, "requires_confirmation": security.requires_confirmation(command)}


# ─── Filesystem ─────────────────────────────────────────────────

@router.get("/files/list")
async def list_directory(path: str = ".", show_hidden: bool = False):
    return fs.list_directory(path, show_hidden)


@router.get("/files/read")
async def read_file(path: str, offset: int = 0, limit: Optional[int] = None):
    return fs.read_file(path, offset, limit)


@router.post("/files/write")
async def write_file(data: dict):
    return fs.write_file(data["path"], data["content"])


@router.post("/files/create")
async def create_file(data: dict):
    return fs.create_file(data["path"])


@router.post("/files/mkdir")
async def create_directory(data: dict):
    return fs.create_directory(data["path"])


@router.post("/files/delete")
async def delete_file(data: dict):
    return fs.delete(data["path"])


@router.post("/files/move")
async def move_file(data: dict):
    return fs.move(data["source"], data["dest"])


@router.post("/files/copy")
async def copy_file(data: dict):
    return fs.copy(data["source"], data["dest"])


@router.post("/files/rename")
async def rename_file(data: dict):
    return fs.rename(data["path"], data["new_name"])


@router.get("/files/search")
async def search_files(path: str, pattern: str):
    return fs.search(path, pattern)


@router.get("/files/find")
async def find_in_files(path: str, query: str):
    return fs.find_in_files(path, query)


@router.get("/files/info")
async def file_info(path: str):
    return fs.get_file_info(path)


@router.post("/files/compress")
async def compress_file(data: dict):
    return fs.compress(data["source"], data.get("dest"), data.get("format", "zip"))


@router.post("/files/extract")
async def extract_file(data: dict):
    return fs.extract(data["archive"], data.get("dest"))


# ─── Projects ───────────────────────────────────────────────────

@router.post("/projects/create")
async def create_project(data: dict):
    return project_manager.create_project(
        data["name"], data.get("language", "python"),
        data.get("description", ""), data.get("template")
    )


@router.get("/projects")
async def list_projects(pinned_only: bool = False):
    return {"projects": project_manager.list_projects(pinned_only)}


@router.get("/projects/{project_id}")
async def get_project(project_id: str):
    return project_manager.open_project(project_id)


@router.put("/projects/{project_id}")
async def update_project(project_id: str, data: dict):
    return project_manager.update_project(project_id, data)


@router.delete("/projects/{project_id}")
async def delete_project(project_id: str):
    return project_manager.delete_project(project_id)


@router.post("/projects/{project_id}/pin")
async def pin_project(project_id: str, data: dict):
    return project_manager.pin_project(project_id, data.get("pinned", True))


@router.get("/projects/{project_id}/files")
async def project_files(project_id: str):
    return project_manager.get_project_files(project_id)


@router.get("/projects/{project_id}/notes")
async def project_notes(project_id: str):
    return {"notes": project_manager.get_notes(project_id)}


@router.post("/projects/{project_id}/notes")
async def create_note(project_id: str, data: dict):
    return project_manager.create_note(project_id, data["title"], data.get("content", ""))


@router.get("/projects/{project_id}/tasks")
async def project_tasks(project_id: str):
    return {"tasks": project_manager.get_tasks(project_id)}


@router.post("/projects/{project_id}/tasks")
async def create_task(project_id: str, data: dict):
    return project_manager.create_task(project_id, data["title"], data.get("description", ""), data.get("priority", "medium"))


@router.put("/tasks/{task_id}/status")
async def update_task_status(task_id: str, data: dict):
    return project_manager.update_task_status(task_id, data["status"])


@router.get("/templates")
async def get_templates():
    return project_manager.get_templates()


@router.get("/workspace")
async def get_workspace_info():
    return project_manager.get_workspace_info()


# ─── Compiler ───────────────────────────────────────────────────

@router.post("/compiler/compile")
async def compile_file(data: dict):
    result = compiler.compile_file(data["file_path"], data.get("output_name"))
    if not result.get("success") and result.get("missing_deps"):
        install_result = compiler.install_compiler(result["language"])
        if install_result["success"]:
            result = compiler.compile_file(data["file_path"], data.get("output_name"))
    return result


@router.post("/compiler/install")
async def install_compiler(data: dict):
    return compiler.install_compiler(data["language"])


@router.post("/compiler/suggest-fix")
async def suggest_fix(data: dict):
    fix = await compiler.suggest_fix(data["code"], data["error"], data.get("language", "python"))
    return {"fix": fix}


@router.get("/compiler/detect/{file_path:path}")
async def detect_language(file_path: str):
    lang = compiler.detect_language(file_path)
    deps = compiler.check_dependencies(lang) if lang else {}
    return {"language": lang, "dependencies": deps}


@router.post("/compiler/test")
async def run_tests(data: dict):
    return compiler.run_tests(data["project_path"], data.get("language"))


@router.post("/compiler/build-release")
async def build_release(data: dict):
    return compiler.build_release(data["project_path"])


# ─── Packages ───────────────────────────────────────────────────

@router.post("/packages/install")
async def install_package(data: dict):
    return pkg_manager.install(data["package"], data.get("manager", "apt"))


@router.get("/packages/search")
async def search_packages(query: str, manager: str = "apt"):
    return pkg_manager.search(query, manager)


@router.get("/packages/check")
async def check_package(package: str, manager: str = "apt"):
    return pkg_manager.check_installed(package, manager)


@router.post("/packages/batch-install")
async def batch_install(data: dict):
    return {"results": pkg_manager.batch_install(data["packages"])}


@router.get("/packages/managers")
async def list_managers():
    return {"managers": pkg_manager.list_available_managers()}


@router.post("/packages/detect-missing")
async def detect_missing(data: dict):
    return {"missing": pkg_manager.auto_detect_missing(data["file_path"])}


@router.post("/packages/update")
async def update_system():
    return pkg_manager.update_system()


@router.post("/packages/upgrade")
async def upgrade_system():
    return pkg_manager.upgrade_system()


# ─── Memory ─────────────────────────────────────────────────────

@router.post("/memory/remember")
async def remember(data: dict):
    return {"success": memory.remember(data["key"], data["value"], data.get("type", "general"))}


@router.get("/memory/recall/{key:path}")
async def recall(key: str):
    val = memory.recall(key)
    return {"key": key, "value": val}


@router.delete("/memory/forget/{key:path}")
async def forget(key: str):
    return {"success": memory.forget(key)}


@router.get("/memory/search")
async def search_memory(query: str, mem_type: Optional[str] = None):
    return {"results": memory.search(query, mem_type)}


@router.get("/memory/all")
async def all_memory(mem_type: Optional[str] = None):
    return {"memory": memory.get_all_memory(mem_type)}


# ─── RAG ────────────────────────────────────────────────────────

@router.post("/rag/index-file")
async def index_file(data: dict):
    return {"success": rag.index_file(data["path"])}


@router.post("/rag/index-directory")
async def index_directory(data: dict):
    return {"count": rag.index_directory(data["path"], data.get("extensions"))}


@router.get("/rag/search")
async def rag_search(query: str):
    return {"results": rag.search(query)}


@router.get("/rag/files")
async def indexed_files():
    return {"files": rag.get_indexed_files()}


@router.get("/rag/context")
async def rag_context(query: str):
    return {"context": rag.get_context_for_query(query)}


# ─── Networking ─────────────────────────────────────────────────

@router.get("/network/ping")
async def ping(host: str = "8.8.8.8"):
    return network.ping(host)


@router.get("/network/dns")
async def dns_lookup(domain: str):
    return network.dns_lookup(domain)


@router.get("/network/traceroute")
async def traceroute(host: str = "8.8.8.8"):
    return network.traceroute(host)


@router.get("/network/ports")
async def port_scan(host: str):
    return network.port_scan(host)


@router.get("/network/firewall")
async def firewall_status():
    return network.firewall_status()


@router.get("/network/interfaces")
async def interfaces():
    return {"interfaces": network.network_interfaces()}


@router.get("/network/connections")
async def connections():
    return {"connections": network.active_connections()}


# ─── Forensics ──────────────────────────────────────────────────

@router.post("/forensics/hash")
async def hash_file(data: dict):
    return forensics.hash_file(data["path"], data.get("algorithms"))


@router.get("/forensics/metadata")
async def file_metadata(path: str):
    return forensics.file_metadata(path)


@router.get("/forensics/disks")
async def list_disks():
    return {"disks": forensics.list_disks()}


@router.get("/forensics/disk-usage")
async def disk_usage(path: str = "/"):
    return forensics.disk_usage(path)


@router.post("/forensics/strings")
async def strings_analysis(data: dict):
    return forensics.strings_analysis(data["path"], data.get("min_length", 6))


@router.post("/forensics/hexdump")
async def hex_dump(data: dict):
    return forensics.hex_dump(data["path"], data.get("offset", 0), data.get("length", 512))


@router.get("/forensics/timeline")
async def timeline(path: str):
    return {"events": forensics.timeline(path)}


# ─── Reverse Engineering ────────────────────────────────────────

@router.get("/reverse/file-type")
async def file_type(path: str):
    return re_engineer.file_type(path)


@router.get("/reverse/info")
async def binary_info(path: str):
    return re_engineer.binary_info(path)


@router.get("/reverse/disassemble")
async def disassemble(path: str, function: Optional[str] = None):
    return re_engineer.disassemble(path, function)


@router.get("/reverse/sections")
async def sections(path: str):
    return re_engineer.sections(path)


@router.get("/reverse/imports")
async def imports(path: str):
    return re_engineer.imports(path)


@router.get("/reverse/dependencies")
async def dependencies(path: str):
    return re_engineer.dependencies(path)


# ─── Malware Analysis ──────────────────────────────────────────

@router.post("/malware/static")
async def static_analysis(data: dict):
    return malware_analyzer.static_analysis(data["path"])


@router.post("/malware/yara")
async def generate_yara(data: dict):
    return malware_analyzer.yara_generate(data["path"])


@router.post("/malware/ioc")
async def extract_ioc(data: dict):
    return malware_analyzer.ioc_extract(data["path"])


# ─── Plugins ────────────────────────────────────────────────────

@router.get("/plugins")
async def list_plugins(enabled_only: bool = False):
    return {"plugins": plugin_system.list_plugins(enabled_only)}


@router.post("/plugins/{name}/activate")
async def activate_plugin(name: str):
    return {"success": plugin_system.activate_plugin(name)}


@router.post("/plugins/{name}/deactivate")
async def deactivate_plugin(name: str):
    return {"success": plugin_system.deactivate_plugin(name)}


@router.post("/plugins/discover")
async def discover_plugins():
    plugin_system.discover_plugins()
    return {"plugins": plugin_system.list_plugins()}


# ─── Extensions ─────────────────────────────────────────────────

@router.get("/extensions")
async def list_extensions():
    return {"extensions": ext_manager.list_extensions()}


@router.post("/extensions/install")
async def install_extension(data: dict):
    return ext_manager.install_extension(data["name"], data["version"], data.get("config"))


@router.delete("/extensions/{name}")
async def uninstall_extension(name: str):
    return ext_manager.uninstall_extension(name)


@router.post("/extensions/{name}/toggle")
async def toggle_extension(name: str, data: dict):
    return ext_manager.toggle_extension(name, data.get("enabled", True))


@router.get("/extensions/available")
async def available_extensions():
    return {"extensions": ext_manager.get_available_extensions()}


# ─── Voice ──────────────────────────────────────────────────────

@router.post("/voice/start")
async def start_voice():
    voice.start_listening()
    return {"listening": True}


@router.post("/voice/stop")
async def stop_voice():
    voice.stop_listening()
    return {"listening": False}


@router.post("/voice/speak")
async def speak(data: dict):
    voice.speak(data["text"])
    return {"success": True}


@router.get("/voice/status")
async def voice_status():
    return {"listening": voice.is_listening(), "speaking": voice.is_speaking()}


# ─── Workspace ──────────────────────────────────────────────────

@router.get("/workspaces")
async def list_workspaces():
    return {"workspaces": workspace_manager.list_workspaces()}


@router.post("/workspaces/create")
async def create_workspace(data: dict):
    w = workspace_manager.create_workspace(data.get("name", "New Workspace"))
    return {"id": w.id, "name": w.name}


@router.put("/workspaces/{wid}")
async def update_workspace_layout(wid: str, data: dict):
    return {"success": workspace_manager.update_layout(wid, data.get("layout", {}))}


@router.delete("/workspaces/{wid}")
async def delete_workspace(wid: str):
    return {"success": workspace_manager.delete_workspace(wid)}


# ─── Git ────────────────────────────────────────────────────────

@router.post("/git/{action}")
async def git_action(action: str, data: dict):
    import subprocess
    repo = data.get("repo", ".")
    cmd_map = {
        "status": "git status",
        "log": "git log --oneline -20",
        "branch": "git branch -a",
        "pull": "git pull",
        "push": "git push",
        "commit": f'git add -A && git commit -m "{data.get("message", "Update")}"',
        "diff": "git diff",
        "stash": "git stash",
    }
    cmd = cmd_map.get(action)
    if not cmd:
        return {"error": f"Unknown git action: {action}"}
    try:
        result = subprocess.run(cmd, shell=True, cwd=repo, capture_output=True, text=True, timeout=30)
        return {"output": result.stdout + result.stderr, "exit_code": result.returncode}
    except Exception as e:
        return {"error": str(e)}


# ─── Docker ─────────────────────────────────────────────────────

@router.post("/docker/{action}")
async def docker_action(action: str, data: dict):
    import subprocess
    cmd_map = {
        "ps": "docker ps -a --format '{{json .}}'",
        "images": "docker images --format '{{json .}}'",
        "logs": f'docker logs {data.get("container", "")}',
        "stop": f'docker stop {data.get("container", "")}',
        "start": f'docker start {data.get("container", "")}',
        "restart": f'docker restart {data.get("container", "")}',
        "rm": f'docker rm {data.get("container", "")}',
    }
    cmd = cmd_map.get(action)
    if not cmd:
        return {"error": f"Unknown docker action: {action}"}
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        return {"output": result.stdout + result.stderr, "exit_code": result.returncode}
    except Exception as e:
        return {"error": str(e)}


# ─── Updates ────────────────────────────────────────────────────

@router.get("/update/check")
async def check_updates():
    return updater.check_for_updates()


@router.post("/update/perform")
async def perform_update(data: dict):
    return updater.perform_update(data["download_url"])


# ─── LLM Generate ───────────────────────────────────────────────

@router.post("/generate")
async def generate(data: dict):
    result = await gemini.generate(data["prompt"], data.get("system"))
    return {"response": result}
