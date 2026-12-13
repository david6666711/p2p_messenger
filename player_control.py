"""Launch a local video player without shell commands. Settings contain no tokens."""
import json, os, sys, subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
import vortex_logs as vlog
from engine import executable

HOME=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".config")/"VortexStudio"
SETTINGS=HOME/"player.json"
MODES=("Системный плеер","Свой плеер (EXE)","FFplay")

def load():
    default={"mode":MODES[0],"exe":"","auto_export":True}
    try:
        obj=json.loads(SETTINGS.read_text(encoding="utf-8"))
        if obj.get("mode") in MODES:default["mode"]=obj["mode"]
        if isinstance(obj.get("exe"),str):default["exe"]=obj["exe"]
        if isinstance(obj.get("auto_export"),bool):default["auto_export"]=obj["auto_export"]
    except (OSError,ValueError,TypeError,AttributeError):pass
    return default

def save(config):
    HOME.mkdir(parents=True,exist_ok=True)
    tmp=SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(config,ensure_ascii=False),encoding="utf-8")
    os.replace(tmp,SETTINGS)

def launch(path,config):
    target=Path(path).resolve()
    if not target.is_file() or target.suffix.lower() not in (".mp4",".mov",".mkv",".webm",".avi",".m4v"):
        raise ValueError("Видео не найдено или формат не поддерживается")
    mode=config["mode"]
    if mode==MODES[1]:
        exe=Path(config.get("exe","")).expanduser()
        if not exe.is_absolute() or not exe.is_file() or (os.name=="nt" and exe.suffix.lower()!=".exe"):
            raise ValueError("Выбери установленный видеоплеер в настройках")
        subprocess.Popen([str(exe),str(target)],shell=False)
    elif mode==MODES[2]:
        subprocess.Popen([executable("ffplay"),"-autoexit","-window_title","VORTEX | Preview",str(target)],shell=False)
    elif mode==MODES[0]:
        if os.name=="nt":os.startfile(str(target))
        elif sys.platform=="darwin":subprocess.Popen(["open",str(target)],shell=False)
        else:subprocess.Popen(["xdg-open",str(target)],shell=False)
    else:raise ValueError("Неизвестный режим плеера")
    vlog.event("render","Playback launched mode=%s",mode)

def settings(app):
    w=tk.Toplevel(app);w.title("VORTEX / VIDEO PLAYER");w.geometry("610x350");w.transient(app);w.grab_set()
    panel=ttk.Frame(w,padding=18);panel.pack(fill="both",expand=True)
    ttk.Label(panel,text="ВИДЕОПЛЕЕР",font=("Segoe UI",18,"bold"),foreground="#35d4ff").pack(anchor="w",pady=(0,12))
    ttk.Label(panel,text="По умолчанию откроется приложение, назначенное для MP4 в Windows. Можно выбрать свой плеер.",wraplength=550).pack(anchor="w")
    mode=tk.StringVar(value=app.player_config["mode"]);exe=tk.StringVar(value=app.player_config["exe"])
    auto=tk.BooleanVar(value=app.player_config["auto_export"])
    ttk.Combobox(panel,textvariable=mode,values=MODES,state="readonly").pack(fill="x",pady=8)
    row=ttk.Frame(panel);row.pack(fill="x")
    ttk.Entry(row,textvariable=exe).pack(side="left",fill="x",expand=True)
    def browse():
        path=fd.askopenfilename(parent=w,title="Выбери свой видеоплеер",filetypes=[("Windows player","*.exe"),("Все файлы","*.*")])
        if path:exe.set(path);mode.set(MODES[1])
    ttk.Button(row,text="Выбрать EXE",command=browse).pack(side="left",padx=5)
    ttk.Checkbutton(panel,text="Автоматически открывать готовое видео после экспорта",variable=auto).pack(anchor="w",pady=12)
    def apply():
        config={"mode":mode.get(),"exe":exe.get().strip(),"auto_export":auto.get()}
        if config["mode"]==MODES[1]:
            path=Path(config["exe"])
            if not path.is_absolute() or not path.is_file() or (os.name=="nt" and path.suffix.lower()!=".exe"):
                mb.showerror("Плеер","Укажи существующий исполняемый файл видеоплеера.",parent=w);return
        try:save(config)
        except OSError as e:mb.showerror("Плеер",str(e),parent=w);return
        app.player_config=config;w.destroy()
    ttk.Button(panel,text="Сохранить настройки",command=apply,style="Accent.TButton").pack(anchor="e",pady=8)
