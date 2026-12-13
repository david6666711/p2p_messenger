"""Separate Cyberpunk launch window, before the editing workspace."""
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
import os, subprocess, sys
import ui_icons
import vortex_logs as vlog

BG="#080b14"; PANEL="#141b2d"; FG="#edf3ff"; CYAN="#35d4ff"; PURPLE="#ad62ff"

def choose_mode():
    w=tk.Tk()
    w.title("VORTEX STUDIO PRO / START CENTER")
    w.configure(bg=BG)
    sw,sh=w.winfo_screenwidth(),w.winfo_screenheight()
    width=min(980,sw-40);height=min(670,sh-85)
    w.geometry(f"{width}x{height}+{max(0,(sw-width)//2)}+{max(0,(sh-height)//2)}")
    w.minsize(min(660,width),min(510,height))
    style=ttk.Style(w);style.theme_use("clam")
    style.configure("Start.TButton",font=("Segoe UI",13,"bold"),padding=(12,13),background=PANEL,foreground=FG,borderwidth=1,bordercolor="#324263",relief="flat",anchor="w")
    style.map("Start.TButton",background=[("active","#303052"),("pressed","#3c2a62")],foreground=[("active",CYAN)])
    style.configure("Exit.TButton",font=("Segoe UI",11),padding=(14,9),background=PANEL,foreground=FG)
    choice=[None,None];images=[]
    def finish(mode,path=None):
        choice[:]=[mode,path];vlog.event("app","Start center selected %s",mode);w.destroy()
    def open_project():
        path=fd.askopenfilename(parent=w,title="Открыть проект VORTEX",filetypes=[("Проект VORTEX","*.json"),("Все файлы","*.*")])
        if path:finish("open",path)
    def logs():
        try:
            path=str(vlog.setup())
            if os.name=="nt":os.startfile(path)
            elif sys.platform=="darwin":subprocess.Popen(["open",path])
            else:subprocess.Popen(["xdg-open",path])
        except Exception as e:
            vlog.failure("app","Startup logs shortcut",e);mb.showerror("Логи",str(e),parent=w)
    header=tk.Frame(w,bg=BG);header.pack(fill="x",padx=24,pady=(20,12))
    logo=ui_icons.icon(w,"ai",64,PURPLE);images.append(logo)
    tk.Label(header,image=logo,bg=BG).pack(side="left",padx=(0,16))
    title=tk.Frame(header,bg=BG);title.pack(side="left")
    tk.Label(title,text="V O R T E X  /  STUDIO",font=("Segoe UI",25,"bold"),fg=CYAN,bg=BG).pack(anchor="w")
    tk.Label(title,text="CYBERPUNK PRO   //   0.15   //   START CENTER",font=("Segoe UI",11),fg=PURPLE,bg=BG).pack(anchor="w")
    tk.Frame(w,bg=PURPLE,height=2).pack(fill="x",padx=24)
    tk.Label(w,text="ВЫБЕРИ РАБОЧЕЕ ПРОСТРАНСТВО",font=("Segoe UI",11,"bold"),fg="#a6b6d4",bg=BG).pack(anchor="w",padx=24,pady=(12,3))
    footer=tk.Frame(w,bg=BG);footer.pack(side="bottom",fill="x",padx=24,pady=(4,16))
    tk.Label(footer,text="LOCAL EDITING  •  AI TOOLS  •  FFmpeg",bg=BG,fg="#8493b4",font=("Segoe UI",10)).pack(side="left")
    ttk.Button(footer,text="Выход",style="Exit.TButton",command=w.destroy).pack(side="right")
    grid=tk.Frame(w,bg=BG);grid.pack(fill="both",expand=True,padx=18,pady=4)
    for col in range(2):grid.columnconfigure(col,weight=1,uniform="cards")
    for row in range(5):grid.rowconfigure(row,weight=1,uniform="cards")
    cards=[
        ("film","Новый монтаж","Таймлайн, титры, экспорт",lambda:finish("editor")),
        ("ai","AI STUDIO","Поиск медиа и ИИ-режиссёр",lambda:finish("ai")),
        ("folder","Открыть проект","Продолжить сохранённый монтаж",open_project),
        ("plug","Внешние API","Ключи, стоки, озвучка",lambda:finish("connections")),
        ("puzzle","Плагины","Эффекты и инструменты",lambda:finish("plugins")),
        ("ai","ChatGPT / MCP","Вход и частное управление",lambda:finish("chatgpt")),
        ("film","MINI STUDIO","Быстрое AI-производство",lambda:finish("mini")),
        ("ai","CREATOR FARM","Очередь AI-видеопроектов",lambda:finish("creator")),
        ("logs","Диагностика","Открыть папку logs",logs),
    ]
    for i,(name,heading,detail,cmd) in enumerate(cards):
        pic=ui_icons.icon(w,name,46,PURPLE if name in ("ai","plug") else CYAN);images.append(pic)
        ttk.Button(grid,image=pic,text=heading+"\n"+detail,compound="left",style="Start.TButton",command=cmd).grid(row=i//2,column=i%2,sticky="nsew",padx=6,pady=6)
    w.protocol("WM_DELETE_WINDOW",w.destroy)
    w.bind("<Escape>",lambda _:w.destroy())
    vlog.event("app","Start center opened")
    w.mainloop()
    return tuple(choice)
