import unittest
from external_apis import parse, make_asset

class ExternalTests(unittest.TestCase):
    def test_youtube_reference_only(self):
        r=parse("YouTube","video",{"items":[{"id":{"videoId":"abcdefghijk"},"snippet":{"title":"Example","channelTitle":"Author"}}]})
        self.assertEqual(len(r),1);self.assertIsNone(r[0].asset)
    def test_spotify_reference_only(self):
        r=parse("Spotify","audio",{"tracks":{"items":[{"name":"Song","artists":[{"name":"Author"}],"external_urls":{"spotify":"https://open.spotify.com/track/example"}}]}})
        self.assertEqual(len(r),1);self.assertIsNone(r[0].asset)
    def test_cdn_allowlist(self):
        self.assertIsNone(make_asset("video","x","https://videos.pexels.com.evil.test/a.mp4","https://www.pexels.com/video/1","a","Pexels","https://www.pexels.com/license/","video/mp4"))
    def test_pexels(self):
        data={"videos":[{"id":1,"url":"https://www.pexels.com/video/1/","user":{"name":"A"},"video_files":[{"width":1280,"file_type":"video/mp4","link":"https://videos.pexels.com/video-files/1/a.mp4"}]}]}
        r=parse("Pexels","video",data);self.assertIsNotNone(r[0].asset)
    def test_freesound_nc(self):
        data={"results":[{"name":"sound","url":"https://freesound.org/people/a/sounds/1/","license":"https://creativecommons.org/licenses/by-nc/4.0/","previews":{"preview-hq-mp3":"https://cdn.freesound.org/a.mp3"}}]}
        self.assertIsNone(parse("Freesound","audio",data)[0].asset)
