import os
import sys
import json
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from backend.app.core.config import Config


class TestConfig:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        self.orig_config_dir = None
        if hasattr(self, 'CONFIG_DIR'):
            self.orig_config_dir = CONFIG_DIR

    def test_config_defaults(self):
        cfg = Config()
        assert cfg.get("theme") == "dark-kali"
        assert cfg.get("language") == "en"
        assert cfg.get("font_size") == 14
        assert cfg.get("streaming") == True
        assert cfg.get("require_confirmation") == True
        assert cfg.get("audit_logging") == True

    def test_config_set_get(self):
        cfg = Config()
        cfg.set("test_key", "test_value")
        assert cfg.get("test_key") == "test_value"

    def test_config_save_load(self):
        cfg = Config()
        cfg.set("custom_setting", "custom_value")
        cfg2 = Config()
        assert cfg2.get("custom_setting") == "custom_value"

    def test_api_key_encryption(self):
        cfg = Config()
        cfg.set_gemini_key("test-api-key-12345")
        assert cfg.get_gemini_key() == "test-api-key-12345"
        assert cfg.get_all().get("gemini_api_key") == "***"
