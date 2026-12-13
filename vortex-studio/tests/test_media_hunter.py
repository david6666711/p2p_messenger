import unittest
from unittest.mock import patch
import media_hunter as h

class SearchTests(unittest.TestCase):
    def test_results(self):
        def page(license, url="https://upload.wikimedia.org/test.mp4"):
            return {"title":"File:Test.mp4","imageinfo":[{"mime":"video/mp4","size":100,"url":url,
                "descriptionurl":"https://commons.wikimedia.org/wiki/File:Test.mp4","extmetadata":{
                    "LicenseShortName":{"value":license},"LicenseUrl":{"value":"https://creativecommons.org/licenses/by/4.0/"},
                    "Artist":{"value":"Example"}}}]}
        data={"query":{"pages":[page("CC BY 4.0"),page("CC BY-SA 4.0"),page("CC BY-NC 4.0"),
                               page("CC0","https://example.com/a.mp4")]}}
        self.assertEqual(len(h.parse_results(data,"video")),1)
        self.assertEqual(h.parse_results(data,"audio"),[])
    def test_queries(self):
        with patch("ai_director.request",return_value='{"video":"forest","image":"island","audio":"storm"}'):
            self.assertEqual(h.queries("OpenRouter","free","fake","test")["audio"],"storm")
        with patch("ai_director.request",return_value='{"video":"https://bad.example","image":"island","audio":"storm"}'):
            with self.assertRaises(ValueError):h.queries("OpenRouter","free","fake","test")
    def test_url(self):
        self.assertFalse(h.allowed("https://upload.wikimedia.org.evil.test/x","upload.wikimedia.org"))
        self.assertFalse(h.allowed("http://upload.wikimedia.org/x","upload.wikimedia.org"))

if __name__=="__main__":
    unittest.main()
