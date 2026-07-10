#!/bin/bash
# KaliMind Installer for Kali Linux
set -e

echo "================================================"
echo "  KaliMind - AI Assistant for Kali Linux"
echo "  Installation Script"
echo "================================================"
echo ""

KALIMIND_DIR="$HOME/kalimind"
VENV_DIR="$KALIMIND_DIR/venv"

# Check OS
if [ ! -f /etc/os-release ] || ! grep -qi "kali\|debian\|ubuntu" /etc/os-release 2>/dev/null; then
    echo "[!] This installer is designed for Kali Linux/Debian-based systems."
    echo "    Continuing anyway..."
fi

echo "[*] Installing system dependencies..."
sudo apt-get update -qq
sudo apt-get install -y -qq python3 python3-pip python3-venv git curl wget \
    build-essential pkg-config libssl-dev libffi-dev \
    portaudio19-dev python3-pyaudio espeak ffmpeg 2>/dev/null || true

echo "[*] Setting up KaliMind directory..."
mkdir -p "$KALIMIND_DIR"
cp -r "$(dirname "$0")"/* "$KALIMIND_DIR/" 2>/dev/null || cp -r . "$KALIMIND_DIR/"

cd "$KALIMIND_DIR"

echo "[*] Creating Python virtual environment..."
python3 -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

echo "[*] Installing Python dependencies..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "[*] Setting up configuration directories..."
mkdir -p ~/.config/kalimind
mkdir -p ~/.local/share/kalimind/{logs,embeddings,workspaces,builds}
mkdir -p ~/KaliMind

echo "[*] Creating launcher script..."
cat > /tmp/kalimind << 'LAUNCHER'
#!/bin/bash
cd "$HOME/kalimind"
source "$HOME/kalimind/venv/bin/activate"
python3 -m backend.app.main "$@"
LAUNCHER
sudo mv /tmp/kalimind /usr/local/bin/kalimind
sudo chmod +x /usr/local/bin/kalimind

echo "[*] Creating desktop entry..."
cat > /tmp/kalimind.desktop << 'DESKTOP'
[Desktop Entry]
Name=KaliMind
Comment=AI Assistant for Kali Linux
Exec=kalimind
Terminal=false
Type=Application
Categories=Development;Utility;AI;
DESKTOP
sudo mv /tmp/kalimind.desktop /usr/share/applications/kalimind.desktop 2>/dev/null || true

echo ""
echo "================================================"
echo "  KaliMind installed successfully!"
echo ""
echo "  Run: kalimind"
echo "  Open: http://127.0.0.1:8765"
echo ""
echo "  NOTE: You need a Gemini API key."
echo "  Get one at: https://aistudio.google.com/apikey"
echo "================================================"
