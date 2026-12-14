"""VORTEX Ultra: local, explicitly configured mesh console.

Compatible with the legacy v1 UDP wire format. Not an encrypted messenger.
"""
import argparse
import getpass
import ipaddress
import json
import sqlite3
import threading
import time
from pathlib import Path

from .node import Node, endpoint, MAX_PEERS, encode, decode


class History:
    """Optional bounded local history; never enabled implicitly."""
    def __init__(self, path, limit=1000):
        if not 1 <= limit <= 10000:
            raise ValueError("history limit must be 1..10000")
        self.limit = limit
        self.lock = threading.Lock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        try:
            self.db.execute("""CREATE TABLE IF NOT EXISTS messages (
                seq INTEGER PRIMARY KEY,
                message_id TEXT NOT NULL UNIQUE,
                source TEXT NOT NULL,
                direction TEXT NOT NULL CHECK(direction IN ('in','out')),
                text TEXT NOT NULL,
                received_at REAL NOT NULL
            )""")
            self.db.commit()
        except Exception:
            self.db.close()
            raise

    def add(self, body, direction):
        with self.lock, self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO messages "
                "(message_id,source,direction,text,received_at) VALUES (?,?,?,?,?)",
                (body["id"], body["src"], direction, body["text"], time.time()),
            )
            self.db.execute(
                "DELETE FROM messages WHERE seq IN "
                "(SELECT seq FROM messages ORDER BY seq DESC LIMIT -1 OFFSET ?)",
                (self.limit,),
            )

    def recent(self, limit=20):
        if not 1 <= limit <= 100:
            raise ValueError("query limit must be 1..100")
        with self.lock:
            rows = self.db.execute(
                "SELECT message_id,source,direction,text,received_at "
                "FROM messages ORDER BY seq DESC LIMIT ?", (limit,),
            ).fetchall()
        return [dict(zip(("id", "src", "direction", "text", "time"), row))
                for row in reversed(rows)]

    def close(self):
        with self.lock:
            self.db.close()


def local_endpoint(value):
    host, port = endpoint(value)
    if not ipaddress.ip_address(host).is_loopback:
        raise argparse.ArgumentTypeError("Ultra currently requires loopback IPv4")
    return host, port


class UltraNode(Node):
    def __init__(self, bind, peers, key, history=None, display=None):
        peers = frozenset(peers)
        if not all(ipaddress.ip_address(h).is_loopback for h, _ in [bind, *peers]):
            raise ValueError("Ultra requires loopback IPv4")
        if not 1 <= len(peers) <= MAX_PEERS or bind in peers:
            raise ValueError("configure distinct local peers other than this node")
        self.history = history
        self.display = display or (lambda body: None)
        self.metrics_lock = threading.Lock()
        self.metrics = dict(received=0, submitted=0, history_errors=0,
                            display_errors=0)
        self.started_at = time.monotonic()
        super().__init__(bind, peers, key, self._received)

    def _inc(self, key):
        with self.metrics_lock:
            self.metrics[key] += 1

    def _record(self, body, direction):
        if self.history is not None:
            try:
                self.history.add(body, direction)
            except sqlite3.Error:
                self._inc("history_errors")

    def _received(self, body):
        self._inc("received")
        self._record(body, "in")
        try:
            self.display(body)
        except Exception:
            self._inc("display_errors")

    def send(self, text, hops=4):
        message_id = super().send(text, hops)
        self._inc("submitted")
        self._record({"id": message_id, "src": self.id, "text": text}, "out")
        return message_id

    def snapshot(self):
        with self.metrics_lock:
            counters = dict(self.metrics)
        return dict(counters, node_id=self.id, peers=len(self.peers),
                    uptime_seconds=round(time.monotonic() - self.started_at, 2),
                    receiver_alive=bool(self.thread and self.thread.is_alive()),
                    history_enabled=self.history is not None)


def main(argv=None):
    parser = argparse.ArgumentParser(description="VORTEX Ultra local console")
    parser.add_argument("--bind", type=local_endpoint, default=("127.0.0.1", 9101))
    parser.add_argument("--peer", type=local_endpoint, action="append", required=True)
    parser.add_argument("--history", type=Path, help="opt in to plaintext SQLite history")
    parser.add_argument("--history-limit", type=int, default=1000)
    args = parser.parse_args(argv)
    history = None
    node = None
    try:
        key = bytes.fromhex(getpass.getpass("Shared lab key (hex): "))
        if args.history is not None:
            history = History(args.history, args.history_limit)
        node = UltraNode(args.bind, args.peer, key, history,
                         lambda b: print("\n" + b["src"][:8] + ": " + repr(b["text"]), flush=True))
        node.start()
        print("VORTEX Ultra | /stats /history /quit")
        print("Local only; no encryption; UDP delivery not guaranteed.")
        while True:
            line = input("> ")
            if line == "/quit":
                break
            if line == "/stats":
                print(json.dumps(node.snapshot(), indent=2))
            elif line == "/history":
                if history is None:
                    print("History disabled. Restart with --history PATH to enable.")
                else:
                    for row in history.recent():
                        print(row["direction"], row["src"][:8], repr(row["text"]))
            elif line:
                try:
                    node.send(line)
                except (ValueError, UnicodeError) as exc:
                    print("Message not submitted:", exc)
    except (EOFError, KeyboardInterrupt):
        pass
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(2, f"VORTEX: {exc}\n")
    finally:
        if node is not None:
            node.close()
        if history is not None:
            history.close()


if __name__ == "__main__":
    main()
