"""VORTEX v0.1: experimental, explicit-peer UDP mesh for a trusted lab."""
import argparse
import getpass
import hashlib
import hmac
import json
import socket
import threading
import time
import uuid
from collections import OrderedDict

MAX_PACKET = 1200
MAX_TEXT = 400
MAX_HOPS = 8
MAX_SEEN = 4096
MAX_PEERS = 32

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def encode(body, key):
    raw = canonical(body)
    tag = hmac.new(key, raw, hashlib.sha256).hexdigest()
    packet = canonical({"body": body, "mac": tag})
    if len(packet) > MAX_PACKET:
        raise ValueError("packet too large")
    return packet

def decode(raw, key):
    if len(raw) > MAX_PACKET:
        raise ValueError("packet too large")
    envelope = json.loads(raw)
    if not isinstance(envelope, dict) or set(envelope) != {"body", "mac"}:
        raise ValueError("bad envelope")
    body, tag = envelope["body"], envelope["mac"]
    if not isinstance(body, dict) or not isinstance(tag, str):
        raise ValueError("bad types")
    expected = hmac.new(key, canonical(body), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("authentication failed")
    if set(body) != {"v", "id", "src", "text", "hops"}:
        raise ValueError("bad fields")
    if type(body["v"]) is not int or body["v"] != 1:
        raise ValueError("version")
    if type(body["hops"]) is not int or not 1 <= body["hops"] <= MAX_HOPS:
        raise ValueError("hop limit")
    for field in ("src", "id"):
        value = body[field]
        if not isinstance(value, str) or len(value) != 32 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("invalid identifier")
    if not isinstance(body["text"], str) or not 1 <= len(body["text"].encode("utf-8")) <= MAX_TEXT:
        raise ValueError("invalid text")
    return body

class Node:
    def __init__(self, bind, peers, key, on_message=None):
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError("use at least 32 random key bytes")
        self.peers = frozenset(peers)
        if len(self.peers) > MAX_PEERS:
            raise ValueError("too many peers")
        self.key = key
        self.id = uuid.uuid4().hex
        self.on_message = on_message or (lambda body: None)
        self.seen = OrderedDict()
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(bind)
        self.sock.settimeout(0.2)
        self.address = self.sock.getsockname()
        self.thread = None

    def remember(self, message_id):
        now = time.monotonic()
        with self.lock:
            while self.seen and (now - next(iter(self.seen.values())) > 300):
                self.seen.popitem(last=False)
            if message_id in self.seen:
                return False
            self.seen[message_id] = now
            while len(self.seen) > MAX_SEEN:
                self.seen.popitem(last=False)
            return True

    def forward(self, body, exclude=None):
        raw = encode(body, self.key)
        for peer in self.peers:
            if peer != exclude:
                try:
                    self.sock.sendto(raw, peer)
                except OSError:
                    pass

    def send(self, text, hops=4):
        body = {"v": 1, "id": uuid.uuid4().hex, "src": self.id, "text": text, "hops": hops}
        decode(encode(body, self.key), self.key)
        self.remember(body["id"])
        self.forward(body)
        return body["id"]

    def receive_loop(self):
        while not self.stop_event.is_set():
            try:
                raw, addr = self.sock.recvfrom(MAX_PACKET + 1)
            except socket.timeout:
                continue
            except OSError:
                break
            if addr not in self.peers:
                continue
            try:
                body = decode(raw, self.key)
                if not self.remember(body["id"]):
                    continue
                try:
                    self.on_message(dict(body))
                except Exception:
                    pass
                if body["hops"] > 1:
                    self.forward(dict(body, hops=body["hops"] - 1), exclude=addr)
            except (ValueError, TypeError, UnicodeError, RecursionError):
                continue

    def start(self):
        if self.thread is not None:
            raise RuntimeError("already started")
        self.thread = threading.Thread(target=self.receive_loop, daemon=True)
        self.thread.start()

    def close(self):
        self.stop_event.set()
        self.sock.close()
        if self.thread is not None:
            self.thread.join(timeout=1)

def endpoint(text):
    host, sep, port = text.rpartition(":")
    if not sep or not host:
        raise argparse.ArgumentTypeError("expected IPv4:port")
    try:
        socket.inet_pton(socket.AF_INET, host)
        port = int(port)
        if not 1 <= port <= 65535:
            raise ValueError()
    except (OSError, ValueError):
        raise argparse.ArgumentTypeError("expected numeric IPv4:port")
    return host, port

def main():
    parser = argparse.ArgumentParser(description="VORTEX lab mesh")
    parser.add_argument("--bind", type=endpoint, default=("127.0.0.1", 9101))
    parser.add_argument("--peer", type=endpoint, action="append", default=[])
    args = parser.parse_args()
    try:
        key = bytes.fromhex(getpass.getpass("Shared lab key (hex): "))
        node = Node(args.bind, args.peer, key, lambda b: print("\n" + b["src"][:8] + ": " + repr(b["text"]), flush=True))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    node.start()
    print("VORTEX", node.address, "ID", node.id, "| /quit exits")
    try:
        while True:
            text = input("> ")
            if text == "/quit":
                break
            if text:
                try:
                    node.send(text)
                except ValueError as exc:
                    print(exc)
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        node.close()

if __name__ == "__main__":
    main()
