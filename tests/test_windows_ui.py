import tempfile,unittest
from pathlib import Path
import clipboard_media as c
import windows_ui as ui

class WindowsUITests(unittest.TestCase):
    def test_quoted_path(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"тест видео.mp4";p.touch()
            self.assertEqual(c.media_paths(['"'+str(p)+'"',str(p)]),[str(p.resolve())])
    def test_path_objects_and_urls(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.mp4";p.touch()
            self.assertEqual(c.media_paths([p,"https://example.com/a.mp4"]),[str(p.resolve())])
    def test_russian_shortcuts(self):
        self.assertEqual(ui.KEYS["cyrillic_em"],"paste")
        self.assertEqual(ui.WIN_KEYS[86],"paste")
