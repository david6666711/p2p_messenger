import json,unittest
from unittest.mock import patch
import media_hunter as h
import credential_store as store

class Vault:
    def __init__(self):self.data={}
    def get_password(self,s,k):return self.data.get((s,k))
    def set_password(self,s,k,v):
        if len(v.encode("utf-16-le"))>2560:raise ValueError("oversized")
        self.data[s,k]=v
    def delete_password(self,s,k):self.data.pop((s,k),None)

class RecoveryTests(unittest.TestCase):
    def test_retry(self):
        item={"title":"Forest.jpg","imageinfo":[{"mime":"image/jpeg","size":1000,"url":"https://upload.wikimedia.org/x.jpg","descriptionurl":"https://commons.wikimedia.org/wiki/File:Forest.jpg","extmetadata":{"LicenseShortName":{"value":"CC BY 4.0"},"Artist":{"value":"A"},"LicenseUrl":{"value":"http://creativecommons.org/licenses/by/4.0/"}}}]}
        with patch.object(h,"fetch",side_effect=[b'{"batchcomplete":true}',json.dumps({"query":{"pages":[item]}}).encode()]) as get:
            result=h.search("dark foggy forest landscape","image")
            self.assertEqual(len(result),1)
            self.assertEqual(get.call_count,2)
            self.assertTrue(result[0].license_url.startswith("https://"))
    def test_query_variants(self):
        self.assertEqual(h.query_variants("cinematic forest footage"),["forest"])
    def test_vault(self):
        b=Vault();raw=json.dumps({"token":"x"*15000})
        store.write(b,"test",raw)
        self.assertEqual(store.read(b,"test"),raw)
        store.write(b,"test","{}")
        self.assertEqual(store.read(b,"test"),"{}")
        self.assertEqual(len(b.data),2)
