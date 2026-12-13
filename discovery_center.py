"""Unified manual search and local import with explicit rights review."""
import queue,threading,webbrowser,importlib.util
import tkinter as tk
from tkinter import ttk,messagebox as mb
from pathlib import Path
import discovery,media_hunter
import vortex_logs as vlog

def open_center(app):
    if app.busy or app.grab_current():return
    w=tk.Toplevel(app);w.title("VORTEX / DISCOVERY HUB");w.geometry("1050x690");w.minsize(790,560);w.transient(app);w.grab_set()
    panel=ttk.Frame(w,padding=14);panel.pack(fill="both",expand=True)
    ttk.Label(panel,text="DISCOVERY HUB  /  MULTI-SOURCE",font=("Segoe UI",18,"bold"),foreground="#35d4ff").pack(anchor="w",pady=6)
    ttk.Label(panel,text="Поиск по открытым каталогам и подключённым API. Ссылки не скачиваются автоматически.",wraplength=950).pack(anchor="w")
    term=tk.StringVar(value="forest storm");kind=tk.StringVar(value="video");status=tk.StringVar(value="Готово")
    row=ttk.Frame(panel);row.pack(fill="x",pady=8)
    ttk.Entry(row,textvariable=term).pack(side="left",fill="x",expand=True)
    ttk.Combobox(row,textvariable=kind,values=("video","image","audio"),state="readonly",width=10).pack(side="left",padx=5)
    results=[];q=queue.Queue();pending=False;buttons=[]
    bottom=ttk.Frame(panel);bottom.pack(side="bottom",fill="x")
    ttk.Label(panel,textvariable=status,foreground="#35d4ff",wraplength=950).pack(side="bottom",fill="x",pady=6)
    tree=ttk.Treeview(panel,columns=("provider","title","license","mode"),show="headings",selectmode="browse")
    for col,name,width in [("provider","Источник",155),("title","Название",430),("license","Лицензия",130),("mode","Доступ",100)]:
        tree.heading(col,text=name);tree.column(col,width=width)
    tree.pack(fill="both",expand=True)
    def task(fn):
        nonlocal pending
        if pending:return
        pending=True;status.set("Работаю…")
        for b in buttons:b.config(state="disabled")
        def job():
            try:q.put(("ok",fn()))
            except Exception as e:vlog.failure("media","Discovery Hub",e);q.put(("err",vlog.redact(str(e))[:350]))
        threading.Thread(target=job,daemon=True).start()
        def poll():
            nonlocal pending
            try:event,value=q.get_nowait()
            except queue.Empty:w.after(100,poll);return
            pending=False
            for b in buttons:b.config(state="normal")
            if event=="err":status.set("Ошибка: "+value);return
            mode,data=value
            if mode=="search":
                items,errors=data;results[:]=items;tree.delete(*tree.get_children())
                for i,r in enumerate(items):tree.insert("","end",iid=str(i),values=(r.provider,r.title,r.license,"Импорт" if r.asset else "Ссылка"))
                status.set(f"Найдено {len(items)}; недоступных источников {len(errors)}. "+("; ".join(errors)[:300] if errors else ""))
            elif mode=="import":
                path,kind=data
                app.snapshot()
                if kind=="audio":app.p.music=path
                elif path not in app.media:app.media.append(path);app.media_list.insert("end",Path(path).name)
                app.refresh();status.set("Импортировано: "+Path(path).name)
        w.after(100,poll)
    def search():
        k,t,configs,allow=kind.get(),term.get(),dict(app.external_keys),app.allow_freesound
        task(lambda:("search",discovery.references(k,t,configs,allow)))
    def selected():
        sel=tree.selection();return results[int(sel[0])] if sel else None
    def source():
        item=selected()
        if item:webbrowser.open(item.source)
    def download():
        item=selected()
        if not item or not item.asset:status.set("Выбери материал с доступом «Импорт»");return
        if not mb.askyesno("Импорт","Проверь лицензию и права третьих лиц. Скачать файл? Аудио заменит музыкальную дорожку.",parent=w):return
        task(lambda:("import",(media_hunter.download(item.asset,media_hunter.new_session()),item.kind)))
    def diagnostics():
        names=("httpx","tenacity","cachetools","rapidfuzz","requests","certifi","charset_normalizer","idna","keyring","jwt","mcp","cv2","numpy","PIL","scenedetect","soundfile","librosa","mutagen","faster_whisper")
        text="\n".join(f"{n}: {'установлен' if importlib.util.find_spec(n) else 'не установлен'}" for n in names)
        mb.showinfo("Библиотеки",text,parent=w)
    for parent,label,fn in [(row,"ПОИСК",search),(bottom,"Открыть источник",source),(bottom,"Импорт",download),(bottom,"Библиотеки",diagnostics)]:
        b=ttk.Button(parent,text=label,command=fn,style="Accent.TButton" if label=="ПОИСК" else "TButton");b.pack(side="left",padx=4,pady=4);buttons.append(b)
    w.protocol("WM_DELETE_WINDOW",lambda:None if pending else w.destroy())
