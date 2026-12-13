import io
import json
import unittest
from unittest.mock import patch
import chatgpt_login as auth
import mcp_bridge

class ChatGPTConnectTests(unittest.TestCase):
    def test_stream(self):
        raw=b'data: {"type":"response.output_text.delta","delta":"OK"}\n\ndata: {"type":"response.completed"}\n\n'
        with patch.object(auth,"access_token",return_value="test-token"), patch.object(auth,"_open",return_value=io.BytesIO(raw)) as send:
            self.assertEqual(auth.inference("example","test"),"OK")
            body=json.loads(send.call_args.args[1])
            self.assertIs(body["stream"],True)
            self.assertIs(body["store"],False)
            self.assertNotIn("max_output_tokens",body)
            self.assertEqual(send.call_args.args[0],auth.RESOURCE+"/responses")
    def test_incomplete_stream(self):
        with patch.object(auth,"access_token",return_value="test-token"), patch.object(auth,"_open",return_value=io.BytesIO(b'data: {"type":"response.output_text.delta","delta":"partial"}\n')):
            with self.assertRaises(RuntimeError):auth.inference("example","test")
    def test_unsupported_mcp_action(self):
        bridge=mcp_bridge.Bridge(None)
        self.assertIn("error",bridge.dispatch({"action":"arbitrary_shell"},0))
    def test_mcp_decline(self):
        bridge=mcp_bridge.Bridge(None)
        with patch.object(mcp_bridge.mb,"askyesno",return_value=False):
            self.assertEqual(bridge.dispatch({"action":"export"},0)["error"],"Declined locally")
