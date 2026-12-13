from __future__ import annotations
import base64, copy, queue, threading, tempfile, subprocess, traceback, os
import vortex_logs as vlog
if __name__ == '__main__':
    vlog.setup(); vlog.install_hooks(); vlog.event('app','VORTEX Studio 0.15 startup')
import ai_director
import clipboard_media
import ai_studio
import external_apis
import connection_center
import startup
import ui_icons
import chatgpt_center
import mcp_bridge
import player_control
import mini_studio
import discovery_center
import windows_ui
import creator_center
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
from engine import Clip, Project, FORMATS, TEMPLATES, probe, preview, export, auto_project, executable, EFFECTS

VIDEO=[('Видео','*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),('Все файлы','*.*')]
AUDIO=[('Аудио / видео','*.mp3 *.wav *.ogg *.flac *.m4a *.aac *.mp4 *.webm'),('Все файлы','*.*')]
BG='#070a12'
SURFACE='#131826'
PANEL='#121827'
PANEL2='#1d2438'
FG='#eef2ff'
MUTED='#9aa6c5'
ACC='#9b45ee'
ACC2='#35d4ff'
ACC3='#00d18f'
BORDER='#29324d'

class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('VORTEX STUDIO / Cyberpunk Pro 0.15')
        self.geometry('1460x910')
        self.minsize(1120, 760)
        self.configure(bg=BG)
        self.ai_keys={'OpenAI':os.environ.get('OPENAI_API_KEY',''), 'OpenRouter':os.environ.get('OPENROUTER_API_KEY',''), 'Ollama':'','ChatGPT':''}
        self.ai_provider='OpenRouter'
        self.external_keys=external_apis.initial();self.allow_freesound=False;self.last_narration=''
        self.ai_models=dict(ai_director.DEFAULT_MODELS)
        self.player_config=player_control.load();self.last_video=None;self.mini_window=None;self.ai_task_status=''
        try:
            import chatgpt_login
            auth=chatgpt_login.summary()
            if auth['connected'] and auth['plan']:self.ai_provider='ChatGPT'
        except Exception as e:vlog.failure('api','Restore ChatGPT selection',e)
        self.p=Project(); self.media=[]; self.selected=None; self.history=[]; self.events=queue.Queue(); self.busy=False
        self.preview_id=0; self.preview_active=False; self.preview_pending=None; self.playhead=0; self.photo=None; self.drag=None
        self.protocol('WM_DELETE_WINDOW',self.close_studio)
        self.configure_styles()
        self.icons={}
        self.mcp_bridge=mcp_bridge.Bridge(self)
        self.build()
        self.after(50,self.poll)
        windows_ui.install(self)
        windows_ui.add_menu(self)
        self.dnd_enabled=windows_ui.setup_media(self)
        def shortcut(event,fn):
            if event.widget.winfo_toplevel()!=self or self.grab_current():return
            if windows_ui.is_text(event.widget):return
            fn();return 'break'
        self.bind('<Control-s>',lambda e:shortcut(e,self.save))
        self.bind('<Control-o>',lambda e:shortcut(e,self.open))
        self.bind('<Control-z>',lambda e:shortcut(e,self.undo))
        self.bind('<Control-v>',self.paste_media_shortcut)
        self.bind('<Control-V>',self.paste_media_shortcut)
        self.bind('<Control-Cyrillic_em>',self.paste_media_shortcut)
        self.bind('<Shift-Insert>',self.paste_media_shortcut)
        self.refresh()

    def close_studio(self):
        if self.busy and getattr(self,'creator_window',None) is not None:
            mb.showinfo('Creator Farm','Сначала останови очередь и дождись завершения текущего шага.');return
        self.mcp_bridge.stop()
        vlog.event('app','Application closed; busy=%s',self.busy)
        self.destroy()
    def report_callback_exception(self,typ,exc,tb):
        vlog.failure('errors','Tk callback',exc,tb)
        mb.showerror('Ошибка','Ошибка интерфейса: '+typ.__name__+'; см. logs/errors.log')
    def open_logs(self):
        try:
            path=str(vlog.setup())
            if os.name=='nt':os.startfile(path)
            elif __import__('sys').platform=='darwin':subprocess.Popen(['open',path])
            else:subprocess.Popen(['xdg-open',path])
        except Exception as e:
            vlog.failure('app','Open logs folder',e);mb.showerror('Логи',str(e))
    def configure_styles(self):
        self.style=ttk.Style(self)
        self.style.theme_use('clam')
        self.style.configure('.', background=SURFACE, foreground=FG, fieldbackground=PANEL2, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, font=('Segoe UI', 10))
        self.style.configure('Root.TFrame', background=BG)
        self.style.configure('Sidebar.TFrame', background=SURFACE)
        self.style.configure('Card.TFrame', background=PANEL, relief='flat')
        self.style.configure('Card2.TFrame', background=PANEL2, relief='flat')
        self.style.configure('Toolbar.TFrame', background=SURFACE)
        self.style.configure('Title.TLabel', background=SURFACE, foreground=FG, font=('Segoe UI Semibold', 20))
        self.style.configure('Hero.TLabel', background=SURFACE, foreground=ACC2, font=('Segoe UI', 10, 'bold'))
        self.style.configure('Section.TLabel', background=PANEL, foreground=FG, font=('Segoe UI Semibold', 11))
        self.style.configure('Subtle.TLabel', background=PANEL, foreground=MUTED, font=('Segoe UI', 9))
        self.style.configure('Value.TLabel', background=PANEL2, foreground=FG, font=('Segoe UI Semibold', 12))
        self.style.configure('Chip.TLabel', background=PANEL2, foreground=ACC2, font=('Segoe UI', 9, 'bold'))
        self.style.configure('TLabel', background=PANEL, foreground=FG)
        self.style.configure('TButton', font=('Segoe UI',11), padding=(10,8), background=PANEL2, foreground=FG, relief='flat', borderwidth=0)
        self.style.map('TButton', background=[('active', '#27314b')])
        self.style.configure('Accent.TButton', font=('Segoe UI',11,'bold'), padding=(12,9), background=ACC, foreground='white', relief='flat', borderwidth=0)
        self.style.map('Accent.TButton', background=[('active', '#6d49ff')])
        self.style.configure('Sidebar.TButton', padding=(12,8), background=PANEL2, foreground=FG, relief='flat', borderwidth=0)
        self.style.map('Sidebar.TButton', background=[('active', '#25304b')])
        self.style.configure('Danger.TButton', padding=(12,8), background='#65263a', foreground='white', relief='flat', borderwidth=0)
        self.style.map('Danger.TButton', background=[('active', '#7c3148')])
        self.style.configure('Tool.TButton',padding=(4,7),font=('Segoe UI',10,'bold'),background=PANEL2,foreground=FG,borderwidth=0)
        self.style.map('Tool.TButton',background=[('active','#334363')])
        self.style.configure('ToolAccent.TButton',padding=(4,7),font=('Segoe UI',10,'bold'),background='#6535a8',foreground=FG,borderwidth=0)
        self.style.map('ToolAccent.TButton',background=[('active','#8646d0')])
        self.style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=28, borderwidth=0)
        self.style.map('Treeview', background=[('selected', '#324169')])
        self.style.configure('TEntry', fieldbackground=PANEL2, foreground=FG, insertcolor=FG)
        self.style.configure('TCombobox', fieldbackground=PANEL2, foreground=FG, background=PANEL2, arrowcolor=ACC2, padding=(7,5), selectbackground=ACC, selectforeground=FG)
        self.style.map('TCombobox',fieldbackground=[('disabled','#111827'),('readonly',PANEL2)],foreground=[('disabled',MUTED),('readonly',FG)],background=[('active','#334363'),('readonly',PANEL2)],selectbackground=[('readonly',PANEL2)],selectforeground=[('readonly',FG)])
        self.style.map('TEntry',fieldbackground=[('disabled','#111827'),('readonly',PANEL2)],foreground=[('disabled',MUTED),('readonly',FG)])
        self.style.configure('TEntry',padding=(6,4))
        self.style.configure('Treeview.Heading',background=PANEL2,foreground=ACC2,font=('Segoe UI',10,'bold'))
        self.style.configure('Horizontal.TScrollbar',background=PANEL2,troughcolor=BG,arrowcolor=ACC2)
        self.style.configure('Vertical.TScrollbar',background=PANEL2,troughcolor=BG,arrowcolor=ACC2)
        self.style.configure('TCheckbutton', background=PANEL, foreground=FG)
        self.style.configure('Horizontal.TProgressbar', background=ACC2, troughcolor=PANEL2, bordercolor=PANEL2, lightcolor=ACC2, darkcolor=ACC2)
        self.style.configure('Horizontal.TScale', background=PANEL)
        self.option_add('*TCombobox*Listbox.background', PANEL2)
        self.option_add('*TCombobox*Listbox.foreground', FG)
        self.option_add('*TCombobox*Listbox.selectBackground', ACC)

    def build(self):
        self.configure(bg=BG)
        sw,sh=self.winfo_screenwidth(),self.winfo_screenheight()
        self.geometry(f'{min(1440,sw-40)}x{min(900,sh-85)}'); self.minsize(min(1000,sw-40),min(700,sh-85))
        self.style.configure('TNotebook', background=BG, borderwidth=0)
        self.style.configure('TNotebook.Tab', padding=(12,7), background=PANEL2, foreground=MUTED)
        self.style.map('TNotebook.Tab', background=[('selected',PANEL)],foreground=[('selected',ACC2)])
        def label(parent,text,color=FG,size=10,bold=False):
            return tk.Label(parent,text=text,bg=PANEL,fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'))
        def button(parent,text,cmd,accent=False,icon_name=None,tool=False):
            style=('ToolAccent.TButton' if accent else 'Tool.TButton') if tool else ('Accent.TButton' if accent else 'TButton')
            opts={}
            if icon_name:
                k=(icon_name,tool,accent)
                if k not in self.icons:self.icons[k]=ui_icons.icon(self,icon_name,30 if tool else 19,'#ffffff' if accent else ACC2)
                opts={'image':self.icons[k],'compound':'top' if tool else 'left'}
            return ttk.Button(parent,text=text,command=cmd,style=style,**opts)
        def card(parent):return tk.Frame(parent,bg=PANEL,highlightthickness=1,highlightbackground=BORDER)
        bar=card(self);bar.pack(fill='x',padx=8,pady=(8,4))
        label(bar,'◈ VORTEX',ACC2,18,True).pack(side='left',padx=14,pady=10)
        for t,cmd,ic in [('Новый',self.new,'new'),('Открыть',self.open,'folder'),('Сохранить',self.save,'save'),('Отмена',self.undo,'undo')]:button(bar,t,cmd,icon_name=ic).pack(side='left',padx=2)
        button(bar,'ЭКСПОРТ MP4',self.render,True,'export').pack(side='right',padx=10)
        self.fmt=tk.StringVar(value=self.p.format); f=ttk.Combobox(bar,textvariable=self.fmt,values=list(FORMATS),state='readonly',width=16);f.pack(side='right');f.bind('<<ComboboxSelected>>',self.change_format)
        # Workspace controls and independently switchable panels.
        nav=card(self);nav.pack(fill='x',padx=8,pady=4)
        tools=[('Монтаж','film',lambda:self.workspace('Монтаж'),False),('Цвет','color',lambda:self.workspace('Цвет'),False),('Анимация','key',lambda:self.workspace('Анимация'),False),('Аудио','audio',lambda:self.workspace('Аудио'),False),('Плагины','puzzle',lambda:self.workspace('Плагины'),False),('AI / API','ai',self.ai_dialog,False),('AI STUDIO','ai',lambda:ai_studio.open_workspace(self),True),('API +','plug',lambda:connection_center.open_center(self),True),('ChatGPT','ai',lambda:chatgpt_center.open_center(self),True),('MINI','film',lambda:mini_studio.open_mini(self),True),('Поиск','folder',lambda:discovery_center.open_center(self),True),('CREATOR','film',lambda:creator_center.open_center(self),True),('Логи','logs',self.open_logs,False)]
        for i,(t,ic,cmd,accent) in enumerate(tools):
            nav.columnconfigure(i,weight=1,uniform='workspace')
            button(nav,t,cmd,accent,ic,True).grid(row=0,column=i,sticky='nsew',padx=3,pady=4)
        stats=tk.Frame(nav,bg=PANEL);stats.grid(row=1,column=0,columnspan=len(tools),sticky='ew',padx=8,pady=(0,4))
        self.stat_duration=label(stats,'0.0 с',ACC2,10,True);self.stat_duration.pack(side='right',padx=10)
        self.stat_timeline=label(stats,'0',ACC,10,True);self.stat_timeline.pack(side='right');label(stats,'Сцены',MUTED).pack(side='right',padx=5)
        self.stat_media=label(stats,'0',ACC2,10,True);self.stat_media.pack(side='right');label(stats,'Медиа',MUTED).pack(side='right',padx=5)
        # Reserve timeline height before expanding center.
        status=card(self);status.pack(side='bottom',fill='x',padx=8,pady=(4,8));self.status=label(status,'Готово',MUTED);self.status.pack(side='left',padx=10,pady=6);self.progress=ttk.Progressbar(status,length=220);self.progress.pack(side='right',padx=10)
        bottom=card(self);bottom.pack(side='bottom',fill='x',padx=8,pady=4)
        row=tk.Frame(bottom,bg=PANEL);row.pack(fill='x',padx=8,pady=5);label(row,'02 / TIMELINE',ACC2,11,True).pack(side='left',padx=5)
        for t,cmd,ic in [('',lambda:self.move(-1),'left'),('',lambda:self.move(1),'right'),('Разрезать',self.split,'cut'),('Копия',self.duplicate,'copy'),('Удалить',self.delete,'delete')]:button(row,t,cmd,icon_name=ic).pack(side='left',padx=2)
        self.timeline=tk.Canvas(bottom,height=132,bg='#090d18',highlightthickness=0);self.timeline.pack(fill='x',padx=8);sc=ttk.Scrollbar(bottom,orient='horizontal',command=self.timeline.xview);sc.pack(fill='x',padx=8,pady=3);self.timeline.configure(xscrollcommand=sc.set);self.timeline.bind('<Button-1>',self.timeline_click);self.timeline.bind('<ButtonRelease-1>',self.timeline_release);self.timeline.bind('<Configure>',lambda _:self.draw_timeline())
        main=ttk.Panedwindow(self,orient='horizontal');main.pack(fill='both',expand=True,padx=8,pady=4)
        left=card(main);mid=card(main);right=card(main);main.add(left,weight=2);main.add(mid,weight=5);main.add(right,weight=3)
        left_tabs=ttk.Notebook(left);left_tabs.pack(fill='both',expand=True,padx=5,pady=5)
        media=tk.Frame(left_tabs,bg=PANEL);auto=tk.Frame(left_tabs,bg=PANEL);left_tabs.add(media,text='Медиа');left_tabs.add(auto,text='Автомонтаж');self.left_tabs=left_tabs
        label(media,'01 / MEDIA BIN',ACC2,11,True).pack(anchor='w',padx=8,pady=8)
        button(media,'Импорт видео',self.import_media,True,'folder').pack(fill='x',padx=8,pady=4)
        button(media,'Вставить из буфера · Ctrl+V',self.paste_media).pack(fill='x',padx=8,pady=4)
        button(media,'AI / API',self.ai_dialog).pack(fill='x',padx=8,pady=4)
        self.media_list=tk.Listbox(media,bg='#0a0e19',fg=FG,selectbackground=ACC,selectforeground='white',relief='flat',exportselection=False,selectmode='extended',height=6);self.media_list.pack(fill='both',expand=True,padx=8,pady=6);self.media_list.bind('<Double-Button-1>',lambda _:self.add_media())
        button(media,'+ На шкалу',self.add_media).pack(fill='x',padx=8,pady=8)
        label(auto,'AUTO CUT / AI',ACC2,11,True).pack(anchor='w',padx=8,pady=8)
        self.template=tk.StringVar(value=list(TEMPLATES)[0]);ttk.Combobox(auto,textvariable=self.template,values=list(TEMPLATES),state='readonly',width=19).pack(fill='x',padx=8,pady=6)
        label(auto,'Длительность (сек)',MUTED).pack(anchor='w',padx=8);self.target=tk.StringVar(value='20');ttk.Entry(auto,textvariable=self.target).pack(fill='x',padx=8,pady=6)
        for t,cmd in [('Автомонтаж',self.auto),('Пакет: 4 ролика',self.batch),('AI Режиссёр / API',self.ai_dialog)]:button(auto,t,cmd,True).pack(fill='x',padx=8,pady=5)
        label(mid,'PROGRAM MONITOR  /  VORTEX',ACC2,11,True).pack(anchor='w',padx=10,pady=8)
        self.screen=tk.Label(mid,bg='#05070d',fg=MUTED,text='V O R T E X\n\nИмпортируй видео для начала монтажа',font=('Segoe UI',13));self.screen.pack(fill='both',expand=True,padx=8,pady=5)
        self.scrub=tk.DoubleVar();self.scrubber=ttk.Scale(mid,from_=0,to=1,variable=self.scrub,command=self.scrub_event);self.scrubber.pack(fill='x',padx=10,pady=4)
        row=tk.Frame(mid,bg=PANEL);row.pack(fill='x',padx=8,pady=5);self.time=label(row,'00.0 / 00.0',ACC2,10,True);self.time.pack(side='left');button(row,'Просмотр',self.play,True,'play').pack(side='right');button(row,'Плеер',lambda:player_control.settings(self),icon_name='play').pack(side='right',padx=4)
        self.inspector=ttk.Notebook(right);self.inspector.pack(fill='both',expand=True,padx=5,pady=5)
        tabs={}
        for name in ['Свойства','Цвет','Анимация','Аудио','Плагины']:
            tabs[name]=tk.Frame(self.inspector,bg=PANEL);self.inspector.add(tabs[name],text=name)
        props=tabs['Свойства'];self.name=label(props,'Ничего не выбрано',ACC2,10,True);self.name.configure(wraplength=260);self.name.pack(fill='x',padx=8,pady=6);self.vars={}
        def field(parent,k,l,values=None):
            row=tk.Frame(parent,bg=PANEL);row.pack(fill='x',padx=8,pady=2);label(row,l,MUTED,9).pack(side='left');v=tk.StringVar();self.vars[k]=v
            w=ttk.Combobox(row,textvariable=v,values=values,state='readonly',width=12) if values else ttk.Entry(row,textvariable=v,width=12);w.pack(side='right',fill='x',expand=True,padx=(8,0))
        for k,l in [('start','Начало'),('end','Конец'),('speed','Скорость'),('volume','Громкость'),('zoom','Зум')]:field(props,k,l)
        field(props,'position','Титр',['Верх','Центр','Низ']);field(props,'color','Цвет',['Белый','Жёлтый','Красный','Фиолетовый']);field(props,'fit','Кадр',['Заполнить','Вписать']);self.fade=tk.BooleanVar();ttk.Checkbutton(props,text='Затемнение',variable=self.fade).pack(anchor='w',padx=8,pady=3)
        self.caption=tk.Text(props,height=3,bg=PANEL2,fg=FG,insertbackground=FG,wrap='word',relief='flat');self.caption.pack(fill='x',padx=8,pady=4);button(props,'Применить',self.apply,True).pack(fill='x',padx=8,pady=4)
        col=tabs['Цвет'];label(col,'COLOR LAB',ACC2,12,True).pack(anchor='w',padx=8,pady=8);self.effect=tk.StringVar(value='None');ttk.Combobox(col,textvariable=self.effect,values=list(EFFECTS),state='readonly').pack(fill='x',padx=8,pady=8);button(col,'Применить эффект',self.apply_effect,True).pack(fill='x',padx=8);label(col,'Пресеты работают при экспорте.',MUTED,9).pack(pady=8)
        anim=tabs['Анимация'];label(anim,'KEYFRAME LAB / ZOOM',ACC2,11,True).pack(anchor='w',padx=8,pady=6);self.keys=tk.Listbox(anim,height=5,bg='#090d18',fg=FG,selectbackground=ACC,exportselection=False,relief='flat');self.keys.pack(fill='both',expand=True,padx=8,pady=4);self.key_time=tk.StringVar(value='0');self.key_zoom=tk.StringVar(value='1.2')
        for name,v in [('Время от начала, сек',self.key_time),('Масштаб 1–2',self.key_zoom)]:label(anim,name,MUTED,9).pack(anchor='w',padx=8);ttk.Entry(anim,textvariable=v).pack(fill='x',padx=8,pady=2)
        button(anim,'◆ Добавить / заменить ключ',self.add_key,True).pack(fill='x',padx=8,pady=3);button(anim,'Удалить ключ',self.remove_key).pack(fill='x',padx=8,pady=3);button(anim,'Плавное приближение',self.zoom_preset).pack(fill='x',padx=8,pady=3)
        audio=tabs['Аудио'];self.audio_labels={};self.audio_vars={}
        for attr,title in [('music','Музыка'),('voice','Диктор')]:
            r=tk.Frame(audio,bg=PANEL);r.pack(fill='x',padx=8,pady=8);button(r,'+ '+title,lambda a=attr:self.choose_audio(a)).pack(side='left');button(r,'×',lambda a=attr:self.clear_audio(a)).pack(side='right');l=label(audio,'Не добавлено',MUTED);l.configure(wraplength=250);l.pack(anchor='w',padx=8);self.audio_labels[attr]=l;v=tk.DoubleVar(value=getattr(self.p,attr+'_volume'));self.audio_vars[attr]=v;ttk.Scale(audio,from_=0,to=1,variable=v,command=lambda val,a=attr:setattr(self.p,a+'_volume',float(val))).pack(fill='x',padx=8,pady=5)
        pl=tabs['Плагины'];label(pl,'PLUGIN DOCK',ACC2,12,True).pack(anchor='w',padx=8,pady=8);self.plugin_list=tk.Listbox(pl,bg='#090d18',fg=FG,selectbackground=ACC,height=5,exportselection=False);self.plugin_list.pack(fill='both',expand=True,padx=8,pady=5);button(pl,'Обновить список',self.scan_plugins).pack(fill='x',padx=8,pady=3);button(pl,'Запустить выбранный',self.run_plugin,True).pack(fill='x',padx=8,pady=3);label(pl,'Только доверенные .py файлы',MUTED,9).pack(pady=6);self.scan_plugins()

    def workspace(self,name):
        if name=='AI / API': self.ai_dialog();return
        self.inspector.select({'Монтаж':0,'Цвет':1,'Анимация':2,'Аудио':3,'Плагины':4}[name])
    def selected_clip(self):
        if self.busy or self.selected is None or not 0<=self.selected<len(self.p.clips):return None
        return self.p.clips[self.selected]
    @vlog.track('app','apply_effect')
    def apply_effect(self):
        c=self.selected_clip()
        if c and self.effect.get() in EFFECTS:self.snapshot();c.effect=self.effect.get();self.refresh()
    def update_keys(self):
        c=self.selected_clip();self.keys.delete(0,'end');self.effect.set(c.effect if c else 'None')
        if c:
            for k in sorted(c.keyframes,key=lambda x:x['time']):self.keys.insert('end',f"◆ {k['time']:.3f} с    ×{k['zoom']:.2f}")
    @vlog.track('app','add_key')
    def add_key(self):
        c=self.selected_clip()
        if not c:return
        try:
            t,z=float(self.key_time.get()),float(self.key_zoom.get())
            if not (0<=t<=c.duration and 1<=z<=2):raise ValueError('Время внутри фрагмента, масштаб 1–2.')
            self.snapshot();c.keyframes=[k for k in c.keyframes if abs(k['time']-t)>1e-6]+[{'time':t,'zoom':z}];self.refresh()
        except ValueError as e:vlog.failure('app','Editor action',e);mb.showerror('Анимация',str(e))
    @vlog.track('app','remove_key')
    def remove_key(self):
        c=self.selected_clip();sel=self.keys.curselection()
        if c and sel:self.snapshot();c.keyframes=sorted(c.keyframes,key=lambda k:k['time']);c.keyframes.pop(sel[0]);self.refresh()
    @vlog.track('app','zoom_preset')
    def zoom_preset(self):
        c=self.selected_clip()
        if c:self.snapshot();c.keyframes=[{'time':0,'zoom':1},{'time':c.duration,'zoom':1.45}];self.refresh()
    def scan_plugins(self):
        self.plugin_paths=sorted((Path(__file__).parent/'plugins').glob('*.py'));self.plugin_list.delete(0,'end')
        for p in self.plugin_paths:self.plugin_list.insert('end',p.stem)
    @vlog.track('plugins','run_plugin')
    def run_plugin(self):
        import runpy, dataclasses, math
        c=self.selected_clip();s=self.plugin_list.curselection()
        if not c or not s:mb.showinfo('Плагины','Выбери фрагмент и плагин.');return
        path=self.plugin_paths[s[0]]
        if not mb.askyesno('Доверенный код',f'Запустить {path.name}? Python-плагин получает права текущего пользователя. Запускай только доверенные файлы.'):return
        try:
            data=dataclasses.asdict(c);data['duration']=c.duration;patch=runpy.run_path(str(path))['apply'](data)
            if not isinstance(patch,dict) or set(patch)-{'effect','keyframes','text','color','position','fade','zoom'}:raise ValueError('Недопустимые поля плагина')
            new=copy.deepcopy(c)
            for k,v in patch.items():setattr(new,k,v)
            if new.effect not in EFFECTS or not 1<=new.zoom<=2 or not isinstance(new.text,str) or not isinstance(new.fade,bool) or new.color not in ['Белый','Жёлтый','Красный','Фиолетовый'] or new.position not in ['Верх','Центр','Низ']:raise ValueError('Недопустимые параметры')
            if len(new.keyframes)>100 or any(not(0<=float(k['time'])<=c.duration and 1<=float(k['zoom'])<=2) for k in new.keyframes):raise ValueError('Недопустимые ключи')
            new.keyframes=[{'time':float(k['time']),'zoom':float(k['zoom'])} for k in new.keyframes]
            self.snapshot();self.p.clips[self.selected]=new;self.refresh()
        except Exception as e:vlog.failure('app','Editor action',e);mb.showerror('Плагин',str(e))

    def snapshot(self): self.history.append(copy.deepcopy(self.p)); self.history=self.history[-30:]
    @vlog.track('app','undo')
    def undo(self):
        if self.history and not self.busy: self.p=self.history.pop(); self.selected=None; self.refresh()
    @vlog.track('app','new')
    def new(self):
        if self.busy:return
        if self.p.clips and not mb.askyesno('Новый','Очистить текущий монтаж?'):return
        self.snapshot(); self.p=Project(); self.selected=None; self.refresh()
    def change_format(self,_=None): self.snapshot(); self.p.format=self.fmt.get(); self.refresh()
    @vlog.track('app','save')
    def save(self):
        path=fd.asksaveasfilename(defaultextension='.vortex.json',filetypes=[('Проект Vortex','*.json')]);
        if path:
            try:self.p.save(path); self.status.config(text='Проект сохранён')
            except Exception as e:vlog.failure('app','Editor action',e);mb.showerror('Ошибка',str(e))
    @vlog.track('app','open')
    def open(self,path=None):
        if self.busy:return
        if path is None:path=fd.askopenfilename(filetypes=[('Проект Vortex','*.json')]);
        if path:
            try:
                p=Project.load(path); self.snapshot(); self.p=p; self.selected=None
                for c in p.clips:
                    if c.path not in self.media:self.media.append(c.path); self.media_list.insert('end',Path(c.path).name)
                self.refresh()
            except Exception as e:vlog.failure('app','Editor action',e);mb.showerror('Ошибка',str(e))
    @vlog.track('media','import_media')
    def import_media(self):
        if self.busy:return
        self.add_import_paths(fd.askopenfilenames(parent=self,filetypes=VIDEO))
    def add_import_paths(self,paths):
        if self.busy:return 0
        count=0
        for path in clipboard_media.media_paths(paths):
            if path not in self.media:
                self.media.append(path);self.media_list.insert('end',Path(path).name);count+=1
        self.stat_media.config(text=str(len(self.media)))
        self.left_tabs.select(0);self.status.config(text=f'Добавлено видео: {count}')
        return count
    def paste_media_shortcut(self,event):
        if windows_ui.is_text(event.widget) or event.widget.winfo_toplevel()!=self or self.grab_current():return
        self.paste_media(); return 'break'
    @vlog.track('media','paste_media')
    def paste_media(self):
        if self.busy:return
        paths=clipboard_media.read_media(self)
        if not paths:
            mb.showinfo('Буфер обмена','Скопируй видеофайлы в Проводнике или их полные пути. Ссылки на сайты не импортируются.');return
        count=self.add_import_paths(paths)
        self.status.config(text=f'Из буфера добавлено: {count}')
    @vlog.track('app','add_media')
    def add_media(self):
        if self.busy:return
        indices=self.media_list.curselection()
        if not indices:return
        self.snapshot()
        try:
            for i in indices:
                path=self.media[i]; info=probe(path)
                if info['video'] and info['duration']>.08:self.p.clips.append(Clip(path,0,info['duration']))
            self.selected=len(self.p.clips)-1 if self.p.clips else None; self.playhead=self.start_of(self.selected) if self.selected is not None else 0; self.refresh()
        except Exception as e:vlog.failure('app','Editor action',e);mb.showerror('Ошибка',str(e)); self.refresh()
    def refresh(self):
        self.fmt.set(self.p.format); self.scrubber.config(to=max(.001,self.p.duration)); self.playhead=min(self.playhead,self.p.duration); self.scrub.set(self.playhead)
        self.stat_media.config(text=str(len(self.media)))
        self.stat_timeline.config(text=str(len(self.p.clips)))
        self.stat_duration.config(text=f'{self.p.duration:.1f} с')
        for attr,l in self.audio_labels.items():
            path=getattr(self.p,attr); l.config(text=Path(path).name if path else 'Не добавлено'); self.audio_vars[attr].set(getattr(self.p,attr+'_volume'))
        self.draw_timeline(); self.load_props(); self.request_preview()
    def load_props(self):
        if self.selected is None or self.selected>=len(self.p.clips):
            self.name.config(text='Ничего не выбрано'); self.caption.delete('1.0','end'); self.update_keys(); return
        c=self.p.clips[self.selected]; self.name.config(text=Path(c.path).name)
        for k,v in self.vars.items():v.set(str(round(getattr(c,k),4)) if isinstance(getattr(c,k),(int,float)) else getattr(c,k))
        self.fade.set(c.fade); self.caption.delete('1.0','end'); self.caption.insert('1.0',c.text); self.update_keys()
    @vlog.track('app','apply')
    def apply(self):
        if self.selected is None or self.busy:return
        c=copy.copy(self.p.clips[self.selected]);
        try:
            for k,v in self.vars.items():setattr(c,k,float(v.get()) if k in ('start','end','speed','volume','zoom') else v.get())
            c.text=self.caption.get('1.0','end-1c'); c.fade=self.fade.get(); d=probe(c.path)['duration']
            if not (0<=c.start<c.end<=d+.05 and .5<=c.speed<=2 and 0<=c.volume<=2 and 1<=c.zoom<=2 and c.duration>=.08):raise ValueError('Проверь границы, скорость 0.5–2, громкость 0–2, зум 1–2.')
            self.snapshot(); self.p.clips[self.selected]=c; self.playhead=self.start_of(self.selected); self.refresh()
        except Exception as e:vlog.failure('app','Editor action',e);mb.showerror('Ошибка',str(e))
    def start_of(self,i):return sum(c.duration for c in self.p.clips[:i])
    def locate(self,t):
        if not self.p.clips:return None,0
        for i,c in enumerate(self.p.clips):
            if t< c.duration or i==len(self.p.clips)-1:return i,c.start+max(0,t)*c.speed
            t-=c.duration
    def select(self,i):
        self.selected=i; self.playhead=self.start_of(i); self.scrub.set(self.playhead); self.load_props(); self.draw_timeline(); self.request_preview()
    def draw_timeline(self):
        cv=self.timeline; cv.delete('all'); self.scale=max(16,min(90,(max(cv.winfo_width(),800)-70)/max(self.p.duration,10))); x0=55; length=max(cv.winfo_width(),x0+self.p.duration*self.scale+50); cv.configure(scrollregion=(0,0,length,132)); step=1 if self.scale>=40 else 5
        for s in range(0,int(self.p.duration)+step,step):
            x=x0+s*self.scale; cv.create_line(x,19,x,125,fill='#29263a'); cv.create_text(x,9,text=f'{s}s',fill='#aaa3b8',font=('Segoe UI',8))
        cv.create_text(4,43,text='VIDEO',anchor='w',fill=ACC); cv.create_text(4,83,text='MUSIC',anchor='w',fill='#5ad2b1'); cv.create_text(4,111,text='VOICE',anchor='w',fill='#ffc179')
        for i,c in enumerate(self.p.clips):
            a=x0+self.start_of(i)*self.scale; b=a+c.duration*self.scale; cv.create_rectangle(a,23,max(a+2,b-2),64,fill='#704cb3' if i==self.selected else '#3d335a',outline=ACC if i==self.selected else '#54476f',tags=(f'clip{i}',));
            if b-a>35:cv.create_text(a+5,35,anchor='w',text=(Path(c.path).stem[:max(1,int((b-a-8)/7))]),fill=FG,tags=(f'clip{i}',)); cv.create_text(a+5,52,anchor='w',text=f'{c.duration:.1f}s',fill='#d4c6ff',tags=(f'clip{i}',))
        for attr,y,col in [('music',71,'#235d53'),('voice',99,'#70522d')]:
            path=getattr(self.p,attr)
            if path and self.p.duration:
                end=x0+self.p.duration*self.scale; cv.create_rectangle(x0,y,end,y+23,fill=col,outline=''); cv.create_text(x0+5,y+11,text=Path(path).name,anchor='w',fill=FG)
        x=x0+self.playhead*self.scale; cv.create_line(x,15,x,128,fill='#ff7188',width=2)
        self.time.config(text=f'{self.playhead:06.1f} с / {self.p.duration:06.1f} с')
    def timeline_click(self,e):
        x=self.timeline.canvasx(e.x); t=max(0,min(self.p.duration,(x-55)/self.scale)); i,_=self.locate(t)
        self.drag=(i,x) if 23<=e.y<=64 and i is not None else None
        self.playhead=t; self.scrub.set(t)
        if i is not None:self.selected=i; self.load_props()
        self.draw_timeline(); self.request_preview()
    def timeline_release(self,e):
        if not self.drag or self.busy:return
        i,x=self.drag; self.drag=None; dest=self.timeline.canvasx(e.x)
        if abs(x-dest)<15:return
        j,_=self.locate(max(0,(dest-55)/self.scale))
        if j is not None and j!=i:self.snapshot(); self.p.clips.insert(j,self.p.clips.pop(i)); self.select(j)
    def scrub_event(self,val):
        self.playhead=float(val); i,_=self.locate(self.playhead)
        if i!=self.selected:self.selected=i; self.load_props()
        self.draw_timeline(); self.request_preview()
    def request_preview(self):
        self.preview_id+=1; tag=self.preview_id; i,t=self.locate(self.playhead)
        if i is None:self.screen.config(image='',text='Добавь видео и выбери фрагмент'); self.photo=None; return
        self.preview_pending=(tag,copy.copy(self.p.clips[i]),t,self.p.format)
        if not self.preview_active:self.after(90,self.start_preview)
    def start_preview(self):
        if self.preview_active or not self.preview_pending:return
        tag,c,t,fmt=self.preview_pending; self.preview_pending=None; self.preview_active=True
        def job():
            try:self.events.put(('frame',tag,preview(c,t,fmt)))
            except Exception as e:vlog.failure('render','Frame preview',e);self.events.put(('frame_error',tag,str(e)))
        threading.Thread(target=job,daemon=True).start()
    def move(self,delta):
        i=self.selected
        if self.busy or i is None or not 0<=i+delta<len(self.p.clips):return
        self.snapshot(); self.p.clips[i],self.p.clips[i+delta]=self.p.clips[i+delta],self.p.clips[i]; self.select(i+delta)
    @vlog.track('app','split')
    def split(self):
        i,t=self.locate(self.playhead)
        if self.busy or i is None:return
        c=self.p.clips[i]
        if not c.start+.1<t<c.end-.1:mb.showinfo('Разрезать','Поставь курсор внутри фрагмента.'); return
        self.snapshot(); a=copy.copy(c); b=copy.copy(c); a.end=t; b.start=t; self.p.clips[i:i+1]=[a,b]; self.selected=i+1; self.refresh()
    @vlog.track('app','duplicate')
    def duplicate(self):
        if self.busy or self.selected is None:return
        self.snapshot(); i=self.selected; self.p.clips.insert(i+1,copy.copy(self.p.clips[i])); self.selected=i+1; self.playhead=self.start_of(i+1); self.refresh()
    @vlog.track('app','delete')
    def delete(self):
        if self.busy or self.selected is None:return
        self.snapshot(); self.p.clips.pop(self.selected); self.selected=None; self.refresh()
    @vlog.track('media','choose_audio')
    def choose_audio(self,attr):
        path=fd.askopenfilename(filetypes=AUDIO)
        if path:self.snapshot(); setattr(self.p,attr,path); self.refresh()
    @vlog.track('media','clear_audio')
    def clear_audio(self,attr):self.snapshot(); setattr(self.p,attr,''); self.refresh()
    def worker(self,func):
        if self.busy:return
        self.ai_task_status='';self.busy=True; self.progress['value']=0; self.status.config(text='Обработка…')
        def job():
            try:self.events.put(('done',func()))
            except Exception as e:vlog.failure('render','Background editor task',e);self.events.put(('error',str(e)))
        threading.Thread(target=job,daemon=True).start()
    def report(self,pct,text):vlog.event('render','Progress %.1f%%',pct);self.events.put(('progress',pct,text))
    @vlog.track('api','ai_dialog')
    def ai_dialog(self):
        if self.busy:return
        w=tk.Toplevel(self); w.title('VORTEX AI / CONNECTION HUB'); w.geometry('720x650'); w.minsize(630,590); w.configure(bg=BG); w.transient(self);w.grab_set()
        f=ttk.Frame(w,padding=15); f.pack(fill='both',expand=True)
        tk.Label(f,text='◈ AI DIRECTOR / CONNECTION HUB',bg=PANEL,fg=ACC2,font=('Segoe UI',16,'bold')).pack(anchor='w',pady=(0,8))
        provider=tk.StringVar(value=self.ai_provider); model=tk.StringVar(value=self.ai_models[self.ai_provider]); key=tk.StringVar(value=self.ai_keys[self.ai_provider]); frames=tk.BooleanVar(value=False); show=tk.BooleanVar(value=False)
        verified=None; pending=False; last_provider=self.ai_provider
        status=tk.StringVar(value='● Не проверено')
        ttk.Label(f,text='Провайдер').pack(anchor='w'); combo=ttk.Combobox(f,textvariable=provider,values=list(ai_director.DEFAULT_MODELS),state='readonly'); combo.pack(fill='x')
        ttk.Label(f,text='Модель').pack(anchor='w',pady=(7,0)); model_entry=ttk.Entry(f,textvariable=model);model_entry.pack(fill='x')
        ttk.Label(f,text='API-ключ (только в оперативной памяти)').pack(anchor='w',pady=(7,0))
        kr=ttk.Frame(f);kr.pack(fill='x');entry=ttk.Entry(kr,textvariable=key,show='•');entry.pack(side='left',fill='x',expand=True)
        def paste_key():
            if provider.get() in ('Ollama','ChatGPT') or pending:return
            try: value=w.clipboard_get().strip()
            except tk.TclError: status.set('● В буфере нет текста');return
            if not value or any(ch.isspace() for ch in value) or len(value)>2048:
                status.set('● Скопируй только API-ключ');return
            key.set(value);entry.focus_set()
        paste=ttk.Button(kr,text='Вставить ключ',command=paste_key);paste.pack(side='left',padx=5)
        ttk.Checkbutton(f,text='Показать ключ',variable=show,command=lambda:entry.configure(show='' if show.get() else '•')).pack(anchor='w',pady=3)
        def sync_state():
            entry.configure(state='disabled' if pending or provider.get() in ('Ollama','ChatGPT') else 'normal')
            paste.configure(state='disabled' if pending or provider.get() in ('Ollama','ChatGPT') else 'normal')
            combo.configure(state='disabled' if pending else 'readonly');model_entry.configure(state='disabled' if pending else 'normal')
            for btn in (test_button,start_button):btn.configure(state='disabled' if pending else 'normal')
        def changed(*_):
            nonlocal verified
            verified=None;status.set('● Не проверено — настройки изменились')
        def switch(_=None):
            nonlocal last_provider
            self.ai_keys[last_provider]=key.get().strip() if last_provider not in ('Ollama','ChatGPT') else ''
            self.ai_models[last_provider]=model.get().strip() or ai_director.DEFAULT_MODELS[last_provider]
            last_provider=provider.get();model.set(self.ai_models[last_provider]);key.set(self.ai_keys[last_provider]);sync_state();changed()
        combo.bind('<<ComboboxSelected>>',switch)
        for var in (provider,model,key):var.trace_add('write',changed)
        ttk.Label(f,text='Задание режиссёру').pack(anchor='w',pady=(8,0)); prompt=tk.Text(f,height=5,bg=PANEL2,fg=FG,insertbackground=FG,wrap='word');prompt.pack(fill='both',expand=True);prompt.insert('1.0','Сделай динамичный тизер VORTEX с русскими титрами и текстом диктора.')
        ttk.Checkbutton(f,text='Анализировать 3 кадра каждого видео (нужна vision-модель)',variable=frames).pack(anchor='w',pady=5)
        ttk.Label(f,text='Облачный API получает задание, названия, длительность и выбранные кадры. Бесплатный OpenRouter имеет лимиты. Платные модели и OpenAI могут списывать средства.',wraplength=650).pack(anchor='w',pady=4)
        tk.Label(f,textvariable=status,bg=PANEL2,fg=ACC2,wraplength=650,justify='left',padx=8,pady=8).pack(fill='x',pady=5)
        q=queue.Queue()
        def start(test=False):
            nonlocal pending
            if pending or self.busy:return
            prov=provider.get();mod=model.get().strip();secret=key.get().strip() if prov not in ('Ollama','ChatGPT') else '';instruction=prompt.get('1.0','end').strip();pics=frames.get();config=(prov,mod,secret)
            if not mod or (prov not in ('Ollama','ChatGPT') and (not secret or any(ch.isspace() for ch in secret))):status.set('● Укажи модель и корректный API-ключ');return
            if not test:
                paths=[self.media[i] for i in self.media_list.curselection()] or self.media[:]
                try:
                    target=float(self.target.get())
                    if not (3<=target<=300 and 1<=len(paths)<=8 and instruction):raise ValueError()
                except ValueError:status.set('● Импортируй 1–8 видео, введи задание и длительность 3–300 сек.');return
            if prov=='ChatGPT' and not mb.askyesno('ChatGPT','Использовать лимиты плана ChatGPT? Сначала подключи аккаунт в меню ChatGPT.',parent=w):return
            if prov=='OpenAI' or (prov=='OpenRouter' and mod!='openrouter/free' and not mod.endswith(':free')):
                if not mb.askyesno('Платный API','Запросы к этой модели могут стоить денег. Продолжить?',parent=w):return
            self.ai_provider=prov;self.ai_models[prov]=mod;self.ai_keys[prov]=secret
            pending=True;sync_state();status.set('● Проверяем реальный ответ модели…' if test or verified!=config else '● Запускаем AI Director…')
            already=verified==config
            def job():
                try:
                    if test or not already:ai_director.check_connection(*config)
                    q.put(('verified',config))
                    if not test:q.put(('plan',ai_director.plan(prov,mod,secret,instruction,paths,target,pics)))
                    else:q.put(('complete',None))
                except Exception as e:
                    vlog.failure('api','AI Director',e)
                    msg=str(e);q.put(('error',msg.replace(secret,'[скрыто]') if secret else msg))
            threading.Thread(target=job,daemon=True).start()
            def poll_local():
                nonlocal pending,verified
                try:
                    while True:
                        kind,value=q.get_nowait()
                        if kind=='verified':verified=value;status.set('● API подключён' if test else '● API подключён — анализируем видео…')
                        elif kind=='plan':pending=False;w.destroy();self.ai_review(value);return
                        elif kind=='complete':pending=False;sync_state();status.set('● API подключён — можно начинать работу');return
                        elif kind=='error':pending=False;sync_state();status.set('● Ошибка: '+value[:350]);return
                except queue.Empty:pass
                w.after(75,poll_local)
            w.after(75,poll_local)
        r=ttk.Frame(f);r.pack(fill='x',pady=8)
        test_button=ttk.Button(r,text='Проверить API',command=lambda:start(True));test_button.pack(side='left')
        start_button=ttk.Button(r,text='Проверить и начать работу',command=start,style='Accent.TButton');start_button.pack(side='right')
        w.protocol('WM_DELETE_WINDOW',lambda:None if pending else w.destroy())
        sync_state()
    def ai_review(self,value):
        clips,narration=value
        self.last_narration=narration
        w=tk.Toplevel(self); w.title('Монтажный план ИИ');w.geometry('730x550');w.configure(bg=BG);w.transient(self)
        f=ttk.Frame(w,padding=12);f.pack(fill='both',expand=True)
        t=tk.Text(f,bg='#302b40',fg=FG,wrap='word');t.pack(fill='both',expand=True)
        t.insert('end',f'Длительность: {sum(c.duration for c in clips):.1f} с\n\n')
        for i,c in enumerate(clips,1):t.insert('end',f'{i}. {Path(c.path).name} | {c.start:.2f}–{c.end:.2f} с | x{c.speed}\n{c.text}\n\n')
        t.insert('end','ТЕКСТ ДИКТОРА (без озвучки):\n'+narration);t.configure(state='disabled')
        def apply_plan(play_after=False):
            if self.busy:return
            if self.p.clips and not mb.askyesno('Монтаж','Заменить текущую шкалу? Можно отменить Ctrl+Z.',parent=w):return
            vlog.event('api','Plan accepted: %d clips',len(clips));self.snapshot();self.p.clips=clips;self.selected=0;self.playhead=0;self.refresh();w.destroy()
            if play_after:self.play()
        def save_text():
            path=fd.asksaveasfilename(parent=w,defaultextension='.txt',filetypes=[('Текст','*.txt')]);
            if path:Path(path).write_text(t.get('1.0','end'),encoding='utf-8')
        r=ttk.Frame(f);r.pack(fill='x',pady=8);ttk.Button(r,text='Сохранить план TXT',command=save_text).pack(side='left');ttk.Button(r,text='Применить к шкале',command=apply_plan,style='Accent.TButton').pack(side='right');ttk.Button(r,text='Применить и смотреть',command=lambda:apply_plan(True)).pack(side='right',padx=5)
    @vlog.track('render','auto')
    def auto(self):
        if self.busy:return
        if not self.media:mb.showinfo('Автомонтаж','Импортируй видео.');return
        try:target=max(3,min(300,float(self.target.get())))
        except ValueError:mb.showerror('Ошибка','Введи число секунд.');return
        paths=self.media[:]; template=self.template.get(); music=self.p.music; fmt=self.p.format
        self.worker(lambda:('project',auto_project(paths,template,music,target,fmt=fmt)))
    @vlog.track('render','batch')
    def batch(self):
        if self.busy:return
        if not self.media:mb.showinfo('Пакет','Импортируй видео.');return
        try:target=max(3,min(300,float(self.target.get())))
        except ValueError:mb.showerror('Ошибка','Введи число секунд.');return
        folder=fd.askdirectory();
        if not folder:return
        paths=self.media[:]; music=self.p.music; fmt=self.p.format
        def task():
            cache={}
            for i,template in enumerate(TEMPLATES):
                self.report(i*25,f'Ролик {i+1}/4: {template}'); p=auto_project(paths,template,music,target,i,fmt,cache); base=Path(folder)/f'vortex_{i+1:02d}'; p.save(str(base)+'.vortex.json'); export(p,str(base)+'.mp4',lambda pct,s:self.report(i*25+pct/4,f'{i+1}/4: {s}'))
            return ('message',f'Создано 4 MP4 и 4 проекта: {folder}')
        self.worker(task)
    def open_last_video(self):
        if self.busy:return
        if not self.last_video:
            path=fd.askopenfilename(filetypes=VIDEO)
            if not path:return
            self.last_video=path
        self.launch_video(self.last_video)
    def launch_video(self,path):
        try:player_control.launch(path,self.player_config);self.status.config(text='Видео открыто в плеере')
        except Exception as e:
            vlog.failure('render','Launch video player',e)
            mb.showerror('Плеер','Видео сохранено: '+str(path)+'\n\n'+str(e))
    @vlog.track('render','render')
    def render(self):
        if self.busy:return
        if not self.p.clips:mb.showinfo('Экспорт','Добавь видео.');return
        path=fd.asksaveasfilename(defaultextension='.mp4',filetypes=[('MP4','*.mp4')])
        if path:
            p=copy.deepcopy(self.p)
            self.worker(lambda:('exported',str(export(p,path,self.report))))
    @vlog.track('render','play')
    def play(self):
        if self.busy:return
        if not self.p.clips:
            mb.showinfo('Предпросмотр','Добавь видео или примени монтажный план.');return
        p=copy.deepcopy(self.p)
        def task():
            path=Path(tempfile.mkdtemp(prefix='vortex_preview_'))/'preview.mp4'
            export(p,path,self.report,True)
            return ('preview_video',str(path))
        self.worker(task)
    def poll(self):
        try:
            while True:
                event=self.events.get_nowait(); kind=event[0]
                if kind in ('frame','frame_error'):
                    self.preview_active=False
                    if event[1]==self.preview_id:
                        if kind=='frame':self.photo=tk.PhotoImage(data=base64.b64encode(event[2])); self.screen.config(image=self.photo,text='')
                        else:self.screen.config(image='',text='Нет кадра: '+event[2][-140:])
                    if self.preview_pending:self.start_preview()
                elif kind=='progress':self.progress['value']=event[1]; self.status.config(text=event[2])
                elif kind=='error':self.busy=False; self.status.config(text='Ошибка'); mb.showerror('Ошибка обработки',event[1])
                elif kind=='done':
                    self.busy=False; self.progress['value']=100; self.status.config(text='Готово'); typ,value=event[1];vlog.event('app','Background result: %s',typ)
                    if typ=='project':self.snapshot(); self.p=value; self.selected=0 if value.clips else None; self.playhead=0; self.refresh()
                    elif typ=='ai_plan':self.ai_review(value)
                    elif typ=='preview_video':self.last_video=value;self.launch_video(value)
                    elif typ=='exported':
                        self.last_video=value
                        if self.player_config['auto_export']:self.launch_video(value)
                        else:mb.showinfo('Экспорт','Видео сохранено: '+value)
                    else:mb.showinfo('Vortex Studio',value)
        except queue.Empty:pass
        self.after(50,self.poll)

if __name__=='__main__':
    try:
        mode,path=startup.choose_mode()
        if mode:
            app=Studio()
            if mode=='open':app.after(100,lambda:app.open(path))
            elif mode=='ai':app.after(100,lambda:ai_studio.open_workspace(app))
            elif mode=='connections':app.after(100,lambda:connection_center.open_center(app))
            elif mode=='creator':app.after(100,lambda:creator_center.open_center(app))
            elif mode=='mini':app.after(100,lambda:mini_studio.open_mini(app))
            elif mode=='chatgpt':app.after(100,lambda:chatgpt_center.open_center(app))
            elif mode=='plugins':app.after(100,lambda:app.workspace('Плагины'))
            app.mainloop()
    finally:
        vlog.event('app','Main loop ended')
