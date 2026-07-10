import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from backend.app.filesystem.manager import FileSystemManager


class TestFileSystem:
    def setup_method(self):
        self.fs = FileSystemManager()
        self.tmpdir = Path(tempfile.mkdtemp())
        (self.tmpdir / "test.txt").write_text("hello world")
        (self.tmpdir / "subdir").mkdir()

    def test_list_directory(self):
        result = self.fs.list_directory(str(self.tmpdir))
        assert "error" not in result
        assert len(result["entries"]) >= 2

    def test_read_file(self):
        path = str(self.tmpdir / "test.txt")
        result = self.fs.read_file(path)
        assert "error" not in result
        assert result["content"] == "hello world"

    def test_write_file(self):
        path = str(self.tmpdir / "newfile.txt")
        result = self.fs.write_file(path, "test content")
        assert result.get("success")
        assert Path(path).read_text() == "test content"

    def test_create_delete_file(self):
        path = str(self.tmpdir / "newfile.txt")
        result = self.fs.create_file(path)
        assert result.get("success")
        result = self.fs.delete(path)
        assert result.get("success")
        assert not Path(path).exists()

    def test_create_directory(self):
        path = str(self.tmpdir / "newdir")
        result = self.fs.create_directory(path)
        assert result.get("success")
        assert Path(path).is_dir()

    def test_rename(self):
        src = str(self.tmpdir / "test.txt")
        result = self.fs.rename(src, "renamed.txt")
        assert result.get("success")
        assert Path(self.tmpdir / "renamed.txt").exists()

    def test_copy_file(self):
        src = str(self.tmpdir / "test.txt")
        dst = str(self.tmpdir / "copy.txt")
        result = self.fs.copy(src, dst)
        assert result.get("success")
        assert Path(dst).exists()

    def test_move_file(self):
        src = str(self.tmpdir / "test.txt")
        dst = str(self.tmpdir / "moved.txt")
        result = self.fs.move(src, dst)
        assert result.get("success")
        assert Path(dst).exists()
        assert not Path(src).exists()

    def test_search(self):
        result = self.fs.search(str(self.tmpdir), "test")
        assert result.get("total", 0) >= 1

    def test_file_info(self):
        path = str(self.tmpdir / "test.txt")
        result = self.fs.get_file_info(path)
        assert result["name"] == "test.txt"
        assert result["type"] == "file"
