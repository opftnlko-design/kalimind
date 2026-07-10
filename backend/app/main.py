import os
import sys
import json
import uvicorn
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

app = FastAPI(
    title="KaliMind",
    description="AI Assistant for Kali Linux",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from backend.app.core.config import config
from backend.app.core.logsys import logsys
from backend.app.core.security import security
from backend.app.database.db import db
from backend.app.api.routes import router

app.include_router(router)

FRONTEND_DIR = Path(__file__).parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

logger = logsys.get_logger("kalimind.main")

@app.on_event("startup")
async def startup():
    logger.info("KaliMind starting up")
    logsys.cleanup_old_logs(config.get("logs_retention_days", 30))
    from backend.app.plugins.system import plugin_system
    plugin_system.discover_plugins()

@app.on_event("shutdown")
async def shutdown():
    logger.info("KaliMind shutting down")
    db.close()
    from backend.app.terminal.engine import terminal_manager
    terminal_manager.cleanup()

@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0", "mode": "kali"}

@app.get("/api/config")
async def get_config():
    return config.get_all()

@app.post("/api/config")
async def update_config(data: dict):
    for k, v in data.items():
        if k == "gemini_api_key":
            config.set_gemini_key(v)
            from backend.app.llm.gemini import gemini
            gemini.initialize()
        else:
            config.set(k, v)
    return {"status": "ok"}

@app.post("/api/config/verify-key")
async def verify_api_key(data: dict):
    key = data.get("key", "")
    if not key:
        key = config.get_gemini_key()
    if not key:
        return {"valid": False, "error": "No API key provided"}
    try:
        import google.generativeai as genai
        genai.configure(api_key=key)
        models = genai.list_models()
        available = [m.name for m in models if "generateContent" in m.supported_generation_methods]
        if available:
            return {"valid": True, "models": available}
        return {"valid": False, "error": "No valid models found for this key"}
    except Exception as e:
        err = str(e)
        if "API_KEY_INVALID" in err or "invalid" in err.lower() or "not found" in err.lower() or "permission" in err.lower():
            return {"valid": False, "error": "Invalid API key"}
        if "quota" in err.lower() or "rate" in err.lower():
            return {"valid": True, "error": "Key valid but rate limited", "models": []}
        return {"valid": False, "error": err}

@app.get("/api/system/status")
async def system_status():
    import psutil
    info = {
        "cpu": psutil.cpu_percent(interval=0.1),
        "cpu_count": psutil.cpu_count(),
        "memory": psutil.virtual_memory()._asdict(),
        "disk": psutil.disk_usage("/")._asdict(),
        "swap": psutil.swap_memory()._asdict(),
        "network": psutil.net_io_counters()._asdict(),
        "processes": len(psutil.pids()),
        "uptime": int(psutil.boot_time()),
        "battery": None,
        "gpu": None,
    }
    if psutil.sensors_battery():
        batt = psutil.sensors_battery()
        info["battery"] = {"percent": batt.percent, "power_plugged": batt.power_plugged}
    try:
        import GPUtil as GPU
        gpus = GPU.getGPUs()
        if gpus:
            g = gpus[0]
            info["gpu"] = {"name": g.name, "load": g.load * 100, "memory_used": g.memoryUsed, "memory_total": g.memoryTotal, "temp": g.temperature}
    except:
        pass
    return info

@app.get("/api/system/services")
async def system_services():
    import subprocess
    try:
        result = subprocess.run(["systemctl", "list-units", "--type=service", "--no-pager", "--no-legend"],
                              capture_output=True, text=True, timeout=5)
        services = []
        for line in result.stdout.strip().split("\n"):
            parts = line.split()
            if len(parts) >= 4:
                services.append({"name": parts[0], "load": parts[1], "active": parts[2], "sub": parts[3]})
        return {"services": services}
    except:
        return {"services": []}

@app.get("/api/system/docker")
async def system_docker():
    import subprocess
    try:
        result = subprocess.run(["docker", "ps", "--format", "{{json .}}"],
                              capture_output=True, text=True, timeout=5)
        containers = []
        for line in result.stdout.strip().split("\n"):
            if line:
                try:
                    containers.append(json.loads(line))
                except:
                    pass
        return {"containers": containers}
    except:
        return {"containers": []}

@app.get("/api/logs/recent")
async def recent_logs(limit: int = 50):
    return {"commands": logsys.get_recent_commands(limit)}

@app.get("/api/audit/logs")
async def audit_logs(limit: int = 100):
    audit_file = Path.home() / ".local" / "share" / "kalimind" / "logs" / "audit.jsonl"
    if not audit_file.exists():
        return {"logs": []}
    entries = []
    with open(audit_file) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except:
                    pass
    return {"logs": entries[-limit:]}


if __name__ == "__main__":
    port = int(os.environ.get("KALIMIND_PORT", 8765))
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=port, reload=False)
