"""Optional media and voice integrations, with explicit import and cost consent."""
import tkinter as tk
from tkinter import ttk,messagebox as mb
import queue, threading, webbrowser
from pathlib import Path
import external_apis as api
import media_hunter
import vortex_logs as vlog

def open_center(app):
    if app.busy:return
    w=tk.Toplevel(app);w.title("VORTEX / CONNECTION CENTER");w.geometry("1040x740");w.minsize(820,620);w.transient(app);w.grab_set()
    panel=ttk.Frame(w,padding=14);panel.pack(fill="both",expand=True)
    ttk.Label(panel,text="◈ CONNECTION CENTER / 0.9",font=("Segoe UI",18,"bold"),foreground="#35d4ff").pack(anchor="w",pady=6)
    p=tk.StringVar(value="Pexels");key=tk.StringVar();extra=tk.StringVar();show=tk.BooleanVar();status=tk.StringVar(value="Выбери сервис и вставь ключ")
    row=ttk.Frame(panel);row.pack(fill="x")
    combo=ttk.Combobox(row,textvariable=p,values=api.SERVICES,state="readonly",width=15);combo.pack(side="left")
    entry=ttk.Entry(row,textvariable=key,show="•");entry.pack(side="left",fill="x",expand=True,padx=5)
    def paste():
        try:key.set(w.clipboard_get().strip())
        except tk.TclError:status.set("Буфер пуст")
    ttk.Button(row,text="Вставить ключ",command=paste).pack(side="left")
    ttk.Checkbutton(row,text="Показать",variable=show,command=lambda:entry.config(show="" if show.get() else "•")).pack(side="left")
    ttk.Button(row,text="Получить ключ",command=lambda:webbrowser.open(api.KEY_URLS[p.get()])).pack(side="left")
    er=ttk.Frame(panel);er.pack(fill="x",pady=6)
    ttk.Label(er,text="Spotify Client ID / Fish Audio Voice ID").pack(side="left")
    ttk.Entry(er,textvariable=extra).pack(side="left",fill="x",expand=True,padx=6)
    fish_model=tk.StringVar(value=getattr(app,"fish_model","s3-pro-free"))
    fr=ttk.Frame(panel);fr.pack(fill="x",pady=3)
    ttk.Label(fr,text="Fish Audio — модель").pack(side="left")
    ttk.Combobox(fr,textvariable=fish_model,values=api.FISH_MODELS,state="readonly",width=18).pack(side="left",padx=6)
    ttk.Button(fr,text="Голос Sarah",command=lambda:extra.set("933563129e564b19a115bedd57b7406a") if p.get()=="Fish Audio" else status.set("Выбери Fish Audio")).pack(side="left")
    allow=tk.BooleanVar(value=getattr(app,"allow_freesound",False))
    def toggle():app.allow_freesound=allow.get()
    ttk.Checkbutton(panel,text="Freesound: подтверждаю некоммерческое использование API или наличие коммерческой лицензии",variable=allow,command=toggle).pack(anchor="w")
    ttk.Label(panel,text="YouTube и Spotify: только поиск и ссылки. Pexels/Pixabay/Freesound: разрешённые файлы. Fish Audio: возможна оплата.",wraplength=950).pack(anchor="w",pady=4)
    qtext=tk.StringVar(value="dark forest");kind=tk.StringVar(value="video")
    sr=ttk.Frame(panel);sr.pack(fill="x")
    ttk.Entry(sr,textvariable=qtext).pack(side="left",fill="x",expand=True)
    kinds=ttk.Combobox(sr,textvariable=kind,values=("video","image"),state="readonly",width=10);kinds.pack(side="left",padx=5)
    results=[];pending=False;buttons=[];messages=queue.Queue()
    actions=ttk.Frame(panel);actions.pack(side="bottom",fill="x")
    ttk.Label(panel,textvariable=status,foreground="#35d4ff",wraplength=950).pack(side="bottom",fill="x",pady=6)
    ttk.Label(panel,text="Текст диктора (Fish Audio; до 4000 символов)").pack(anchor="w",pady=(8,0))
    narration=tk.Text(panel,height=3,bg="#1d2438",fg="white",insertbackground="white",wrap="word");narration.pack(fill="x",pady=3)
    narration.insert("1.0",getattr(app,"last_narration",""))
    table=ttk.Treeview(panel,columns=("name","author","mode"),show="headings",selectmode="browse")
    for col,name,width in [("name","Материал",440),("author","Автор",160),("mode","Доступ",150)]:
        table.heading(col,text=name);table.column(col,width=width)
    table.pack(fill="both",expand=True,pady=5)
    previous=p.get()
    def save():
        k=key.get().strip();e=extra.get().strip()
        app.external_keys[p.get()]=(k,e);vlog.remember_secret(k);app.fish_model=fish_model.get()
        status.set("Настройки сохранены в памяти до закрытия студии")
        return k,e
    def load(_=None):
        nonlocal previous
        if previous!=p.get():
            app.external_keys[previous]=(key.get().strip(),extra.get().strip())
            vlog.remember_secret(key.get().strip())
        previous=p.get()
        k,e=app.external_keys[previous];key.set(k);extra.set(e)
        values=api.KINDS.get(previous,());kinds.config(values=values);kind.set(values[0] if values else "")
        results.clear();table.delete(*table.get_children())
    combo.bind("<<ComboboxSelected>>",load);load()
    def task(fn):
        nonlocal pending
        if pending:return
        pending=True;combo.config(state="disabled")
        for b in buttons:b.config(state="disabled")
        status.set("Выполняется запрос…")
        def job():
            try:messages.put(("ok",fn()))
            except Exception as e:
                vlog.failure("api","Connection Center",e);messages.put(("error",vlog.redact(str(e))[:350]))
        threading.Thread(target=job,daemon=True).start()
        def poll():
            nonlocal pending
            try:event,value=messages.get_nowait()
            except queue.Empty:w.after(100,poll);return
            pending=False;combo.config(state="readonly")
            for b in buttons:b.config(state="normal")
            if event=="error":status.set("Ошибка: "+value);return
            mode,data=value
            if mode=="search":
                results[:]=data;table.delete(*table.get_children())
                for i,r in enumerate(results):table.insert("","end",iid=str(i),values=(r.title,r.author,"Импорт" if r.asset else "Только ссылка"))
                status.set(f"Найдено: {len(results)}")
            elif mode=="check":status.set("API ответил успешно"+(" — тестовое аудио: "+str(data) if data else ""))
            elif mode=="import":
                path,asset=data
                app.snapshot()
                if asset.kind=="audio":app.p.music=path
                elif path not in app.media:app.media.append(path);app.media_list.insert("end",Path(path).name)
                app.refresh();status.set("Импортировано: "+str(path))
            elif mode=="voice":
                app.snapshot();app.p.voice=data;app.refresh();status.set("Озвучка добавлена на дорожку диктора")
        w.after(100,poll)
    def permitted():
        if p.get()=="Freesound" and not allow.get():status.set("Подтверди условия Freesound");return False
        return True
    def search():
        if not permitted():return
        provider=p.get();k=kind.get();query=qtext.get();cred=save()
        task(lambda:("search",api.search(provider,k,query,cred)))
    def check():
        if not permitted():return
        provider=p.get();cred=save()
        if provider=="Fish Audio":
            model=fish_model.get()
            if not mb.askyesno("Проверка Fish Audio","Создать короткое тестовое аудио? "+("Бесплатный запрос с лимитами." if model=="s3-pro-free" else "Возможна оплата."),parent=w):return
            k,e=cred
            def test_voice():
                path=api.speech(k,e,"Привет! Проверка подключения VORTEX STUDIO.",model)
                return "check",path
            task(test_voice)
        else:task(lambda:("check",api.check(provider,cred)))
    def selected():
        s=table.selection();return results[int(s[0])] if s else None
    def source():
        item=selected()
        if item:webbrowser.open(item.source)
    def download():
        item=selected()
        if not item or not item.asset:status.set("Выбери материал с доступом «Импорт»");return
        if not permitted():return
        if not mb.askyesno("Импорт","Проверь лицензию оригинала. Скачать до 60 МБ? Аудио заменит текущую музыкальную дорожку.",parent=w):return
        task(lambda:("import",(media_hunter.download(item.asset,media_hunter.new_session()),item.asset)))
    def voice():
        if p.get()!="Fish Audio":status.set("Выбери Fish Audio");return
        text=narration.get("1.0","end").strip();k,e=save()
        model=fish_model.get()
        cost="Бесплатная модель с лимитами и без гарантии доступности." if model=="s3-pro-free" else "Платная модель: запрос может списать API-кредит."
        if not mb.askyesno("Озвучка",cost+" Подтверждаешь право использования голоса и отправку текста в Fish Audio? Дорожка диктора будет заменена.",parent=w):return
        task(lambda:("voice",api.speech(k,e,text,model)))
    for parent,label,fn in [(sr,"Поиск",search),(actions,"Сохранить ключ",save),(actions,"Проверить API",check),(actions,"Открыть источник",source),(actions,"Импорт",download),(actions,"Создать озвучку",voice)]:
        b=ttk.Button(parent,text=label,command=fn);b.pack(side="left",padx=4);buttons.append(b)
    def close():
        if not pending:save();w.destroy()
    w.protocol("WM_DELETE_WINDOW",close)
