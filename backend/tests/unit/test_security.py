import sys
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from backend.app.core.security import SecurityManager


class TestSecurity:
    def setup_method(self):
        self.security = SecurityManager()

    def test_requires_confirmation(self):
        assert self.security.requires_confirmation("apt install nginx")
        assert self.security.requires_confirmation("rm -rf /tmp/test")
        assert self.security.requires_confirmation("sudo systemctl restart ssh")
        assert not self.security.requires_confirmation("ls -la")
        assert not self.security.requires_confirmation("echo hello")

    def test_is_dangerous(self):
        assert self.security.is_dangerous("rm -rf /")
        assert self.security.is_dangerous("dd if=/dev/zero of=/dev/sda")
        assert not self.security.is_dangerous("ls -la")
        assert not self.security.is_dangerous("cat /etc/hosts")

    def test_sanitize_path(self):
        with pytest.raises(PermissionError):
            self.security.sanitize_path("/etc/shadow")
        safe = self.security.sanitize_path("/home/user/test.txt")
        assert safe == "/home/user/test.txt"

    def test_hash_command(self):
        h1 = self.security.hash_command("ls -la")
        h2 = self.security.hash_command("ls -la")
        assert h1 == h2
        assert len(h1) == 16

    def test_generate_nonce(self):
        n1 = self.security.generate_nonce()
        n2 = self.security.generate_nonce()
        assert n1 != n2
        assert len(n1) == 32
