import os
import sys
import socket
import json
import struct
import hashlib
import time
import uuid
import threading
import importlib.util
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue
import customtkinter as ctk
from tkinter import filedialog, messagebox

# ==========================================
# 1. СИСТЕМА ПЛАГИНОВ И МОДОВ ДЛЯ МОДОДЕЛОВ
# ==========================================

class PluginManager:
    """Управляет динамической загрузкой модов и плагинов из папки plugins/"""
    def __init__(self, app_instance):
        self.app = app_instance
        self.plugins = {}
        self.plugins_dir = Path("plugins")
        self.plugins_dir.mkdir(exist_ok=True)

    def load_plugins(self):
        """Сканирует папку и загружает все скрипты мододелов"""
        print("[🔧 PluginManager] Сканирование папки плагинов...")
        self.plugins.clear()
        for file in self.plugins_dir.glob("*.py"):
            if file.name.startswith("__"):
                continue
            try:
                mod_name = file.stem
                spec = importlib.util.spec_from_file_location(mod_name, file)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)

                # Если у плагина есть класс Plugin, инициализируем его
                if hasattr(module, "Plugin"):
                    plugin_instance = module.Plugin(self.app)
                    plugin_instance.on_load()
                    self.plugins[mod_name] = plugin_instance
                    print(f"  ✓ Мод успешно загружен: {mod_name}")
            except Exception as e:
                print(f"  ❌ Ошибка загрузки мода {file.name}: {e}")

    def trigger_hook(self, hook_name, *args, **kwargs):
        """Позволяет модам перехватывать события (например, новые сообщения)"""
        for name, plugin in self.plugins.items():
            if hasattr(plugin, hook_name):
                try:
                    getattr(plugin, hook_name)(*args, **kwargs)
                except Exception as e:
                    print(f"❌ Ошибка в хуке {hook_name} мода {name}: {e}")

# ==========================================
# 2. СЕТЕВОЕ ЯДРО СВЯЗИ С BIT_TORRENT DHT
# ==========================================

class TorrentDHTDiscovery:
    def __init__(self, node_id, port):
        self.node_id = node_id
        self.port = port
        self.running = False
        self.sock = None
        self.known_nodes = [("bittorrent.com", 6881), ("utorrent.com", 6881)]

    def start(self):
        self.running = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind(('0.0.0.0', self.port + 10))
        except:
            pass

    def announce_room(self, room_name):
        info_hash = hashlib.sha1(room_name.encode('utf-8')).hexdigest()[:20]
        for host, port in self.known_nodes:
            query = {
                "t": "aa",
                "y": "q",
                "q": "get_peers",
                "a": {"id": self.node_id.encode('utf-8').hex()[:20], "info_hash": info_hash}
            }
            try:
                self.sock.sendto(json.dumps(query).encode('utf-8'), (host, port))
            except:
                pass

MAX_FRAME = 65536


def read_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


def receive_packet(sock):
    size, = struct.unpack("!I", read_exact(sock, 4))
    if not 0 < size <= MAX_FRAME:
        raise ValueError("Invalid frame size")
    packet = json.loads(read_exact(sock, size).decode("utf-8"))
    if not isinstance(packet, dict):
        raise ValueError("Expected object")
    return packet


def send_packet(sock, packet):
    data = json.dumps(packet, ensure_ascii=False).encode("utf-8")
    if len(data) > MAX_FRAME:
        raise ValueError("Message too long")
    sock.sendall(struct.pack("!I", len(data)) + data)


def close_socket(sock):
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    sock.close()


