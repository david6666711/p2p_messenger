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
from queue import Queue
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

    def start(self):
        self.running = True
        self.dht.start()
        self.tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.tcp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.tcp_socket.bind(('0.0.0.0', self.port))
        self.tcp_socket.listen(10)
        threading.Thread(target=self._listen_tcp, daemon=True).start()
        threading.Thread(target=self._process_queue, daemon=True).start()

    def _listen_tcp(self):
        while self.running:
            try:
                sock, addr = self.tcp_socket.accept()
                threading.Thread(target=self._handle_tcp, args=(sock, addr), daemon=True).start()
            except:
                break

    def _handle_tcp(self, sock, addr):
        p_id = None
        try:
            while self.running:
                sz = sock.recv(4)
                if not sz:
                    break
                d_sz = struct.unpack('!I', sz)[0]
                data = b''
                while len(data) < d_sz:
                    c = sock.recv(min(4096, d_sz - len(data)))
                    if not c:
                        break
                    data += c
                if not data:
                    break
                pkt = json.loads(data.decode('utf-8'))
                p_id = pkt.get('from_id')
                if p_id and p_id not in self.connected_peers:
                    self.connected_peers[p_id] = sock
                if pkt.get('type') == 'peer_discovery':
                    self.peers[p_id] = {'name': pkt.get('from_name'), 'port': pkt.get('port'), 'ip': addr[0], 'id': p_id}
                if self.gui_callback:
                    self.gui_callback(pkt)
        except:
            pass

    def _process_queue(self):
        while self.running:
            try:
                pid, pkt, _ = self.message_queue.get(timeout=1)
                info = self.peers.get(pid)
                if not info:
                    continue
                data = json.dumps(pkt).encode('utf-8')
                if pid in self.connected_peers:
                    sock = self.connected_peers[pid]
                else:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.connect((info['ip'], info['port']))
                    self.connected_peers[pid] = sock
                sock.sendall(struct.pack('!I', len(data)) + data)
            except:
                pass

    def stop(self):
        self.running = False
        if self.tcp_socket:
            self.tcp_socket.close()

    def get_connected_peers(self):
        """Возвращает словарь известных пиров"""
        return self.peers

class P2PMessenger:
    def __init__(self, username, port):
        self.node = P2PNode(username, port)
        self.node.start()

    def connect_to_peer(self, host, port):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((host, port))
            handshake = {
                'type': 'peer_discovery',
                'from_id': self.node.node_id,
                'from_name': self.node.node_name,
                'port': self.node.port
            }
            data = json.dumps(handshake).encode('utf-8')
            s.sendall(struct.pack('!I', len(data)) + data)
            fake_id = f"init_{port}"
            self.node.connected_peers[fake_id] = s
            self.node.peers[fake_id] = {'name': 'Поиск...', 'port': port, 'ip': host, 'id': fake_id}
            return True
        except:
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
            'connected_peers': len(self.node.connected_peers)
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

        # Автоматическая загрузка модов при старте
        self.plugin_manager.load_plugins()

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

        # Торрент DHT блок
        f2 = ctk.CTkFrame(left, fg_color="#2b2d31")
        f2.pack(fill="x", padx=10, pady=5)
        self.room_in = ctk.CTkEntry(f2, placeholder_text="Имя секретной комнаты")
        self.room_in.pack(fill="x", padx=10, pady=5)
        self.room_in.insert(0, "secret_crypto_room")

        self.b_dht = ctk.CTkButton(
            f2, text="Поиск пиров в DHT торрент",
            fg_color="#248046",
            state="disabled",
            command=self.search_dht
        )
        self.b_dht.pack(fill="x", padx=10, pady=5)

        # Список пиров
        self.scr = ctk.CTkScrollableFrame(left, label_text="Обнаруженные узлы в комнате")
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
            placeholder_text="Написать в распределенный защищенный канал..."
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
        self.messenger = P2PMessenger(self.u_in.get(), int(self.p_in.get()))
        self.messenger.node.gui_callback = self.on_message_received
        self.b_start.configure(state="disabled", text="Сервер работает", fg_color="#248046")
        self.b_dht.configure(state="normal")
        self.b_send.configure(state="normal")
        threading.Thread(target=self._ui_update_loop, daemon=True).start()

    def search_dht(self):
        room = self.room_in.get().strip()
        if room:
            self.messenger.node.dht.announce_room(room)

    def _ui_update_loop(self):
        while True:
            time.sleep(1)
            peers = self.messenger.node.get_connected_peers()
            for w in self.scr.winfo_children():
                w.destroy()
            for pid, p in peers.items():
                btn = ctk.CTkButton(
                    self.scr,
                    text=f"👤 {p['name']}",
                    fg_color="#2b2d31",
                    anchor="w",
                    command=lambda x=pid: self.select_peer(x)
                )
                btn.pack(fill="x", pady=2)

    def select_peer(self, peer_id):
        self.current_peer_id = peer_id
        self.refresh_chat()

    def send_msg(self):
        if not self.current_peer_id:
            return
        t = self.msg_in.get().strip()
        if not t:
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