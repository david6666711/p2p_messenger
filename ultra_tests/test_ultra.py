"""Local-only regression tests for Ultra and the existing v1 protocol."""
import secrets
import socket
import tempfile
import threading
import unittest
from pathlib import Path

from vortex.node import Node, encode, decode
from vortex.ultra import History, UltraNode, local_endpoint


class UltraTests(unittest.TestCase):
    def test_history_bound_and_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "chat.sqlite"
            history = History(path, 2)
            try:
                for i in [1, 1, 2, 3]:
                    history.add(dict(id=str(i), src="node", text=str(i)), "in")
                self.assertEqual([r["text"] for r in history.recent()], ["2", "3"])
            finally:
                history.close()
            reopened = History(path, 2)
            try:
                self.assertEqual(len(reopened.recent()), 2)
            finally:
                reopened.close()

    def test_explicit_local_endpoint(self):
        self.assertEqual(local_endpoint("127.0.0.1:9100"), ("127.0.0.1", 9100))
        with self.assertRaises(ValueError):
            UltraNode(("0.0.0.0", 0), [("127.0.0.1", 9100)], secrets.token_bytes(32))

    def test_two_way_legacy_compatibility(self):
        key = secrets.token_bytes(32)
        event = threading.Event()
        replies = []
        legacy_received = []
        legacy_event = threading.Event()
        def legacy_callback(body):
            legacy_received.append(body["text"])
            legacy_event.set()
        legacy = Node(("127.0.0.1", 0), [], key, legacy_callback)
        ultra = None
        try:
            def display(body):
                replies.append(body["text"])
                event.set()
            ultra = UltraNode(("127.0.0.1", 0), [legacy.address], key,
                              display=display)
            legacy.peers = frozenset([ultra.address])
            legacy.start()
            ultra.start()
            ultra.send("Привет")
            self.assertTrue(legacy_event.wait(3))
            self.assertEqual(legacy_received, ["Привет"])
            legacy.send("pong")
            self.assertTrue(event.wait(3))
            self.assertEqual(replies, ["pong"])
            self.assertEqual(ultra.snapshot()["received"], 1)
            self.assertEqual(ultra.snapshot()["submitted"], 1)
        finally:
            if ultra is not None:
                ultra.close()
            legacy.close()

    def test_wrong_key(self):
        import uuid
        body = dict(v=1, id=uuid.uuid4().hex, src=uuid.uuid4().hex,
                    text="test", hops=2)
        raw = encode(body, b"a" * 32)
        with self.assertRaises(ValueError):
            decode(raw, b"b" * 32)


if __name__ == "__main__":
    unittest.main()
