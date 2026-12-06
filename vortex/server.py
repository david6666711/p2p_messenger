"""VORTEX relay for a small, trusted, explicitly configured UDP network.

Run: python -m vortex.server --bind 127.0.0.1:9100 --peer 127.0.0.1:9101 --peer 127.0.0.1:9102
Test: python -m vortex.server --self-test
No external dependencies. UDP is best-effort; HMAC is not encryption.
"""
import argparse
import getpass
import secrets
import threading
import time

from .node import MAX_PEERS, Node, endpoint


class Relay(Node):
    def __init__(self, bind, peers, key):
        self._accepted = 0
        self._stats_lock = threading.Lock()
        super().__init__(bind, peers, key, self._count)

    def _count(self, _body):
        with self._stats_lock:
            self._accepted += 1

    @property
    def accepted(self):
        with self._stats_lock:
            return self._accepted


def self_test():
    """Two existing clients exchange messages via a relay on loopback."""
    key = secrets.token_bytes(32)
    relay = Relay(("127.0.0.1", 0), [], key)
    clients = []
    received = [[], []]
    events = [threading.Event(), threading.Event()]
    try:
        def callback(i):
            def receive(body):
                received[i].append(body["text"])
                events[i].set()
            return receive

        for i in range(2):
            clients.append(Node(("127.0.0.1", 0), [relay.address], key, callback(i)))
        # All endpoints are assigned before any receiver thread starts.
        relay.peers = frozenset(client.address for client in clients)
        relay.start()
        for client in clients:
            client.start()
        for src, dst, msg in [(0, 1, "ping"), (1, 0, "pong")]:
            clients[src].send(msg, hops=2)
            if not events[dst].wait(2) or received[dst] != [msg]:
                raise RuntimeError("relay delivery failed")
        if relay.accepted != 2:
            raise RuntimeError("unexpected accepted message count")
        print("PASS: two-way relay delivery; 2 messages accepted.")
    finally:
        for client in clients:
            client.close()
        relay.close()


def main():
    parser = argparse.ArgumentParser(description="VORTEX trusted-network UDP relay")
    parser.add_argument("--bind", type=endpoint, default=("127.0.0.1", 9100))
    parser.add_argument("--peer", type=endpoint, action="append", default=[])
    parser.add_argument("--stats-interval", type=int, default=30)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    peers = frozenset(args.peer)
    if not 1 <= len(peers) <= MAX_PEERS:
        parser.error(f"configure 1 to {MAX_PEERS} distinct --peer endpoints")
    if any(host in ("0.0.0.0", "255.255.255.255") for host, _ in peers):
        parser.error("peers must have explicit unicast IPv4 addresses")
    if args.bind in peers:
        parser.error("relay cannot be its own peer")
    if args.stats_interval < 1:
        parser.error("--stats-interval must be positive")
    try:
        key = bytes.fromhex(getpass.getpass("Shared lab key (hex): "))
        relay = Relay(args.bind, peers, key)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    try:
        relay.start()
        print(f"VORTEX relay listening on {relay.address}; peers={len(peers)}", flush=True)
        print("UDP best-effort; trusted network only. Ctrl+C stops.", flush=True)
        while True:
            time.sleep(args.stats_interval)
            print(f"accepted={relay.accepted} peers={len(peers)}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        relay.close()


if __name__ == "__main__":
    main()
