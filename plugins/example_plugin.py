"""
Example KaliMind Plugin
Place this file in the plugins/ directory to enable it.
"""

plugin_info = {
    "name": "example-plugin",
    "version": "1.0.0",
    "description": "Example plugin demonstrating the KaliMind plugin system",
    "author": "KaliMind Team",
}


def activate():
    """Called when the plugin is activated."""
    print("[ExamplePlugin] Activated!")
    return ExamplePlugin()


class ExamplePlugin:
    def __init__(self):
        self.name = "Example Plugin"

    def on_chat_message(self, message: str) -> str:
        """Hook: called before a chat message is processed."""
        return message

    def on_command_execute(self, command: str) -> str:
        """Hook: called before a command is executed."""
        print(f"[ExamplePlugin] Command: {command}")
        return command

    def on_file_open(self, path: str) -> str:
        """Hook: called when a file is opened."""
        print(f"[ExamplePlugin] File opened: {path}")
        return path

    def get_help(self) -> str:
        return "Example Plugin: Demonstrates KaliMind plugin functionality."
