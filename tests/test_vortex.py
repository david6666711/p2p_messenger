import queue
import unittest
from vortex.node import Node, encode, decode, MAX_PACKET

KEY = b"test-only-key-not-for-production!!"

class ProtocolTests(unittest.TestCase):
    def test_roundtrip(self):
        body = {"v": 1, "id": "a"*32, "src": "b"*32, "text": "Привет", "hops": 4}
        self.assertEqual(decode(encode(body, KEY), KEY), body)

    def test_wrong_key(self):
        body = {"v": 1, "id": "a"*32, "src": "b"*32, "text": "hello", "hops": 4}
        with self.assertRaises(ValueError):
            decode(encode(body, KEY), b"x"*32)

    def test_oversized(self):
        with self.assertRaises(ValueError):
            decode(b"x"*(MAX_PACKET+1), KEY)

    def test_three_nodes(self):
        received = queue.Queue()
        nodes = []
        try:
            a = Node(("127.0.0.1", 0), [], KEY)
            nodes.append(a)
            b = Node(("127.0.0.1", 0), [a.address], KEY)
            nodes.append(b)
            c = Node(("127.0.0.1", 0), [b.address], KEY, received.put)
            nodes.append(c)
            a.peers = frozenset([b.address])
            b.peers = frozenset([a.address, c.address])
            for n in nodes:
                n.start()
            mid = a.send("hello mesh")
            result = received.get(timeout=3)
            self.assertEqual(result["id"], mid)
            self.assertEqual(result["text"], "hello mesh")
            self.assertEqual(result["hops"], 3)
        finally:
            for n in nodes:
                n.close()

    def test_duplicate_cache(self):
        n = Node(("127.0.0.1", 0), [], KEY)
        try:
            self.assertTrue(n.remember("id"))
            self.assertFalse(n.remember("id"))
        finally:
            n.close()

if __name__ == "__main__":
    unittest.main()
