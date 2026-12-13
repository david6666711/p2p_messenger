"""Shared desktop editing shortcuts, context menus and optional native file drops."""
import os,subprocess,sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox as mb
import clipboard_media
import vortex_logs as vlog

TEXT=(tk.Text,tk.Entry,ttk.Entry,ttk.Combobox,tk.Spinbox,ttk.Spinbox)
TAG="VortexDesktopEditing"
KEYS={"a":"all","c":"copy","x":"cut","v":"paste","z":"undo","y":"redo",
      "cyrillic_ef":"all","cyrillic_es":"copy","cyrillic_che":"cut","cyrillic_em":"paste",
      "cyrillic_ya":"undo","cyrillic_en":"redo"}
WIN_KEYS={65:"all",67:"copy",88:"cut",86:"paste",90:"undo",89:"redo"}

def is_text(widget):return isinstance(widget,TEXT)

def editable(widget):
    if isinstance(widget,ttk.Widget):
        return not widget.instate(("disabled",)) and not widget.instate(("readonly",))
    return str(widget.cget("state"))=="normal"

def protected(widget):
    try:return bool(widget.cget("show"))
    except tk.TclError:return False

def selection(widget):
    try:
        if isinstance(widget,tk.Text):return widget.get("sel.first","sel.last")
        return widget.get()[widget.index("sel.first"):widget.index("sel.last")]
    except tk.TclError:return ""

def copy(widget,value):
    widget.clipboard_clear();widget.clipboard_append(value)

def action(widget,op):
    if op=="all":
        if isinstance(widget,tk.Text):
            widget.tag_add("sel","1.0","end-1c");widget.mark_set("insert","end-1c")
        else:widget.selection_range(0,"end");widget.icursor("end")
    elif op in ("copy","cut"):
        if protected(widget):return
        value=selection(widget)
        if value:
            copy(widget,value)
            if op=="cut" and editable(widget):
                if isinstance(widget,tk.Text):widget.delete("sel.first","sel.last")
                else:widget.delete("sel.first","sel.last")
    elif op=="paste" and editable(widget):
        try:value=widget.clipboard_get()
        except tk.TclError:return
        if not isinstance(widget,tk.Text):value=value.replace("\r\n"," ").replace("\r"," ").replace("\n"," ")
        # Replace selection, including in Tk Text, regardless of keyboard layout.
        if isinstance(widget,tk.Text):
            if selection(widget):widget.delete("sel.first","sel.last")
            widget.insert("insert",value)
            if widget.cget("undo"):widget.edit_separator()
        else:
            if selection(widget):widget.delete("sel.first","sel.last")
            widget.insert("insert",value)
    elif op in ("undo","redo") and isinstance(widget,tk.Text) and editable(widget):
        try:widget.edit_undo() if op=="undo" else widget.edit_redo()
        except tk.TclError:pass

def install(root):
    """Attach a custom binding tag before widget/class bindings, including future dialogs."""
    def decorate(widget):
        if not is_text(widget):return
        tags=widget.bindtags()
        if TAG not in tags:
            widget.bindtags((TAG,)+tags)
            if isinstance(widget,tk.Text) and editable(widget):
                widget.configure(undo=True,autoseparators=True,maxundo=100)
    def mapped(event):decorate(event.widget)
    def walk(w):
        decorate(w)
        for child in w.winfo_children():walk(child)
    def keyboard(event):
        key=event.keysym.lower()
        op=None
        if event.state&0x4 and not event.state&0x8 and not event.state&0x20000:
            op=(WIN_KEYS.get(event.keycode) if os.name=="nt" else None) or KEYS.get(key)
            if key=="insert":op="copy"
            if op=="undo" and event.state&1:op="redo"
        elif event.state&1:
            if key=="insert":op="paste"
            elif key=="delete":op="cut"
        if op:
            try:action(event.widget,op)
            except tk.TclError:pass
            return "break"
    def virtual(event,op):
        try:action(event.widget,op)
        except tk.TclError:pass
        return "break"
    def popup(event):
        widget=event.widget;widget.focus_set()
        menu=tk.Menu(widget,tearoff=False,bg="#1d2438",fg="#eef2ff",activebackground="#7040b8",activeforeground="white")
        for label,op,shortcut in [("Вырезать","cut","Ctrl+X"),("Копировать","copy","Ctrl+C"),("Вставить","paste","Ctrl+V"),("Выделить всё","all","Ctrl+A")]:
            enabled=(op=="all" or (op=="paste" and editable(widget)) or (op in ("copy","cut") and not protected(widget) and (op=="copy" or editable(widget))))
            menu.add_command(label=label,accelerator=shortcut,state="normal" if enabled else "disabled",command=lambda op=op:action(widget,op))
        if isinstance(widget,tk.Text) and editable(widget):
            menu.add_separator();menu.add_command(label="Отменить",accelerator="Ctrl+Z",command=lambda:action(widget,"undo"))
            menu.add_command(label="Повторить",accelerator="Ctrl+Y",command=lambda:action(widget,"redo"))
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release();menu.destroy()
        return "break"
    root.bind_class(TAG,"<KeyPress>",keyboard)
    root.bind_class(TAG,"<Button-3>",popup)
    for name,op in [("<<Paste>>","paste"),("<<Copy>>","copy"),("<<Cut>>","cut"),("<<SelectAll>>","all")]:
        root.bind_class(TAG,name,lambda event,op=op:virtual(event,op))
    root.bind_all("<Map>",mapped,add="+")
    walk(root)

