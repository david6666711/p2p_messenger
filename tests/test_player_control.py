import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import player_control as player

class PlayerTests(unittest.TestCase):
    def test_missing_video(self):
        with self.assertRaises(ValueError):player.launch("missing-video.mp4",{"mode":player.MODES[0]})
    def test_custom_player_args(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);exe=root/"My player.exe";video=root/"My video.mp4"
            exe.touch();video.touch()
            with patch.object(player.subprocess,"Popen") as start:
                player.launch(video,{"mode":player.MODES[1],"exe":str(exe)})
                start.assert_called_once_with([str(exe),str(video.resolve())],shell=False)
    def test_bad_exe(self):
        with tempfile.TemporaryDirectory() as d:
            video=Path(d)/"video.mp4";video.touch()
            with self.assertRaises(ValueError):player.launch(video,{"mode":player.MODES[1],"exe":"no-player.exe"})
