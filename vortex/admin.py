"""Local Windows test-network launcher and administrator window.

No public HTTP endpoint, no passwords stored on disk. Only loopback addresses.
The administrator controls only the processes started by this application.
"""
import argparse
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

from .node import Node
from .server import Relay

HOST = "127.0.0.1"
SERVER = (HOST, 9100)
PORTS = (9101, 9102)
KEY_ENV = "VORTEX_LOCAL_SESSION_KEY"
ROOT = Path(__file__).resolve().parent.parent


def client(port):
    key = bytes.fromhex(os.environ.pop(KEY_ENV, ""))
    if len(key) != 32:
        raise SystemExit("Start the client from the VORTEX administrator.")
    node = Node((HOST, port), [SERVER], key,
                lambda body: print("\n" + body["src"][:8] + ": " + repr(body["text"]), flush=True))
    try:
        node.start()
        print(f"VORTEX client {port} | /quit exits", flush=True)
        while True:
            message = input("> ")
            if message == "/quit":
                break
            if message:
                try:
                    node.send(message)
                except ValueError as exc:
                    print(exc)
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        node.close()


class Session:
    def __init__(self):
        self.relay = None
        self.key = None
        self.started = None
        self.children = {}

    def start(self):
        if self.relay is not None:
            return
        key = secrets.token_bytes(32)
        relay = Relay(SERVER, [(HOST, port) for port in PORTS], key)
        try:
            relay.start()
        except Exception:
            relay.close()
            raise
        self.relay, self.key, self.started = relay, key, time.monotonic()
        try:
            for port in PORTS:
                self.start_client(port)
        except Exception:
            self.stop()
            raise

    def start_client(self, port):
        if port not in PORTS or self.relay is None:
            raise RuntimeError("Start the local server first.")
        old = self.children.get(port)
        if old is not None and old.poll() is None:
            return
        env = dict(os.environ)
        env[KEY_ENV] = self.key.hex()
        self.children[port] = subprocess.Popen(
            [sys.executable, "-m", "vortex.admin", "--client", str(port)],
            cwd=str(ROOT), env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)

    def stop_client(self, port):
        child = self.children.get(port)
        if child is None:
            return
        if child.poll() is None:
            try:
                child.terminate()
            except ProcessLookupError:
                pass
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=2)
        self.children.pop(port, None)

    def stop(self):
        try:
            for port in PORTS:
                self.stop_client(port)
        finally:
            if self.relay is not None:
                self.relay.close()
            self.relay = self.key = self.started = None


def gui():
    if os.name != "nt":
        raise SystemExit("This automatic launcher is for Windows.")
    import tkinter as tk
    from tkinter import messagebox

    session = Session()
    root = tk.Tk()
    root.title("VORTEX | ADMIN")
    root.geometry("560x430")
    root.minsize(520, 410)
    root.configure(bg="#15131d")
    fg, muted, panel = "#eee9fa", "#bcb0d4", "#241d36"
    tk.Label(root, text="VORTEX  /  ADMIN", font=("Segoe UI", 22, "bold"),
             bg="#15131d", fg=fg).pack(anchor="w", padx=24, pady=(20, 0))
    tk.Label(root, text="Local relay • 127.0.0.1:9100", font=("Segoe UI", 11),
             bg="#15131d", fg=muted).pack(anchor="w", padx=24, pady=(2, 14))
    status = tk.StringVar(value="Остановлен")
    clients = {p: tk.StringVar(value="Остановлен") for p in PORTS}
    stats = tk.StringVar(value="Сообщения: 0")
    def action(fn):
        try:
            fn()
        except Exception as exc:
            messagebox.showerror("VORTEX", str(exc), parent=root)
    def button(parent, label, fn):
        return tk.Button(parent, text=label, command=lambda: action(fn),
                         bg="#6743a8", fg="white", activebackground="#8862ca",
                         activeforeground="white", relief="flat", padx=10, pady=6)
    frame = tk.Frame(root, bg=panel, padx=14, pady=12)
    frame.pack(fill="x", padx=24)
    tk.Label(frame, textvariable=status, font=("Segoe UI", 13, "bold"),
             bg=panel, fg=fg).pack(anchor="w")
    tk.Label(frame, textvariable=stats, bg=panel, fg=muted).pack(anchor="w", pady=(4, 8))
    controls = tk.Frame(frame, bg=panel)
    controls.pack(fill="x")
    button(controls, "Запустить всё", session.start).pack(side="left", padx=(0, 6))
    button(controls, "Остановить всё", session.stop).pack(side="left", padx=(0, 6))
    def restart():
        session.stop()
        session.start()
    button(controls, "Перезапуск", restart).pack(side="left")
    for port in PORTS:
        row = tk.Frame(root, bg=panel, padx=10, pady=8)
        row.pack(fill="x", padx=24, pady=(9, 0))
        tk.Label(row, text=f"Клиент :{port}", bg=panel, fg=fg).pack(side="left")
        tk.Label(row, textvariable=clients[port], bg=panel, fg=muted).pack(side="left", padx=8)
        button(row, "Стоп", lambda p=port: session.stop_client(p)).pack(side="right")
        button(row, "Открыть", lambda p=port: session.start_client(p)).pack(side="right", padx=5)
    tk.Label(root, text="Закрытая тестовая сеть. UDP без шифрования.\nКлюч новый при каждом запуске; сообщения не сохраняются.",
             bg="#15131d", fg=muted, justify="left").pack(anchor="w", padx=24, pady=12)
    def refresh():
        relay = session.relay
        alive = relay is not None and relay.thread is not None and relay.thread.is_alive()
        status.set("Сервер работает" if alive else "Сервер остановлен")
        elapsed = int(time.monotonic() - session.started) if alive else 0
        stats.set(f"Сообщения: {relay.accepted if relay else 0}  |  Время: {elapsed} с  |  Настроено узлов: {len(relay.peers) if relay else 0}")
        for port in PORTS:
            process = session.children.get(port)
            clients[port].set("Процесс запущен" if process is not None and process.poll() is None else "Остановлен")
        root.after(500, refresh)
    def close():
        try:
            session.stop()
        finally:
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)
    root.after(150, lambda: action(session.start))
    refresh()
    try:
        root.mainloop()
    finally:
        session.stop()


def main():
    parser = argparse.ArgumentParser(description="VORTEX local administrator")
    parser.add_argument("--client", type=int, choices=PORTS)
    args = parser.parse_args()
    if args.client is not None:
        client(args.client)
    else:
        gui()


if __name__ == "__main__":
    main()