def open_folder(path,select=False):
    p=Path(path).resolve()
    if not p.exists():raise FileNotFoundError(str(p))
    if os.name=="nt":
        if select and p.is_file():subprocess.Popen(["explorer.exe","/select,"+str(p)],shell=False)
        else:os.startfile(str(p if p.is_dir() else p.parent))
    elif sys.platform=="darwin":
        subprocess.Popen(["open","-R",str(p)] if select and p.is_file() else ["open",str(p if p.is_dir() else p.parent)],shell=False)
    else:subprocess.Popen(["xdg-open",str(p if p.is_dir() else p.parent)],shell=False)

def setup_media(app):
    lb=app.media_list
    def selected():return [app.media[i] for i in lb.curselection() if i<len(app.media)]
    def show_folder():
        paths=selected()
        if paths:
            try:open_folder(paths[0],True)
            except Exception as e:mb.showerror("Проводник",str(e),parent=app)
    def copy_paths():
        paths=selected()
        if paths:copy(lb,"\n".join(paths))
    def play():
        paths=selected()
        if paths:app.launch_video(paths[0])
    def popup(event):
        if lb.size():
            index=lb.nearest(event.y)
            if index not in lb.curselection():lb.selection_clear(0,"end");lb.selection_set(index)
        menu=tk.Menu(lb,tearoff=False,bg="#1d2438",fg="#eef2ff",activebackground="#7040b8")
        for name,fn in [("Импорт файлов…",app.import_media),("Вставить файлы из буфера",app.paste_media),("Добавить на шкалу",app.add_media),("Открыть в плеере",play),("Показать в Проводнике",show_folder),("Копировать пути",copy_paths)]:
            menu.add_command(label=name,command=fn)
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release();menu.destroy()
        return "break"
    lb.bind("<Button-3>",popup)
    lb.bind("<Control-a>",lambda _: (lb.selection_set(0,"end"),"break")[1])
    lb.bind("<Control-c>",lambda _: (copy_paths(),"break")[1])
    try:
        from tkinterdnd2 import TkinterDnD,DND_FILES
        TkinterDnD._require(app)
        lb.drop_target_register(DND_FILES)
        def drop(event):
            if app.busy or app.grab_current():return "refuse_drop"
            try:
                paths=clipboard_media.media_paths(app.tk.splitlist(event.data))
                if not paths:return "refuse_drop"
                app.add_import_paths(paths);return "copy"
            except (ValueError,tk.TclError):return "refuse_drop"
        lb.dnd_bind("<<Drop>>",drop)
        vlog.event("app","Native file drag and drop enabled")
        return True
    except Exception as e:
        vlog.event("app","Optional drag and drop unavailable: %s",type(e).__name__)
        return False

def add_menu(app):
    menu=tk.Menu(app,tearoff=False)
    files=tk.Menu(menu,tearoff=False)
    files.add_command(label="Новый проект",command=app.new)
    files.add_command(label="Открыть проект…",accelerator="Ctrl+O",command=app.open)
    files.add_command(label="Сохранить проект…",accelerator="Ctrl+S",command=app.save)
    files.add_separator()
    files.add_command(label="Импорт видео…",command=app.import_media)
    files.add_command(label="Вставить видео из буфера",command=app.paste_media)
    files.add_command(label="Экспорт MP4…",command=app.render)
    files.add_separator();files.add_command(label="Выход",command=app.close_studio)
    menu.add_cascade(label="Файл",menu=files)
    windows=tk.Menu(menu,tearoff=False)
    def maximize():
        try:app.state("zoomed")
        except tk.TclError:app.attributes("-zoomed",True)
    windows.add_command(label="Развернуть",command=maximize)
    windows.add_command(label="Восстановить",command=lambda:app.state("normal"))
    windows.add_command(label="Свернуть",command=app.iconify)
    windows.add_separator()
    windows.add_command(label="Папка студии",command=lambda:open_folder(Path(__file__).parent))
    windows.add_command(label="Папка логов",command=app.open_logs)
    menu.add_cascade(label="Окно",menu=windows)
    app.configure(menu=menu)
