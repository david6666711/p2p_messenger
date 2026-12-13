"""AI Studio workspace: search, review, import, and plan."""
import queue, threading, tkinter as tk, webbrowser
from tkinter import ttk, messagebox as mb
from pathlib import Path
import ai_director, media_hunter
import external_apis
import discovery
import source_relevance
import vortex_logs as vlog

def open_workspace(app, initial_brief=None, initial_vision=False, auto_start=False):
    vlog.event('app','AI STUDIO opened')
    if app.busy:
        return
    w = tk.Toplevel(app)
    w.title("VORTEX / AI STUDIO 0.13.1")
    w.geometry("1080x770")
    w.minsize(850, 620)
    w.configure(bg="#070a12")
    w.transient(app)
    w.grab_set()
    panel = ttk.Frame(w, padding=14)
    panel.pack(fill="both", expand=True)
    tk.Label(panel, text="◈  AI STUDIO   /   MEDIA HUNTER", bg="#121827", fg="#35d4ff",
             font=("Segoe UI", 19, "bold")).pack(anchor="w", pady=(0,8))
    ttk.Label(panel, text="Задание → запросы → найденные медиа → монтажный план").pack(anchor="w")
    brief = tk.Text(panel, height=3, bg="#1d2438", fg="#eef2ff", insertbackground="white", wrap="word")
    brief.pack(fill="x", pady=6)
    brief.insert("1.0", initial_brief or getattr(app,"last_ai_brief","Кинематографичный тизер VORTEX: мрачный лес, остров, гроза, напряжённая музыка."))
    cfg = ttk.Frame(panel)
    cfg.pack(fill="x", pady=4)
    provider = tk.StringVar(value=app.ai_provider)
    model = tk.StringVar(value=app.ai_models[app.ai_provider])
    key = tk.StringVar(value=app.ai_keys[app.ai_provider])
    show = tk.BooleanVar(value=False)
    vision = tk.BooleanVar(value=initial_vision)
    duration = tk.StringVar(value=app.target.get())
    combo = ttk.Combobox(cfg, values=list(ai_director.DEFAULT_MODELS), textvariable=provider, state="readonly", width=12)
    combo.pack(side="left", padx=3)
    model_entry = ttk.Entry(cfg, textvariable=model, width=25)
    model_entry.pack(side="left", padx=3)
    key_entry = ttk.Entry(cfg, textvariable=key, show="•", width=25)
    key_entry.pack(side="left", fill="x", expand=True, padx=3)
    def paste():
        try:
            key.set(w.clipboard_get().strip())
        except tk.TclError:
            status.set("В буфере нет текста")
    paste_button = ttk.Button(cfg, text="Вставить ключ", command=paste)
    paste_button.pack(side="left", padx=3)
    ttk.Checkbutton(cfg, text="Показать", variable=show, command=lambda:key_entry.config(show="" if show.get() else "•")).pack(side="left")
    prev = app.ai_provider
    def switch(_=None):
        nonlocal prev
        app.ai_models[prev] = model.get().strip() or ai_director.DEFAULT_MODELS[prev]
        if prev not in ("Ollama","ChatGPT"):
            app.ai_keys[prev] = key.get().strip()
        prev = provider.get()
        model.set(app.ai_models[prev])
        key.set(app.ai_keys[prev] if prev not in ("Ollama","ChatGPT") else "")
        key_entry.config(state="disabled" if prev in ("Ollama","ChatGPT") else "normal")
        paste_button.config(state="disabled" if prev in ("Ollama","ChatGPT") else "normal")
    combo.bind("<<ComboboxSelected>>", switch)
    if prev in ("Ollama","ChatGPT"):
        key_entry.config(state="disabled"); paste_button.config(state="disabled")
    opts = ttk.Frame(panel)
    opts.pack(fill="x")
    ttk.Label(opts, text="Длина ролика (сек)").pack(side="left")
    ttk.Entry(opts, textvariable=duration, width=6).pack(side="left", padx=5)
    ttk.Checkbutton(opts, text="Vision: анализ 3 кадров на видео (нужна vision-модель)", variable=vision).pack(side="left", padx=8)
    local_only=tk.BooleanVar(value=False)
    ttk.Checkbutton(panel,text="Только мои видео (без поиска стоков)",variable=local_only).pack(anchor="w",pady=3)
    searchrow = ttk.Frame(panel)
    searchrow.pack(fill="x", pady=8)
    term = tk.StringVar(value="forest storm")
    kind = tk.StringVar(value="video")
    ttk.Entry(searchrow, textvariable=term).pack(side="left", fill="x", expand=True)
    ttk.Combobox(searchrow, textvariable=kind, values=["video","image","audio"], state="readonly", width=10).pack(side="left", padx=5)
    status = tk.StringVar(value="Готово. Поиск Commons не требует ключа.")
    results = []
    body = ttk.Frame(panel)
    tree = ttk.Treeview(body, columns=("kind","title","license","size"), show="headings", selectmode="extended")
    for col, title, width in [("kind","Тип",70),("title","Материал",440),("license","Лицензия",130),("size","МБ",65)]:
        tree.heading(col, text=title)
        tree.column(col, width=width, stretch=col=="title")
    tree.pack(fill="both", expand=True, side="left")
    scroll = ttk.Scrollbar(body, orient="vertical", command=tree.yview)
    scroll.pack(side="right",fill="y");tree.configure(yscrollcommand=scroll.set)
    rights = ttk.Label(panel, text="Commons: CC0 / Public domain / CC BY; подключённые стоки: лицензия соответствующего сервиса. Проверяй карточку оригинала. Источники записываются в CREDITS.txt.",
              wraplength=950)
    rights.pack(anchor="w", pady=5)
    tk.Label(panel, textvariable=status, fg="#35d4ff", bg="#1d2438", wraplength=950, justify="left").pack(fill="x", pady=5)
    buttons = []
    q = queue.Queue()
    pending = False
    def credentials():
        p,m,k = provider.get(), model.get().strip(), key.get().strip()
        if p in ("Ollama","ChatGPT"): k=""
        if not m or (p not in ("Ollama","ChatGPT") and (not k or any(c.isspace() for c in k))):
            raise ValueError("Укажи модель и API-ключ")
        if p=="ChatGPT" and not mb.askyesno("ChatGPT","Использовать лимиты плана ChatGPT? Сначала подключи аккаунт в меню ChatGPT.",parent=w):return None
        if p=="OpenAI" or (p=="OpenRouter" and m!="openrouter/free" and not m.endswith(":free")):
            if not mb.askyesno("API", "Выбранная модель может быть платной. Продолжить?", parent=w):
                return None
        app.ai_provider=p; app.ai_models[p]=m; app.ai_keys[p]=k
        return p,m,k
    def display(items):
        results[:] = items
        tree.delete(*tree.get_children())
        for i,a in enumerate(items):
            tree.insert("", "end", iid=str(i), values=(a.kind,a.title,a.license,round(a.size/1048576,1)))
        status.set(f"Найдено: {len(items)}. Выбери материалы или открой источник.")
    def import_files(paths, audio):
        for path in paths:
            if path not in app.media:
                app.media.append(path);app.media_list.insert("end",Path(path).name)
        app.stat_media.config(text=str(len(app.media)))
        if audio and mb.askyesno("Аудио","Установить найденное аудио в качестве музыкальной дорожки? (Существующая музыка будет заменена.)",parent=w):
            app.snapshot();app.p.music=audio
        app.refresh()
    def task(fn):
        nonlocal pending
        if pending:return
        pending=True
        for b in buttons:b.config(state="disabled")
        status.set("Работаю…");app.ai_task_status="AI Studio: работа началась"
        def job():
            try:q.put(("done",fn()))
            except Exception as e:
                vlog.failure('media','AI Studio task',e)
                msg=str(e)
                for secret in app.ai_keys.values():
                    if secret:msg=msg.replace(secret,"[скрыто]")
                q.put(("error",msg[:400]))
        threading.Thread(target=job,daemon=True).start()
        def poll():
            nonlocal pending
            try:
                while True:
                    event,value=q.get_nowait()
                    if event=="progress":
                        status.set(value);app.ai_task_status=value;continue
                    if event=="review_assets":
                        items,reply=value
                        display(items)
                        text="\n".join(f"{a.kind}: {a.title[:110]}" for a in items)
                        ok=mb.askyesno("Проверка материалов","Подходят ли эти материалы твоему заданию?\n\n"+text+"\n\nСкачать только этот список?",parent=w)
                        reply.put(ok);continue
                    pending=False;app.ai_task_status=""
                    for b in buttons:b.config(state="normal")
                    if event=="error":
                        status.set("Ошибка: "+value);return
                    mode,data=value
                    vlog.event('media','AI Studio task completed: %s',mode)
                    if mode=="search":display(data)
                    elif mode=="test":status.set("API подключён")
                    elif mode=="cancel":status.set(data)
                    elif mode=="import":
                        paths,audio,root=data;import_files(paths,audio);status.set(("Импортировано. Источники: "+str(root)) if paths or audio else "Не удалось загрузить файлы. См. media.log.")
                    elif mode=="plan":
                        paths,audio,root,plan=data;import_files(paths,audio)
                        w.destroy();app.status.config(text="AI Studio: источники в "+str(root));app.ai_review(plan);return
                    return
            except queue.Empty:
                w.after(100,poll)
        w.after(100,poll)
    def report(s):q.put(("progress",s))
    def manual():
        t,k=term.get().strip(),kind.get()
        if not t:status.set("Введи запрос");return
        task(lambda:("search",media_hunter.search(t,k)))
    def search_ai(config, instruction, allow_empty=False):
        if source_relevance.requires_original(instruction):
            if allow_empty:return []
            raise RuntimeError("Для эдита конкретного персонажа или игры импортируй свои исходники. Стоковые материалы не заменяют оригинальные кадры. Ссылки можно искать в Discovery Hub.")
        report("ИИ составляет поисковые запросы…")
        qs=media_hunter.queries(*config,instruction)
        found,errors=discovery.automatic(qs,dict(app.external_keys),app.allow_freesound,report)
        if not found:
            vlog.event("media","All enabled media searches returned no eligible assets; error categories=%s",",".join(errors),level=30)
            if not allow_empty:raise RuntimeError("Нет доступных материалов. Попробуй короткие запросы на английском, подключи Pexels/Pixabay или импортируй свои видео. См. media.log.")
        return found
    def ai_search():
        try:c=credentials()
        except ValueError as e:status.set(str(e));return
        if not c:return
        instruction=brief.get("1.0","end").strip()
        task(lambda:("search",search_ai(c,instruction)))
    def selected():
        return [results[int(i)] for i in tree.selection()]
    def source():
        items=selected()
        if items:webbrowser.open(items[0].source)
    def collect(items):
        root=media_hunter.new_session();paths=[];audio=""
        for i,a in enumerate(items,1):
            report(f"Загрузка {i}/{len(items)}: {a.title}")
            try:path=media_hunter.download(a,root)
            except Exception as e:
                vlog.failure("media","Skipped failed asset download",e);continue
            if a.kind=="audio":audio=path
            else:paths.append(path)
        return paths,audio,root
    def download_selected():
        items=selected()
        if not items or len(items)>6 or sum(a.kind=="audio" for a in items)>1:
            status.set("Выбери 1–6 материалов, не более одного аудио");return
        if mb.askyesno("Загрузка", "Загрузить выбранные файлы? До 60 МБ на файл. Проверь условия использования на страницах источников.",parent=w):
            task(lambda:("import",collect(items)))
    def auto():
        try:
            target=float(duration.get())
            if not 3<=target<=300:raise ValueError("Длина 3–300 сек.")
            c=credentials()
        except ValueError as e:status.set(str(e));return
        if not c:return
        instruction=brief.get("1.0","end").strip()
        frames=vision.get()
        own=local_only.get() or source_relevance.requires_original(instruction)
        local=([app.media[i] for i in app.media_list.curselection()] or app.media[:])[:(8 if own else 3)]
        if own and not local:
            status.set("Для этого эдита импортируй свои исходные видео в основное окно. Случайные стоковые кадры использоваться не будут.");return
        if not mb.askyesno("AI производство",
            ("ИИ будет использовать только твои импортированные видео. " if own else "ИИ подберёт до 4 визуальных материалов и 1 аудио из разрешённых стоков, покажет список перед загрузкой и предложит монтаж. ")+
            "Проверь лицензии и сюжет до публикации. Облачный API получает задание, названия, длительность и выбранные кадры. Продолжить?",parent=w):return
        def job():
            vlog.event('media','Automatic production started; target=%.1fs vision=%s',target,frames)
            ai_director.check_connection(*c)
            try:found=[] if own else search_ai(c,instruction,allow_empty=bool(local))
            except Exception as e:
                if not local:raise
                vlog.failure("media","External search; falling back to local media",e);found=[]
            items=[a for a in found if a.kind=="video"][:2]+[a for a in found if a.kind=="image"][:2]+[a for a in found if a.kind=="audio"][:1]
            if items:
                reply=queue.Queue(maxsize=1);q.put(("review_assets",(items,reply)))
                try:approved=reply.get(timeout=600)
                except queue.Empty:approved=False
                if not approved:
                    if not local:return "cancel","Загрузка отменена. Импортируй свои видео или измени запрос."
                    items=[]
            paths,audio,root=collect(items)
            all_paths=list(dict.fromkeys(local+paths))[:8]
            if not all_paths:raise RuntimeError("Нет загруженных видео или кадров. Импортируй свои видео либо подключи стоки. См. media.log.")
            if not paths:report("Монтаж из твоих файлов без стоковых подстановок…")
            report("ИИ строит монтажный план…")
            plan=ai_director.plan(*c,instruction,all_paths,target,frames)
            return "plan",(paths,audio,root,plan)
        task(job)
    def test():
        try:c=credentials()
        except ValueError as e:status.set(str(e));return
        if c:task(lambda:("test",ai_director.check_connection(*c)))
    def add(parent,label,cmd,accent=False):
        b=ttk.Button(parent,text=label,command=cmd,style="Accent.TButton" if accent else "TButton")
        b.pack(side="left",padx=3,pady=4);buttons.append(b)
    add(searchrow,"Поиск",manual)
    add(searchrow,"ИИ: найти всё",ai_search,True)
    row=ttk.Frame(panel);row.pack(fill="x")
    add(row,"Проверить API",test)
    add(row,"Открыть источник",source)
    add(row,"Загрузить выбранное",download_selected)
    add(row,"▶ Автопроизводство",auto,True)
    body.pack(fill="both", expand=True, before=rights)
    def close():
        if not pending:
            app.last_ai_brief=brief.get("1.0","end").strip();app.ai_task_status="";w.destroy()
    w.protocol("WM_DELETE_WINDOW",close)
    if auto_start:w.after(180,auto)