class P2PNode:
    def __init__(self, name, port):
        self.node_id = str(uuid.uuid4())[:8]
        self.node_name = name
        self.port = port
        self.peers = {}
        self.connected_peers = {}
        self.dht = TorrentDHTDiscovery(self.node_id, self.port)
        self.message_queue = Queue()
        self.running = False
        self.tcp_socket = None
        self.gui_callback = None

        self.lock = threading.Lock()

    def start(self):
        self.tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.tcp_socket.bind(('0.0.0.0', self.port))
            self.port = self.tcp_socket.getsockname()[1]
            self.tcp_socket.listen(10)
            self.tcp_socket.settimeout(0.5)
        except Exception:
            self.tcp_socket.close()
            raise
        self.running = True
        threading.Thread(target=self._listen_tcp, daemon=True).start()
        threading.Thread(target=self._process_queue, daemon=True).start()

    def _listen_tcp(self):
        while self.running:
            try:
                sock, addr = self.tcp_socket.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self._handle_tcp, args=(sock, addr), daemon=True).start()

    def handshake(self, sock, addr, outgoing):
        sock.settimeout(5)
        hello = dict(type="peer_discovery", from_id=self.node_id,
                     from_name=self.node_name, port=self.port)
        if outgoing:
            send_packet(sock, hello)
        pkt = receive_packet(sock)
        pid, name = pkt.get("from_id"), pkt.get("from_name")
        if (pkt.get("type") != "peer_discovery" or not isinstance(pid, str)
                or not pid or pid == self.node_id or len(pid) > 64
                or not isinstance(name, str) or not 1 <= len(name) <= 64):
            raise ValueError("Invalid peer")
        with self.lock:
            if not self.running or pid in self.connected_peers:
                raise ValueError("Duplicate or closed peer")
            if not outgoing:
                send_packet(sock, hello)
            sock.settimeout(None)
            self.connected_peers[pid] = sock
            self.peers[pid] = dict(name=name, port=pkt.get('port'), ip=addr[0], id=pid)
        return pid

    def _handle_tcp(self, sock, addr, pid=None):
        try:
            if pid is None:
                pid = self.handshake(sock, addr, False)
            while self.running:
                pkt = receive_packet(sock)
                if pkt.get('type') != 'text' or pkt.get('from_id') != pid:
                    break
                if not isinstance(pkt.get('content'), str):
                    break
                with self.lock:
                    if self.connected_peers.get(pid) is not sock:
                        break
                    pkt['from_name'] = self.peers[pid]['name']
                if self.gui_callback:
                    self.gui_callback(pkt)
        except (OSError, EOFError, ValueError, RecursionError):
            pass
        finally:
            with self.lock:
                if self.connected_peers.get(pid) is sock:
                    self.connected_peers.pop(pid)
                    self.peers.pop(pid)
            close_socket(sock)

    def _process_queue(self):
        while self.running:
            try:
                pid, pkt, _ = self.message_queue.get(timeout=0.5)
            except Empty:
                continue
            with self.lock:
                sock = self.connected_peers.get(pid)
            if sock is not None:
                try:
                    send_packet(sock, pkt)
                    continue
                except (OSError, ValueError):
                    close_socket(sock)
            if self.gui_callback:
                self.gui_callback(dict(type='error', content='Сообщение не отправлено. Проверьте соединение.'))

    def stop(self):
        with self.lock:
            self.running = False
            sockets = list(self.connected_peers.values())
            self.connected_peers.clear()
            self.peers.clear()
        if self.tcp_socket:
            self.tcp_socket.close()
        if self.dht.sock:
            self.dht.sock.close()
        for sock in sockets:
            close_socket(sock)

    def get_connected_peers(self):
        with self.lock:
            return self.peers.copy()


class P2PMessenger:
    def __init__(self, username, port):
        self.node = P2PNode(username, port)
        self.node.start()

    def connect_to_peer(self, host, port):
        sock = None
        try:
            sock = socket.create_connection((host, port), timeout=5)
            addr = sock.getpeername()
            pid = self.node.handshake(sock, addr, True)
            threading.Thread(target=self.node._handle_tcp, args=(sock, addr, pid), daemon=True).start()
            return True
        except (OSError, EOFError, ValueError, RecursionError, OverflowError):
            if sock is not None:
                close_socket(sock)
            return False

    def send_message(self, peer_id, text):
        packet = {
            'type': 'text',
            'from_id': self.node.node_id,
            'from_name': self.node.node_name,
            'content': text
        }
        self.node.message_queue.put((peer_id, packet, True))

    def get_node_info(self):
        return {
            'node_id': self.node.node_id,
            'node_name': self.node.node_name,
            'port': self.node.port,
            'connected_peers': len(self.node.get_connected_peers())
        }

