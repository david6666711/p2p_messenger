import unittest
from unittest.mock import patch
import discovery as d
import network_engine as n

class DiscoveryTests(unittest.TestCase):
    def test_reference_only(self):
        data={"results":[{"id":"12345678-1234-1234-1234-123456789abc","title":"Forest","url":"https://evil.example/x.mp3","license":"by","license_version":"4.0"}]}
        item=d.parse_openverse(data,"audio")[0]
        self.assertIsNone(item.asset)
        self.assertTrue(item.source.startswith("https://openverse.org/audio/"))
    def test_artic_public_domain(self):
        data={"config":{"iiif_url":"https://www.artic.edu/iiif/2"},"data":[{"id":123,"title":"Art","image_id":"abc-123","is_public_domain":True},{"id":124,"image_id":"abc-124","is_public_domain":False}]}
        result=d.parse_artic(data)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0].asset.license,"CC0")
    def test_untrusted_endpoint(self):
        with self.assertRaises(ValueError):n.public_json("https://api.openverse.org.evil.example/v1/images/")
    def test_parallel_failure(self):
        def fail():raise RuntimeError("test")
        hits,errors=d._parallel([("bad",fail),("good",lambda:[1])])
        self.assertEqual(hits,[1]);self.assertEqual(len(errors),1)
    def test_automatic_no_reference_download(self):
        with patch.object(d,"commons_fallback",return_value=[]),patch.object(d,"search",side_effect=AssertionError("reference catalog must not enter automatic import")):
            hits,errors=d.automatic({"image":"forest"},{})
            self.assertEqual(hits,[]);self.assertEqual(errors,[])

    def test_commons_fallback(self):
        data={"results":[{"foreign_landing_url":"https://commons.wikimedia.org/wiki/File:Forest_photo.jpg"},{"foreign_landing_url":"https://untrusted.example/wiki/File:Bad.jpg"}]}
        with patch.object(d.media,"search",return_value=[]),patch.object(d.net,"public_json",return_value=data),patch.object(d.media,"lookup_commons",return_value=["verified"]) as verify:
            self.assertEqual(d.commons_fallback("forest","image"),["verified"])
            verify.assert_called_once_with(["File:Forest photo.jpg"],"image")
