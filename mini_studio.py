"""Nonmodal quick control window, with a brief, progress and playback."""
import tkinter as tk
from tkinter import ttk,messagebox as mb
import ai_studio
import player_control
import chatgpt_center

def open_mini(app):
    existing=getattr(app,"mini_window",None)
    if existing is not None and existing.winfo_exists():
        existing.deiconify();existing.lift();return
    w=tk.Toplevel(app);app.mini_window=w
    w.title("VORTEX / MINI STUDIO")
    width=440;height=490
    w.geometry(f"{width}x{height}+{max(0,w.winfo_screenwidth()-width-40)}+60")
    w.minsize(390,450);w.configure(bg="#080b14")
    panel=ttk.Frame(w,padding=14);panel.pack(fill="both",expand=True)
    header=ttk.Frame(panel);header.pack(fill="x")
    ttk.Label(header,text="◈ MINI STUDIO",font=("Segoe UI",17,"bold"),foreground="#35d4ff").pack(side="left")
    pin=tk.BooleanVar(value=False)
    ttk.Checkbutton(header,text="Поверх окон",variable=pin,command=lambda:w.attributes("-topmost",pin.get())).pack(side="right")
    provider=tk.StringVar();status=tk.StringVar(value="Готово")
    ttk.Label(panel,textvariable=provider,foreground="#b78eff",wraplength=390).pack(anchor="w",pady=(6,10))
    ttk.Label(panel,text="Задание ИИ-режиссёру").pack(anchor="w")
    brief=tk.Text(panel,height=5,bg="#1d2438",fg="#eef2ff",insertbackground="white",wrap="word",relief="flat",padx=8,pady=8)
    brief.pack(fill="both",expand=True,pady=5)
    brief.insert("1.0",getattr(app,"last_ai_brief","Сделай кинематографичный трейлер VORTEX с русскими титрами."))
    row=ttk.Frame(panel);row.pack(fill="x",pady=4)
    ttk.Label(row,text="Длина, сек").pack(side="left")
    duration=tk.StringVar(value=app.target.get());ttk.Entry(row,textvariable=duration,width=7).pack(side="left",padx=6)
    vision=tk.BooleanVar(value=False)
    ttk.Checkbutton(row,text="Анализ кадров",variable=vision).pack(side="left")
    def start(auto=False):
        if app.busy or app.grab_current():status.set("Заверши текущую операцию или закрой диалог");return
        text=brief.get("1.0","end").strip()
        try:
            if not text or not 3<=float(duration.get())<=300:raise ValueError()
        except ValueError:status.set("Введи задание и длительность 3–300 сек.");return
        app.last_ai_brief=text;app.target.set(duration.get())
        # Keep the floating tool visible but do not cover the main production dialog.
        w.attributes("-topmost",False);pin.set(False)
        ai_studio.open_workspace(app,initial_brief=text,initial_vision=vision.get(),auto_start=auto)
    ttk.Button(panel,text="▶  НАЧАТЬ AI-ПРОИЗВОДСТВО",command=lambda:start(True),style="Accent.TButton").pack(fill="x",pady=6)
    ttk.Button(panel,text="Открыть полную AI STUDIO",command=start).pack(fill="x",pady=3)
    buttons=ttk.Frame(panel);buttons.pack(fill="x",pady=5)
    for i,(name,cmd) in enumerate([("ChatGPT",lambda:chatgpt_center.open_center(app)),("Импорт",app.import_media),("Просмотр",app.play),("Последнее видео",app.open_last_video),("Экспорт MP4",app.render),("Плеер",lambda:player_control.settings(app))]):
        buttons.columnconfigure(i%3,weight=1)
        ttk.Button(buttons,text=name,command=cmd).grid(row=i//3,column=i%3,sticky="ew",padx=2,pady=2)
    progress=ttk.Progressbar(panel,maximum=100);progress.pack(fill="x",pady=(6,3))
    ttk.Label(panel,textvariable=status,foreground="#35d4ff",wraplength=390).pack(fill="x")
    def update():
        if not w.winfo_exists():return
        provider.set(f"{app.ai_provider}  /  {app.ai_models.get(app.ai_provider,'auto')}  •  {len(app.media)} медиа")
        progress["value"]=app.progress["value"]
        status.set(getattr(app,"ai_task_status","") or app.status.cget("text"))
        w.after(250,update)
    def close():
        app.last_ai_brief=brief.get("1.0","end").strip();app.mini_window=None;w.destroy()
    w.protocol("WM_DELETE_WINDOW",close)
    update()
