import os
import json
import importlib
import inspect
from pathlib import Path
from typing import Dict, List, Optional, Callable

from backend.app.core.logsys import logsys
from backend.app.database.db import db

logger = logsys.get_logger("kalimind.plugins")

PLUGIN_DIR = Path(__file__).parent.parent.parent / "plugins"


class Plugin:
    def __init__(self, name: str, version: str, description: str, author: str, entry_point: Callable):
        self.name = name
        self.version = version
        self.description = description
        self.author = author
        self.entry_point = entry_point
        self.enabled = True
        self.instance = None

    def activate(self):
        if self.entry_point:
            try:
                self.instance = self.entry_point()
                logger.info(f"Plugin activated: {self.name}")
                return True
            except Exception as e:
                logger.error(f"Failed to activate plugin {self.name}: {e}")
                return False
        return False

    def deactivate(self):
        self.instance = None
        self.enabled = False
        logger.info(f"Plugin deactivated: {self.name}")


class PluginSystem:
    def __init__(self):
        self._plugins: Dict[str, Plugin] = {}
        self._hooks: Dict[str, List[str]] = {}

    def discover_plugins(self):
        PLUGIN_DIR.mkdir(parents=True, exist_ok=True)
        for plugin_file in PLUGIN_DIR.glob("*.py"):
            if plugin_file.name.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(
                    plugin_file.stem, str(plugin_file)
                )
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    if hasattr(module, "plugin_info"):
                        info = module.plugin_info
                        plugin = Plugin(
                            name=info.get("name", plugin_file.stem),
                            version=info.get("version", "0.1.0"),
                            description=info.get("description", ""),
                            author=info.get("author", "Unknown"),
                            entry_point=getattr(module, "activate", None),
                        )
                        self._plugins[plugin.name] = plugin
                        logger.info(f"Discovered plugin: {plugin.name} v{plugin.version}")
            except Exception as e:
                logger.error(f"Failed to load plugin {plugin_file.name}: {e}")

    def activate_plugin(self, name: str) -> bool:
        plugin = self._plugins.get(name)
        if plugin and plugin.activate():
            plugin.enabled = True
            db.execute("INSERT OR REPLACE INTO plugins (id, name, version, enabled, installed_at) VALUES (?, ?, ?, ?, ?)",
                      (name, name, plugin.version, 1, __import__("time").strftime("%Y-%m-%dT%H:%M:%SZ")))
            return True
        return False

    def deactivate_plugin(self, name: str) -> bool:
        plugin = self._plugins.get(name)
        if plugin:
            plugin.deactivate()
            db.execute("UPDATE plugins SET enabled = 0 WHERE name = ?", (name,))
            return True
        return False

    def get_plugin(self, name: str) -> Optional[Plugin]:
        return self._plugins.get(name)

    def list_plugins(self, enabled_only: bool = False) -> List[dict]:
        plugins = []
        for p in self._plugins.values():
            if enabled_only and not p.enabled:
                continue
            plugins.append({
                "name": p.name,
                "version": p.version,
                "description": p.description,
                "author": p.author,
                "enabled": p.enabled,
            })
        return plugins

    def register_hook(self, hook_name: str, plugin_name: str):
        if hook_name not in self._hooks:
            self._hooks[hook_name] = []
        self._hooks[hook_name].append(plugin_name)

    def trigger_hook(self, hook_name: str, *args, **kwargs):
        results = []
        for plugin_name in self._hooks.get(hook_name, []):
            plugin = self._plugins.get(plugin_name)
            if plugin and plugin.enabled and plugin.instance:
                try:
                    handler = getattr(plugin.instance, f"on_{hook_name}", None)
                    if handler:
                        result = handler(*args, **kwargs)
                        results.append({"plugin": plugin_name, "result": result})
                except Exception as e:
                    logger.error(f"Hook {hook_name} failed for {plugin_name}: {e}")
        return results


plugin_system = PluginSystem()
