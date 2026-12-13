import unittest
import source_relevance as r

class SourceRelevanceTests(unittest.TestCase):
    def test_named_character(self):
        for brief in ("эдит со злым Морти","Evil Morty edit","Minecraft trailer","Дроны-убийцы"):
            self.assertTrue(r.requires_original(brief))
        self.assertFalse(r.requires_original("forest storm"))
    def test_unrelated_portrait(self):
        self.assertFalse(r.relevant("evil morty","File:Helene Schjerfbeck, Self-Portrait, Black Background, 1915.jpg"))
        self.assertFalse(r.relevant("forest storm","File:Forest painting.jpg"))
        self.assertTrue(r.relevant("forest storm footage","File:Forest storm 2020.webm"))
