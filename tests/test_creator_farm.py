import unittest
from types import SimpleNamespace
import creator_farm as f
import creator_research as r

class FarmTests(unittest.TestCase):
    def test_limit_tools(self):
        items=[{"tool":"shell","query":"x"},{"tool":"youtube","query":"a"},{"tool":"youtube","query":"b"},{"tool":"web","query":"c"}]
        self.assertEqual(f.actions({"research":items},["youtube","web"]),[("youtube","a"),("youtube","b")])
    def test_no_local_fan_edit(self):
        with self.assertRaises(ValueError):f.validate(f.Job("Evil Morty edit",20,"Shorts 9:16",(),stocks=True))
    def test_safe_url(self):
        self.assertFalse(r.safe_url("javascript:alert(1)"))
        self.assertFalse(r.safe_url("https://user:pass@example.com/"))
        self.assertTrue(r.safe_url("https://www.youtube.com/watch?v=abc"))
    def test_srt(self):
        self.assertIn("00:00:00,000 --> 00:00:01,250",f.caption_srt([SimpleNamespace(duration=1.25,text="Титр")]))
