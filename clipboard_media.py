"""Import existing local media paths from the clipboard; no network downloads."""
import os,time
from pathlib import Path
from urllib.parse import urlsplit, unquote

EXTENSIONS={'.mp4','.mov','.mkv','.avi','.webm','.m4v'}

def windows_files():
    if os.name != 'nt': return []
    import ctypes as c
    from ctypes import wintypes as w
    u=c.WinDLL('user32',use_last_error=True); s=c.WinDLL('shell32',use_last_error=True)
    u.OpenClipboard.argtypes=[w.HWND]; u.OpenClipboard.restype=w.BOOL
    u.GetClipboardData.argtypes=[w.UINT]; u.GetClipboardData.restype=w.HANDLE
    u.CloseClipboard.argtypes=[]; u.CloseClipboard.restype=w.BOOL
    s.DragQueryFileW.argtypes=[w.HANDLE,w.UINT,w.LPWSTR,w.UINT]; s.DragQueryFileW.restype=w.UINT
    for attempt in range(5):
        if u.OpenClipboard(None):break
        time.sleep(.025)
    else:return []
    try:
        handle=u.GetClipboardData(15) # CF_HDROP
        if not handle: return []
        paths=[]
        for i in range(min(s.DragQueryFileW(handle,0xffffffff,None,0),1000)):
            n=s.DragQueryFileW(handle,i,None,0); b=c.create_unicode_buffer(n+1)
            if s.DragQueryFileW(handle,i,b,n+1): paths.append(b.value)
        return paths
    finally: u.CloseClipboard()

def media_paths(items):
    result=[]
    for item in items:
        value=os.fspath(item).strip().strip('"').strip()
        if value.lower().startswith('file://'):
            u=urlsplit(value)
            if u.netloc not in ('','localhost'): continue
            value=unquote(u.path)
            if os.name=='nt' and len(value)>2 and value[0]=='/' and value[2]==':': value=value[1:]
        if '://' in value: continue
        try:
            p=Path(value).expanduser()
            if p.suffix.lower() in EXTENSIONS and p.is_file():
                path=str(p.resolve())
                if path not in result: result.append(path)
        except (OSError,ValueError): pass
    return result

def read_media(root):
    paths=windows_files()
    if not paths:
        import tkinter as tk
        try: paths=root.clipboard_get().splitlines()
        except tk.TclError: paths=[]
    return media_paths(paths)
