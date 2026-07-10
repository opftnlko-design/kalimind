# KaliMind

**AI Assistant for Kali Linux** - A production-ready native desktop application that integrates with your Kali Linux system to provide intelligent development, automation, cybersecurity, and Linux administration assistance.

## Features

- **AI Chat** - Natural language interface powered by Google Gemini
- **Terminal** - Integrated shell with command execution, error detection, and smart suggestions
- **File Manager** - Full filesystem operations with search, diff, archive support
- **Project Manager** - Create, manage, and organize projects with templates
- **Code Editor** - Built-in editor with syntax support for multiple languages
- **Compiler** - Automatic language detection, compilation, and error fixing
- **Package Manager** - Install, search, and manage packages across APT, PIP, Cargo, NPM, and more
- **Network Diagnostics** - Ping, DNS, traceroute, port scanning, firewall checks
- **Digital Forensics** - File hashing, strings analysis, hex dump, timeline generation
- **Reverse Engineering** - Binary analysis, disassembly, symbol inspection
- **Malware Analysis** - Static analysis, YARA rule generation, IOC extraction
- **Plugin System** - Extensible with hot-reload support
- **Memory System** - Persistent memory for commands, preferences, and project context
- **RAG Engine** - Index and search local files for context-aware AI responses
- **Workspace Management** - Multiple workspaces with persistent layout
- **Secure Storage** - Encrypted API key and credential storage
- **Audit Logging** - Complete audit trail for all privileged operations
- **Dashboard** - Real-time system monitoring (CPU, RAM, Disk, GPU, Network)

## Quick Start

### Prerequisites
- Kali Linux (or Debian/Ubuntu)
- Python 3.9+
- A Google Gemini API key ([get one here](https://aistudio.google.com/apikey))

### Installation

```bash
# Clone or download KaliMind
cd kalimind

# Run the installer
chmod +x install.sh
./install.sh

# Start KaliMind
kalimind
```

### Manual Setup

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the application
python -m backend.app.main
```

Open your browser to **http://127.0.0.1:8765**

## API Key Setup

1. Click **Settings** in the sidebar
2. Enter your Gemini API key
3. Select your preferred model
4. Click **Save Settings**

## Architecture

```
kalimind/
├── backend/
│   └── app/
│       ├── main.py           # Application entry point
│       ├── api/routes.py     # REST API endpoints
│       ├── core/             # Config, security, logging
│       ├── database/         # SQLite database layer
│       ├── llm/              # Gemini integration, memory, RAG
│       ├── terminal/         # Terminal engine
│       ├── filesystem/       # File manager
│       ├── projects/         # Project manager
│       ├── compiler/         # Build system
│       ├── packages/         # Package manager
│       ├── networking/       # Network diagnostics
│       ├── forensics/        # Digital forensics
│       ├── reverse/          # Reverse engineering
│       ├── malware/          # Malware analysis
│       ├── plugins/          # Plugin system
│       ├── extensions/       # Extension manager
│       ├── voice/            # Voice assistant
│       ├── workspace/        # Workspace management
│       └── updater/          # Update system
├── frontend/
│   ├── index.html            # Main UI
│   ├── css/style.css         # Styles
│   └── js/app.js             # Application logic
├── plugins/                  # Plugin directory
├── docs/                     # Documentation
└── requirements.txt          # Python dependencies
```

## Supported Languages

Python, C, C++, Rust, Go, Java, JavaScript, TypeScript, Bash, PHP, SQL, Lua, HTML, CSS, React, Vue, Svelte, Node.js, Assembly, Markdown, YAML, JSON

## Package Managers

APT, PIP, Cargo, NPM, Yarn, PNPM, Composer, Go, Gem, Flatpak, Snap, Git

## Security

- All API keys encrypted at rest using Fernet (symmetric encryption)
- Command confirmation for privileged/destructive operations
- Dangerous command detection and blocking
- Complete audit logging
- Path sanitization to prevent directory traversal
- Sandbox mode for risky commands

## License

MIT License - See LICENSE file for details.