# ==========================================
# 3. КРАСИВЫЙ ГРАФИЧЕСКИЙ ИНТЕРФЕЙС С ВКЛАДКАМИ
# ==========================================

class BeautifulP2PApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("P2P BitTorrent Node - Premium Modded Edition")
        self.geometry("1100x700")

        self.messenger = None
        self.current_peer_id = None
        self.conversations = defaultdict(list)

        # Запуск менеджера модов
        self.plugin_manager = PluginManager(self)

        self._build_ui()

        self.events = Queue()
        self.visible_peers = {}
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    def _build_ui(self):
        # Настройка сетки вкладок (Верхнее меню табов)
        self.tab_view = ctk.CTkTabview(
            self,
            segmented_button_fg_color="#1e1f22",
            segmented_button_selected_color="#0066cc"
        )
        self.tab_view.pack(fill="both", expand=True, padx=10, pady=10)

        # Создаем встроенные стандартные вкладки
        self.tab_chat = self.tab_view.add("💬 Главный Чат и Сеть")
        self.tab_settings = self.tab_view.add("⚙️ Настройки и Темы")
        self.tab_mods = self.tab_view.add("🔧 Моды и Плагины")

        self._build_chat_tab()
        self._build_settings_tab()
        self._build_mods_tab()

    def _build_chat_tab(self):
        """Интерфейс вкладки чата"""
        self.tab_chat.grid_columnconfigure(0, weight=0, minsize=310)
        self.tab_chat.grid_columnconfigure(1, weight=1)
        self.tab_chat.grid_rowconfigure(0, weight=1)

        # Левая боковая панель внутри вкладки
        left = ctk.CTkFrame(self.tab_chat, fg_color="#1e1f22", corner_radius=8)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,5), pady=5)

        # Настройка сервера
        f1 = ctk.CTkFrame(left, fg_color="#2b2d31")
        f1.pack(fill="x", padx=10, pady=5)
        self.u_in = ctk.CTkEntry(f1, placeholder_text="Имя сервера")
        self.u_in.pack(fill="x", padx=10, pady=5)
        self.u_in.insert(0, "BitTorrent-ModNode")
        self.p_in = ctk.CTkEntry(f1, placeholder_text="Локальный Порт")
        self.p_in.pack(fill="x", padx=10, pady=5)
        self.p_in.insert(0, "6881")
        self.b_start = ctk.CTkButton(
            f1, text="Включить P2P Сервер",
            font=ctk.CTkFont(weight="bold"),
            command=self.start_server
        )
        self.b_start.pack(fill="x", padx=10, pady=10)

        # Прямое соединение с известным собеседником
        f2 = ctk.CTkFrame(left, fg_color="#2b2d31")
        f2.pack(fill="x", padx=10, pady=5)
        self.room_in = ctk.CTkEntry(f2, placeholder_text="Адрес и порт собеседника")
        self.room_in.pack(fill="x", padx=10, pady=5)
        self.room_in.insert(0, "127.0.0.1:6882")

        self.b_dht = ctk.CTkButton(
            f2, text="Подключиться по адресу",
            fg_color="#248046",
            state="disabled",
            command=self.connect_direct
        )
        self.b_dht.pack(fill="x", padx=10, pady=5)

        # Список пиров
        self.scr = ctk.CTkScrollableFrame(left, label_text="Подключённые собеседники")
        self.scr.pack(fill="both", expand=True, padx=10, pady=5)

        # Правая панель чата
        right = ctk.CTkFrame(self.tab_chat, fg_color="#313338", corner_radius=8)
        right.grid(row=0, column=1, sticky="nsew", padx=(5,0), pady=5)
        right.grid_rowconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self.txt_display = ctk.CTkTextbox(
            right, fg_color="#313338",
            state="disabled",
            font=ctk.CTkFont(size=14)
        )
        self.txt_display.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=15, pady=15)

        self.msg_in = ctk.CTkEntry(
            right,
            placeholder_text="Сообщение без шифрования…"
        )
        self.msg_in.grid(row=1, column=0, sticky="ew", padx=(15, 5), pady=15)
        self.msg_in.bind("<Return>", lambda e: self.send_msg())

        self.b_send = ctk.CTkButton(
            right, text="Отправить",
            command=self.send_msg,
            state="disabled",
            width=110
        )
        self.b_send.grid(row=1, column=1, padx=(5, 15), pady=15)

    def _build_settings_tab(self):
        """Интерфейс вкладки настроек дизайна"""
        frame = ctk.CTkFrame(self.tab_settings, fg_color="#2b2d31")
        frame.pack(padx=30, pady=30, fill="both", expand=True)

        ctk.CTkLabel(
            frame,
            text="🎨 ТЕМЫ ОФОРМЛЕНИЯ ИНТЕРФЕЙСА",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(padx=20, pady=20, anchor="w")

        # Кнопки быстрого переключения тем
        self.theme_var = ctk.StringVar(value="Dark")
        btn_dark = ctk.CTkRadioButton(
            frame,
            text="Премиальная Черная тема",
            value="Dark",
            variable=self.theme_var,
            command=self.change_theme
        )
        btn_dark.pack(padx=30, pady=10, anchor="w")

        btn_light = ctk.CTkRadioButton(
            frame,
            text="Чистая Белая тема",
            value="Light",
            variable=self.theme_var,
            command=self.change_theme
        )
        btn_light.pack(padx=30, pady=10, anchor="w")

        btn_sys = ctk.CTkRadioButton(
            frame,
            text="Системная тема Windows",
            value="System",
            variable=self.theme_var,
            command=self.change_theme
        )
        btn_sys.pack(padx=30, pady=10, anchor="w")

    def _build_mods_tab(self):
        """Интерфейс вкладки управления модами"""
        frame = ctk.CTkFrame(self.tab_mods, fg_color="#2b2d31")
        frame.pack(padx=30, pady=30, fill="both", expand=True)

        ctk.CTkLabel(
            frame,
            text="🔧 АКТИВНЫЕ МОДЫ И ДОПОЛНЕНИЯ",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(padx=20, pady=20, anchor="w")

        self.mods_textbox = ctk.CTkTextbox(frame, height=250, font=ctk.CTkFont(size=13))
        self.mods_textbox.pack(fill="x", padx=20, pady=10)

        btn_refresh = ctk.CTkButton(
            frame,
            text="Перезагрузить все моды из /plugins",
            command=self.reload_mods_ui
        )
        btn_refresh.pack(padx=20, pady=10)

        self.reload_mods_ui()

    def change_theme(self):
        """Переключает стили Черный/Белый/Системный на лету"""
        mode = self.theme_var.get()
        ctk.set_appearance_mode(mode)

    def reload_mods_ui(self):
        """Обновляет текстовый список загруженных модов на экране"""
        if hasattr(self, "plugin_manager"):
            self.plugin_manager.load_plugins()
            active_list = list(self.plugin_manager.plugins.keys())
        else:
            active_list = []

        self.mods_textbox.configure(state="normal")
        self.mods_textbox.delete("1.0", "end")
        if not active_list:
            self.mods_textbox.insert(
                "end",
                "В папке /plugins нет активных дополнений.\nМододелы могут размещать туда свои .py скрипты."
            )
        else:
            self.mods_textbox.insert(
                "end",
                "Следующие плагины успешно перехвачены ядром:\n" +
                "\n".join([f" 🔸 [Активен] -> {name}" for name in active_list])
            )
        self.mods_textbox.configure(state="disabled")

    def start_server(self):
        name = self.u_in.get().strip()
        try:
            port = int(self.p_in.get())
            if not 1 <= port <= 65535 or not 1 <= len(name) <= 64:
                raise ValueError
            self.messenger = P2PMessenger(name, port)
        except ValueError:
            messagebox.showerror("P2P", "Введите имя до 64 символов и порт от 1 до 65535.")
            return
        except OSError as exc:
            messagebox.showerror("P2P", f"Не удалось открыть порт. {exc}")
            return
        self.messenger.node.gui_callback = self.events.put
        self.b_start.configure(state="disabled", text="Сервер работает", fg_color="#248046")
        self.b_dht.configure(state="normal")
        self._ui_update_loop()

    def close_app(self):
        if self.messenger:
            self.messenger.node.stop()
        self.destroy()

    def connect_direct(self):
        host, _, port = self.room_in.get().strip().rpartition(':')
        if not host or not port.isdecimal() or len(port)>5 or not 1 <= int(port) <= 65535:
            messagebox.showerror("P2P", "Пример адреса — 127.0.0.1:6882")
            return
        self.b_dht.configure(state="disabled")
        def connect():
            ok = self.messenger.connect_to_peer(host, int(port))
            self.events.put(dict(type='connected', ok=ok))
        threading.Thread(target=connect, daemon=True).start()

    def _ui_update_loop(self):
        # Tk and plugin callbacks must run on the GUI thread.
        for _ in range(100):
            try:
                event = self.events.get_nowait()
            except Empty:
                break
            if event['type'] == 'connected':
                self.b_dht.configure(state="normal")
                if not event['ok']:
                    messagebox.showerror("P2P", "Не удалось подключиться. Проверьте адрес и порт.")
            elif event['type'] == 'error':
                messagebox.showerror("P2P", event['content'])
            else:
                self.on_message_received(event)
        peers = self.messenger.node.get_connected_peers()
        if peers != self.visible_peers:
            self.visible_peers = peers
            for w in self.scr.winfo_children():
                w.destroy()
            if self.current_peer_id not in peers:
                self.current_peer_id = None
                self.b_send.configure(state="disabled")
            for pid, peer in peers.items():
                btn = ctk.CTkButton(self.scr, text=f"👤 {peer['name']}",
                                    fg_color="#2b2d31", anchor="w",
                                    command=lambda x=pid: self.select_peer(x))
                btn.pack(fill="x", pady=2)
        self.after(120, self._ui_update_loop)

    def select_peer(self, peer_id):
        self.b_send.configure(state="normal")
        self.current_peer_id = peer_id
        self.refresh_chat()

    def send_msg(self):
        if not self.current_peer_id:
            return
        t = self.msg_in.get().strip()
        if not t:
            return

        if len(t) > 8000:
            messagebox.showerror("P2P", "Максимум 8000 символов.")
            return
        # Хук мододела перед отправкой
        self.plugin_manager.trigger_hook("before_send", t)

        self.messenger.send_message(self.current_peer_id, t)
        self.conversations[self.current_peer_id].append(f"[Вы]: {t}")
        self.msg_in.delete(0, "end")
        self.refresh_chat()

    def on_message_received(self, pkt):
        pid = pkt.get('from_id')
        if pkt.get('type') == 'text':
            content = pkt.get('content')
            # Хук мододела при получении сообщения
            self.plugin_manager.trigger_hook("on_message", pkt.get('from_name'), content)
            self.conversations[pid].append(f"[{pkt.get('from_name')}]: {content}")
            if pid == self.current_peer_id:
                self.refresh_chat()

    def refresh_chat(self):
        self.txt_display.configure(state="normal")
        self.txt_display.delete("1.0", "end")
        for line in self.conversations[self.current_peer_id]:
            self.txt_display.insert("end", line + "\n")
        self.txt_display.configure(state="disabled")
        self.txt_display.see("end")

if __name__ == "__main__":
    app = BeautifulP2PApp()
    app.mainloop()
