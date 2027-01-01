import socket
import unittest
from queue import Queue
from time import monotonic, sleep
from p2p_messenger import P2PMessenger, receive_packet


class DirectTest(unittest.TestCase):
    def test_fragmented_header(self):
        a,b = socket.socketpair()
        with a,b:
            a.sendall(b'\x00\x00\x00\x02{}')
            self.assertEqual(receive_packet(b), {})
            a.sendall(b'\x00\x00')
            a.close()
            with self.assertRaises(EOFError):
                receive_packet(b)

    def test_both_directions(self):
        a,b = P2PMessenger("Анна",0), P2PMessenger("Давид",0)
        self.addCleanup(a.node.stop)
        self.addCleanup(b.node.stop)
        qa,qb = Queue(), Queue()
        a.node.gui_callback, b.node.gui_callback = qa.put, qb.put
        self.assertTrue(a.connect_to_peer('127.0.0.1',b.node.port))
        self.assertFalse(a.connect_to_peer('127.0.0.1',b.node.port))
        a.send_message(b.node.node_id,"Привет!")
        self.assertEqual(qb.get(timeout=2)['content'],"Привет!")
        b.send_message(a.node.node_id,"Привет в ответ!")
        self.assertEqual(qa.get(timeout=2)['content'],"Привет в ответ!")
        a.node.stop()
        end = monotonic()+2
        while b.node.get_connected_peers() and monotonic()<end:
            sleep(.01)
        self.assertFalse(b.node.get_connected_peers())
