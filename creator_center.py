"""Independent Creator Farm queue and human review controls."""
import queue,threading,os,webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox as mb,filedialog as fd,simpledialog as sd
import creator_farm as farm
import creator_research as research
import external_apis as ext
import windows_ui
import vortex_logs as vlog
from engine import FORMATS

def open_center(app):
    existing=getattr(app,"creator_window",None)
    if existing is not None and existing.winfo_exists():existing.deiconify();existing.lift();return
    if app.busy or app.grab_current():return
    w=tk.Toplevel(app);app.creator_window=w;w.title("VORTEX / AI CREATOR FARM");w.geometry("1050x760");w.minsize(850,650);w.transient(app);w.grab_set()
    panel=ttk.Frame(w,padding=14);panel.pack(fill="both",expand=True)
    ttk.Label(panel,text="CREATOR FARM  /  AI PRODUCTION",font=("Segoe UI",20,"bold"),foreground="#35d4ff").pack(anchor="w")
    ttk.Label(panel,text="Очередь оригинальных видео: исследование → сценарий → монтаж → озвучка → экспорт → проверка",wraplength=950).pack(anchor="w",pady=4)
    ttk.Label(panel,text=f"ИИ: {app.ai_provider} / {app.ai_models[app.ai_provider]} • До 10 заданий за запуск").pack(anchor="w")
    brief=tk.Text(panel,height=3,bg="#1d2438",fg="#eef2ff",insertbackground="white",wrap="word");brief.pack(fill="x",pady=6)
    brief.insert("1.0","Создай оригинальный трейлер VORTEX из моих записей, с русскими титрами.")
    row=ttk.Frame(panel);row.pack(fill="x")
    duration=tk.StringVar(value="30");fmt=tk.StringVar(value=app.p.format);vision=tk.BooleanVar(value=False);stocks=tk.BooleanVar(value=False);voice=tk.BooleanVar(value=False)
    ttk.Label(row,text="Сек.").pack(side="left");ttk.Entry(row,textvariable=duration,width=6).pack(side="left",padx=4)
    ttk.Combobox(row,textvariable=fmt,values=list(FORMATS),state="readonly",width=18).pack(side="left",padx=4)
    for label,var in [("Vision",vision),("Разрешённые стоки",stocks),("Fish Audio",voice)]:ttk.Checkbutton(row,text=label,variable=var).pack(side="left",padx=4)
    selected=list(app.media[i] for i in app.media_list.curselection()) or list(app.media[:8])
    selected=selected[:8];source_label=tk.StringVar(value=f"Исходники: {len(selected)}")
    output=tk.StringVar(value=str(Path.home()/"VortexStudio_exports"))
    brave_key=getattr(app,"creator_brave_key",os.environ.get("BRAVE_SEARCH_API_KEY",""))
    web_model=tk.StringVar(value="");status=tk.StringVar(value="Готово. Публикация вручную после проверки.")
    jobs=[];finished={};events=queue.Queue();cancel=threading.Event();running=False
    buttons=[]
    toolsrow=ttk.Frame(panel);toolsrow.pack(fill="x",pady=6)
    def sources():
        paths=fd.askopenfilenames(parent=w,title="Выбери до 8 исходных видео",filetypes=[("Видео","*.mp4 *.mov *.mkv *.avi *.webm *.m4v")])
        if paths:selected[:]=list(paths)[:8];source_label.set(f"Исходники: {len(selected)}")
    def outdir():
        value=fd.askdirectory(parent=w)
        if value:output.set(value)
    def brave():
        nonlocal brave_key
        value=sd.askstring("Brave Search","Вставь собственный API-ключ Brave Search (хранится только в памяти)",show="•",parent=w)
        if value is not None:
            brave_key=value.strip();app.creator_brave_key=brave_key;status.set("Ключ Brave задан" if brave_key else "Brave выключен")
    def button(parent,label,fn,accent=False):
        b=ttk.Button(parent,text=label,command=fn,style="Accent.TButton" if accent else "TButton");b.pack(side="left",padx=3,pady=4);buttons.append(b);return b
    button(toolsrow,"Исходники…",sources);ttk.Label(toolsrow,textvariable=source_label).pack(side="left",padx=4)
    button(toolsrow,"Brave API",brave);button(toolsrow,"Папка экспорта",outdir)
    ttk.Label(panel,textvariable=output,wraplength=950).pack(anchor="w")
    webrow=ttk.Frame(panel);webrow.pack(fill="x",pady=4)
    ttk.Label(webrow,text="OpenAI Web Search model (необязательно, обычный платный API):").pack(side="left")
    ttk.Entry(webrow,textvariable=web_model,width=22).pack(side="left",padx=4)
    ttk.Label(panel,text="YouTube: ключ из API +. Brave: ключ выше. Без ключей агент работает с локальными видео и стоками; веб-поиск недоступен.",wraplength=950).pack(anchor="w")
    tree=ttk.Treeview(panel,columns=("n","brief","duration","state"),show="headings",height=7,selectmode="browse")
    for key,label,width in [("n","#",45),("brief","Задание",465),("duration","Сек.",70),("state","Состояние",250)]:tree.heading(key,text=label);tree.column(key,width=width)
    tree.pack(fill="both",expand=True,pady=6)
    progress=ttk.Label(panel,textvariable=status,foreground="#35d4ff",wraplength=950);progress.pack(fill="x",pady=4)
    def add():
        try:
            if len(jobs)>=farm.MAX_JOBS:raise ValueError("До 10 задач. Очисти очередь после завершения.")
            j=farm.validate(farm.Job(brief.get("1.0","end").strip(),float(duration.get()),fmt.get(),tuple(selected),app.p.music,voice.get(),vision.get(),stocks.get()))
        except ValueError as e:status.set(str(e));return
        idx=len(jobs);jobs.append(j);tree.insert("","end",iid=str(idx),values=(idx+1,j.brief[:100],j.duration,"В очереди"))
    def start():
        nonlocal running
        if running or not jobs:return
        if not mb.askyesno("Запуск производства",f"Обработать до {len(jobs)} заданий? ИИ и включённые API расходуют квоты и могут быть платными. Файлы и выбранные кадры передаются выбранному провайдеру. Публикация не выполняется.",parent=w):return
        fish=app.external_keys.get("Fish Audio",("",""))
        if any(j.voice for j in jobs) and not all(fish):
            status.set("Для Fish Audio настрой ключ и Voice ID в API +");return
        cfg={"ai":(app.ai_provider,app.ai_models[app.ai_provider],app.ai_keys[app.ai_provider]),
             "research":{"youtube":app.external_keys.get("YouTube",("","")),"brave":brave_key,"openai":app.ai_keys.get("OpenAI",""),"web_model":web_model.get().strip()},
             "stocks":dict(app.external_keys),"allow_freesound":app.allow_freesound,"fish":fish,"fish_model":getattr(app,"fish_model","s3-pro-free")}
        root=output.get()
        running=True;app.busy=True;cancel.clear()
        for b in buttons:b.config(state="disabled")
        stop.config(state="normal")
        def worker():
            try:
                for i,j in enumerate(jobs[:]):
                    if cancel.is_set():break
                    if i in finished:continue
                    def notify(stage,detail):events.put(("progress",i,stage,detail))
                    def approve(assets):
                        answer=queue.Queue(maxsize=1);events.put(("approve",i,assets,answer))
                        while not cancel.is_set():
                            try:return answer.get(timeout=.25)
                            except queue.Empty:pass
                        return False
                    try:
                        path=farm.produce(j,cfg,root,notify,cancel,approve);events.put(("finished",i,str(path)))
                    except farm.Cancelled:events.put(("cancelled",i));break
                    except Exception as e:
                        vlog.failure("errors","Creator job",e);events.put(("error",i,vlog.redact(str(e))[:300]))
            finally:events.put(("done",))
        threading.Thread(target=worker,daemon=True).start()
    def poll():
        nonlocal running
        try:
            while True:
                event=events.get_nowait();kind=event[0]
                if kind=="progress":
                    _,i,stage,detail=event;tree.set(str(i),"state",stage);status.set(f"{i+1}/{len(jobs)} — {stage}: {detail}")
                elif kind=="approve":
                    _,i,assets,answer=event
                    ok=mb.askyesno("Проверить материалы","Скачать только эти материалы для задания "+str(i+1)+"?\n\n"+"\n".join(a.title[:110]+" / "+a.license for a in assets),parent=w)
                    answer.put(ok)
                elif kind=="finished":
                    _,i,path=event;finished[i]=path;tree.set(str(i),"state","Готово к проверке")
                elif kind=="error":
                    _,i,msg=event;tree.set(str(i),"state","Ошибка");status.set(msg)
                elif kind=="cancelled":tree.set(str(event[1]),"state","Остановлено")
                elif kind=="done":
                    running=False;app.busy=False
                    for b in buttons:b.config(state="normal")
                    stop.config(state="disabled");status.set(f"Очередь завершена/остановлена. Готово: {len(finished)} из {len(jobs)}. Проверь видео перед публикацией.")
        except queue.Empty:pass
        w.after(100,poll)
    def folder():
        sel=tree.selection()
        return Path(finished[int(sel[0])]) if sel and int(sel[0]) in finished else None
    def open_result():
        p=folder()
        if p:windows_ui.open_folder(p)
        else:status.set("Выбери завершённое задание")
    def play():
        p=folder()
        if p:app.launch_video(str(p/"video.mp4"))
        else:status.set("Выбери завершённое задание")
    def upload():
        p=folder()
        if not p:status.set("Выбери завершённое задание");return
        if mb.askyesno("Проверка перед публикацией","Проверь видео, лицензии, авторство, заголовок и маркировку изменённого контента. Открыть YouTube Studio? Загрузка выполняется вручную.",parent=w):
            windows_ui.open_folder(p);webbrowser.open("https://studio.youtube.com/")
    def clear():
        if running:return
        jobs.clear();finished.clear();tree.delete(*tree.get_children())
    actions=ttk.Frame(panel);actions.pack(fill="x")
    button(actions,"+ В очередь",add);button(actions,"▶ Запуск очереди",start,True)
    stop=ttk.Button(actions,text="Стоп после шага",command=cancel.set,state="disabled");stop.pack(side="left",padx=3)
    button(actions,"Очистить",clear)
    resultbar=ttk.Frame(panel);resultbar.pack(fill="x")
    button(resultbar,"Смотреть",play);button(resultbar,"Папка результата",open_result);button(resultbar,"YouTube Studio",upload)
    def close():
        if running:
            if mb.askyesno("Очередь работает","Запросить остановку? Текущий сетевой запрос или FFmpeg может закончиться не сразу.",parent=w):cancel.set()
            return
        app.creator_window=None;w.destroy()
    w.protocol("WM_DELETE_WINDOW",close);poll()
