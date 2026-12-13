"""ChatGPT account and MCP control panel."""
import tkinter as tk
from tkinter import ttk,messagebox as mb
import queue, threading, webbrowser
import chatgpt_login as auth
import vortex_logs as vlog

def open_center(app):
    if app.busy:return
    w=tk.Toplevel(app);w.title("VORTEX / CHATGPT CONNECT");w.geometry("760x650");w.transient(app);w.grab_set()
    panel=ttk.Frame(w,padding=18);panel.pack(fill="both",expand=True)
    ttk.Label(panel,text="CHATGPT CONNECT / MCP",font=("Segoe UI",18,"bold"),foreground="#35d4ff").pack(anchor="w",pady=8)
    status=tk.StringVar(value="");profile=tk.StringVar();model=tk.StringVar(value=app.ai_models.get("ChatGPT","auto"))
    ttk.Label(panel,text="Вход открывает официальный сайт OpenAI. Использование плана зависит от аккаунта и лимитов.",wraplength=650).pack(anchor="w",pady=4)
    ttk.Label(panel,text="Аккаунт ChatGPT").pack(anchor="w",pady=(6,0))
    picker=ttk.Combobox(panel,textvariable=profile,state="readonly");picker.pack(fill="x",pady=4)
    ttk.Label(panel,text="Модель").pack(anchor="w",pady=(6,0))
    catalog=ttk.Combobox(panel,textvariable=model,state="readonly");catalog.pack(fill="x",pady=4)
    q=queue.Queue();pending=False;buttons=[];profiles=[]
    def refresh():
        nonlocal profiles
        profiles=auth.profiles();picker["values"]=[v for _,v in profiles]
        s=auth.summary()
        idx=next((i for i,(k,_) in enumerate(profiles) if k==s["profile_id"]),-1)
        if idx>=0:picker.current(idx)
        else:profile.set("")
        status.set(("Подключён: "+s["account"] if s["connected"] else "Не подключён")+" / "+("план разрешён" if s["plan"] else "нет разрешения плана")+(" / защищённое хранилище" if s["secure_storage"] else " / только текущий сеанс"))
    def task(fn):
        nonlocal pending
        if pending:return
        pending=True
        for b in buttons:b.configure(state="disabled")
        picker.configure(state="disabled");catalog.configure(state="disabled")
        status.set("Ожидаем ответ OpenAI…")
        def job():
            try:q.put(("ok",fn()))
            except Exception as e:vlog.failure("api","ChatGPT Connect",e);q.put(("err",vlog.redact(str(e))[:350]))
        threading.Thread(target=job,daemon=True).start()
        def poll():
            nonlocal pending
            try:kind,data=q.get_nowait()
            except queue.Empty:w.after(100,poll);return
            pending=False
            for b in buttons:b.configure(state="normal")
            picker.configure(state="readonly");catalog.configure(state="readonly")
            refresh()
            if kind=="err":status.set("Ошибка: "+data)
            elif isinstance(data,list):
                catalog["values"]=[slug for slug,_ in data]
                if data:
                    model.set(data[0][0]);app.ai_models["ChatGPT"]=model.get()
            elif data=="tested":status.set("Проверка успешна: ChatGPT вернул ответ")
        w.after(100,poll)
    def connect(new=False):
        selected=picker.current()
        pid=None if new or selected<0 else profiles[selected][0]
        task(lambda:(auth.sign_in(pid),auth.models())[1])
    def choose(_=None):
        idx=picker.current()
        if idx>=0:
            pid=profiles[idx][0]
            task(lambda:(auth.select(pid),auth.models())[1])
    picker.bind("<<ComboboxSelected>>",choose)
    def test():
        slug=model.get()
        if not mb.askyesno("ChatGPT","Тестовый запрос использует лимиты выбранного плана. Продолжить?",parent=w):return
        def job():auth.inference(slug,"Reply with OK only.");return "tested"
        task(job)
    def use():
        if not auth.summary()["plan"]:status.set("Сначала разреши использование плана");return
        app.ai_provider="ChatGPT";app.ai_models["ChatGPT"]=model.get();app.ai_keys["ChatGPT"]=""
        status.set("ChatGPT выбран в AI Director и AI Studio")
    def add(parent,label,cmd,accent=False):
        b=ttk.Button(parent,text=label,command=cmd,style="Accent.TButton" if accent else "TButton");b.pack(side="left",padx=3,pady=4);buttons.append(b)
    r=ttk.Frame(panel);r.pack(fill="x")
    add(r,"Continue with ChatGPT",connect,True);add(r,"Другой аккаунт",lambda:connect(True));add(r,"Модели",lambda:task(auth.models))
    r=ttk.Frame(panel);r.pack(fill="x")
    add(r,"Проверить",test);add(r,"Использовать в студии",use,True);add(r,"Выйти локально",lambda:(auth.disconnect_local(),refresh()))
    ttk.Button(panel,text="Управление использованием / отзыв доступа",command=lambda:webbrowser.open("https://chatgpt.com/#settings")).pack(anchor="w",pady=3)
    ttk.Label(panel,textvariable=status,wraplength=650,foreground="#35d4ff").pack(fill="x",pady=10)
    ttk.Separator(panel).pack(fill="x",pady=8)
    ttk.Label(panel,text="PRIVATE MCP / Secure Tunnel",font=("Segoe UI",14,"bold")).pack(anchor="w")
    ttk.Label(panel,text="Установи CONNECT_SETUP.bat, включи мост и настрой официальный Secure MCP Tunnel по docs/CHATGPT_MCP.md. Мост принимает только локальные запросы и требует подтверждения.",wraplength=650).pack(anchor="w",pady=4)
    bridge_status=tk.StringVar(value="MCP включён" if app.mcp_bridge.server else "MCP выключен")
    def enable():
        app.mcp_bridge.start();bridge_status.set("MCP включён" if app.mcp_bridge.server else "MCP выключен")
    def disable():
        app.mcp_bridge.stop();bridge_status.set("MCP выключен")
    r=ttk.Frame(panel);r.pack(fill="x")
    add(r,"Включить MCP",enable,True);add(r,"Выключить MCP",disable)
    ttk.Label(panel,textvariable=bridge_status).pack(anchor="w")
    ttk.Button(panel,text="Инструкция Secure MCP Tunnel",command=lambda:webbrowser.open("https://developers.openai.com/api/docs/guides/secure-mcp-tunnels")).pack(anchor="w",pady=5)
    w.protocol("WM_DELETE_WINDOW",lambda:None if pending else w.destroy())
    refresh()
