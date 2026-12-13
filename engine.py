"""Local FFmpeg-based editing engine. No network or API keys required."""
from __future__ import annotations
import array, json, math, os, re, shutil, subprocess, sys, tempfile, textwrap
from pathlib import Path
from dataclasses import dataclass, field, asdict
import time
import vortex_logs as vlog

FORMATS = {'Shorts 9:16': (1080,1920), 'YouTube 16:9': (1920,1080), 'Квадрат 1:1': (1080,1080)}
TEMPLATES = {
    'POV / Мем': ['POV: ты собрал реактор на сервере', 'Началась война', 'А ты уже на соседнем острове'],
    'Кинематографичный тизер': ['МИР НЕ ПРОЩАЕТ ОШИБОК', 'Каждое решение имеет последствия', 'VORTEX • СКОРО'],
    'Выживание / Хоррор': ['Ты думал, что ночь безопасна?', 'Последний бинт. Последний шанс.', 'Выживи, если сможешь.'],
    'Механики сервера': ['Реалистичное выживание', 'Снаряжение и физика', 'События меняют мир'],
}

def executable(name):
    if hit := shutil.which(name): return hit
    root=Path(__file__).resolve().parent
    paths=[root/'bin'/f'{name}.exe',root/'bin'/name,Path('C:/ffmpeg/bin')/f'{name}.exe']
    if os.name=='nt':
        base=Path(os.environ.get('LOCALAPPDATA',''))/'Microsoft/WinGet/Packages'
        paths += list(base.glob(f'*FFmpeg*/*/bin/{name}.exe'))
        paths += list(base.glob(f'*FFmpeg*/bin/{name}.exe'))
        paths += [Path(os.environ.get('LOCALAPPDATA',''))/'Microsoft/WinGet/Links'/f'{name}.exe']
    for p in paths:
        if p.is_file(): return str(p)
    raise RuntimeError(f'{name} не найден. Запусти INSTALL.bat или установи FFmpeg.')

def run(cmd, cwd=None):
    args=[str(x) for x in cmd]
    started=time.monotonic()
    tool=Path(args[0]).name
    vlog.event('render','%s started',tool)
    proc=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    vlog.event('render','%s exit=%d elapsed=%.2fs',tool,proc.returncode,time.monotonic()-started,level=40 if proc.returncode else 20)
    if proc.returncode:
        detail=proc.stderr.decode('utf-8','replace')[-3500:]
        vlog.event('render','FFmpeg diagnostic: %s',detail,level=40)
        raise RuntimeError(detail)
    return proc.stdout

def probe(path):
    data=json.loads(run([executable('ffprobe'),'-v','error','-show_format','-show_streams','-of','json',path]))
    streams=data.get('streams',[])
    v=next((x for x in streams if x.get('codec_type')=='video' and not x.get('disposition',{}).get('attached_pic')),None)
    a=next((x for x in streams if x.get('codec_type')=='audio'),None)
    duration=float((v or a or {}).get('duration') or data['format'].get('duration') or 0)
    return {'duration':duration,'video':bool(v),'audio':bool(a)}

@dataclass
class Clip:
    path: str
    start: float=0
    end: float=1
    text: str=''
    position: str='Верх'
    fit: str='Заполнить'
    speed: float=1
    volume: float=1
    color: str='Белый'
    zoom: float=1
    fade: bool=False
    keyframes: list[dict]=field(default_factory=list)
    effect: str="None"
    @property
    def duration(self): return (self.end-self.start)/self.speed

@dataclass
class Project:
    clips: list[Clip]=field(default_factory=list)
    format: str='Shorts 9:16'
    music: str=''
    voice: str=''
    music_volume: float=.25
    voice_volume: float=1
    @property
    def duration(self): return sum(c.duration for c in self.clips)
    def save(self,path): Path(path).write_text(json.dumps(asdict(self),ensure_ascii=False,indent=2),encoding='utf-8')
    @classmethod
    def load(cls,path):
        data=json.loads(Path(path).read_text(encoding='utf-8')); data['clips']=[Clip(**c) for c in data['clips']]; return cls(**data)

def font_path():
    candidates=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/name for name in ['arialbd.ttf','segoeuib.ttf','arial.ttf']]
    candidates += [Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),Path('/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf'),Path('/System/Library/Fonts/Supplemental/Arial Bold.ttf')]
    for p in candidates:
        if p.is_file(): return p
    raise RuntimeError('Не найден шрифт Arial / DejaVu Sans. Установи шрифт с кириллицей.')

EFFECTS = {'None':'', 'Cyberpunk':'eq=contrast=1.18:saturation=1.45:gamma=0.93,colorbalance=rs=.06:bs=.12:bh=.08', 'Noir':'hue=s=0,eq=contrast=1.25', 'Horror':'eq=brightness=-.08:contrast=1.28:saturation=.65,vignette', 'Warm':'colorbalance=rs=.1:bs=-.08,eq=saturation=1.12', 'Sharp':'unsharp=5:5:0.8:5:5:0.0'}

def animation_expr(clip, at=None):
    points={0.0:1.0}
    for k in clip.keyframes:
        t,z=float(k['time']),float(k['zoom'])
        if math.isfinite(t) and math.isfinite(z) and 0<=t<=clip.duration and 1<=z<=2: points[t]=z
    a=sorted(points.items()); var='on/30'
    if at is not None:
        for (t,z),(u,v) in zip(a,a[1:]):
            if at<=u: return str(z+(v-z)*max(0,min(1,(at-t)/(u-t))))
        return str(a[-1][1])
    expr=str(a[-1][1])
    for (t,z),(u,v) in reversed(list(zip(a,a[1:]))):
        expr=f'if(lt({var},{u}),{z}+({v-z})*({var}-{t})/{u-t},{expr})'
    return expr

def prepare_filter(clip,w,h,work,fade=True,animation_at=None):
    zoom=max(1,min(clip.zoom,2)); zw=int(w*zoom)//2*2; zh=int(h*zoom)//2*2
    if clip.fit=='Вписать':
        vf=f'scale={zw}:{zh}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={zw}:{zh}:(ow-iw)/2:(oh-ih)/2:black'
    else:
        vf=f'scale={zw}:{zh}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={zw}:{zh}'
    vf+=f',crop={w}:{h},setsar=1'
    if clip.speed!=1: vf+=f',setpts=PTS/{clip.speed}'
    vf+=',fps=30'
    if clip.keyframes:
        z=animation_expr(clip,animation_at); vf+=f",scale={w*2}:{h*2},zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps=30"
    if effect:=EFFECTS.get(clip.effect): vf+=','+effect
    if clip.fade and fade:
        d=min(.3,clip.duration/3); vf+=f',fade=t=in:st=0:d={d:.4f},fade=t=out:st={max(0,clip.duration-d):.4f}:d={d:.4f}'
    if clip.text.strip():
        shutil.copyfile(font_path(),work/'font.ttf')
        size=max(16,round(w*(.057 if h>w else .042)))
        width=max(12,int(w*.88/(size*.61)))
        lines=[]
        for line in clip.text.splitlines(): lines.extend(textwrap.wrap(line,width=width,break_long_words=True) or [''])
        (work/'caption.txt').write_text('\n'.join(lines),encoding='utf-8')
        y={'Верх':'h*0.12','Центр':'(h-th)/2','Низ':'h*0.77-th'}.get(clip.position,'h*0.12')
        color={'Белый':'white','Жёлтый':'yellow','Красный':'0xff6666','Фиолетовый':'0xc4a2ff'}.get(clip.color,'white')
        vf+=f",drawtext=fontfile=font.ttf:textfile=caption.txt:expansion=none:fontsize={size}:fontcolor={color}:borderw={max(1,size//16)}:bordercolor=black:shadowx=2:shadowy=2:line_spacing={max(2,size//5)}:x=(w-tw)/2:y={y}"
    return vf+',format=yuv420p'

def preview(clip,source_time,fmt):
    w,h=FORMATS[fmt]; ratio=min(400/w,440/h); w=int(w*ratio)//2*2; h=int(h*ratio)//2*2
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp); vf=prepare_filter(clip,w,h,work,False,max(0,(source_time-clip.start)/clip.speed))
        t=max(clip.start,min(source_time,clip.end-.05))
        return run([executable('ffmpeg'),'-v','error','-threads','2','-ss',f'{t:.4f}','-i',clip.path,'-vf',vf,'-frames:v','1','-threads','1','-f','image2pipe','-vcodec','png','-'],work)

@vlog.track('render','Export MP4')
def export(project,out,progress=lambda *_:None, draft=False):
    vlog.event('render','Export format=%s clips=%d duration=%.2fs draft=%s',project.format,len(project.clips),project.duration,draft)
    if not project.clips: raise ValueError('Добавь видео на шкалу.')
    out=Path(out).resolve(); out.parent.mkdir(parents=True,exist_ok=True)
    if out in [Path(c.path).resolve() for c in project.clips] or any(p and out==Path(p).resolve() for p in (project.music,project.voice)):
        raise ValueError('Нельзя перезаписать исходный файл.')
    ff=executable('ffmpeg'); w,h=FORMATS[project.format]
    if draft: w//=2; h//=2
    with tempfile.TemporaryDirectory(prefix='vortex_edit_') as tmp:
        work=Path(tmp); parts=[]
        for i,c in enumerate(project.clips):
            info=probe(c.path)
            if not info['video'] or not(0<=c.start<c.end<=info['duration']+.08) or not(.5<=c.speed<=2) or c.duration<.08:
                raise ValueError(f'Некорректные границы фрагмента {i+1}: {c.path}')
            vlog.event('render','Encoding clip %d/%d duration=%.2fs',i+1,len(project.clips),c.duration)
            progress(i/(len(project.clips)+1)*100,f'Монтаж {i+1}/{len(project.clips)}')
            vf=prepare_filter(c,w,h,work)
            part=f'part{i:04d}.mp4'; parts.append(part)
            args=[ff,'-v','error','-y','-filter_threads','2','-ss',str(c.start),'-t',str(c.end-c.start),'-i',c.path]
            if not info['audio']: args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
            args+=['-map','0:v:0','-map','0:a:0' if info['audio'] else '1:a:0','-vf',vf,'-af',f'atempo={c.speed},volume={c.volume},apad','-t',f'{c.duration:.5f}','-c:v','libx264','-preset','ultrafast' if draft else 'veryfast','-crf','26' if draft else '19','-threads','4','-c:a','aac','-ar','48000','-ac','2','-b:a','192k',part]
            run(args,work)
        (work/'concat.txt').write_text('\n'.join(f"file '{p}'" for p in parts),encoding='utf-8')
        progress(90,'Сведение звука и экспорт')
        args=[ff,'-v','error','-y','-f','concat','-safe','0','-i','concat.txt']; filters=['[0:a]aresample=48000[a0]']; labels=['[a0]']; n=1
        for path,volume,loop in [(project.music,project.music_volume,True),(project.voice,project.voice_volume,False)]:
            if not path: continue
            if not probe(path)['audio']: raise ValueError(f'Нет аудио: {path}')
            if loop: args+=['-stream_loop','-1']
            args+=['-i',path]; filters.append(f'[{n}:a]aresample=48000,volume={volume},apad[a{n}]'); labels.append(f'[a{n}]'); n+=1
        args+=['-map','0:v:0','-c:v','copy']
        if n>1:
            filters.append(''.join(labels)+f'amix=inputs={n}:duration=first:normalize=0,alimiter=limit=0.95[aout]')
            args+=['-filter_complex',';'.join(filters),'-map','[aout]','-c:a','aac','-b:a','192k']
        else: args+=['-map','0:a:0','-c:a','copy']
        staged=work/'result.mp4'
        args+=['-movflags','+faststart',str(staged)]
        run(args,work); shutil.copyfile(staged,out)
    vlog.event('render','MP4 written: %d bytes',out.stat().st_size)
    progress(100,'Готово'); return out

@vlog.track('render','Scene detection')
def detect_scenes(path,threshold=.32):
    ff=executable('ffmpeg')
    p=subprocess.run([ff,'-hide_banner','-nostats','-i',path,'-an','-vf',f"scale=320:-2,select='gt(scene,{threshold})',showinfo",'-f','null','-'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if p.returncode:
        vlog.event('render','Scene detection exit=%d diagnostic=%s',p.returncode,p.stderr.decode('utf-8','replace')[-1500:],level=40)
        raise RuntimeError(p.stderr.decode('utf-8','replace')[-1500:])
    return [float(x) for x in re.findall(r'pts_time:([0-9.]+)',p.stderr.decode('utf-8','replace'))]

def audio_pulses(path,limit=60):
    raw=run([executable('ffmpeg'),'-v','error','-i',path,'-t',str(limit),'-vn','-ac','1','-ar','8000','-f','s16le','-'])
    data=array.array('h'); data.frombytes(raw)
    if sys.byteorder!='little': data.byteswap()
    hop=400; energy=[math.sqrt(sum(v*v for v in data[i:i+hop])/hop) for i in range(0,len(data)-hop,hop)]
    flux=[max(0,energy[i]-energy[i-1]) for i in range(1,len(energy))]; peaks=[]
    for i in range(3,len(flux)-3):
        avg=sum(flux[max(0,i-12):i+1])/min(13,i+1)
        t=(i+1)*.05
        if flux[i]>max(25,avg*1.6) and flux[i]==max(flux[i-3:i+4]) and (not peaks or t-peaks[-1]>.22): peaks.append(t)
    return peaks

@vlog.track('render','Automatic editing')
def auto_project(paths,template,music='',target=20,offset=0,fmt='Shorts 9:16',cached=None):
    if not paths: raise ValueError('Добавь исходные видео.')
    p=Project(format=fmt,music=music); texts=TEMPLATES[template]; segments=[]
    for path in paths:
        if cached is not None and path in cached: dur,scenes=cached[path]
        else:
            info=probe(path)
            if not info['video']: continue
            dur=info['duration']; scenes=detect_scenes(path)
            if cached is not None: cached[path]=(dur,scenes)
        bounds=[0]+[t for t in scenes if .1<t<dur-.1]+[dur]
        for a,b in zip(bounds,bounds[1:]):
            if b-a<.4: continue
            while b-a>4.5: segments.append((path,a,a+3.5)); a+=3.5
            if b-a>=.4: segments.append((path,a,b))
    if not segments: raise ValueError('Нет подходящих сцен.')
    pulses=audio_pulses(music,target+1) if music else []
    segments=segments[offset%len(segments):]+segments[:offset%len(segments)]
    for path,a,b in segments:
        remaining=target-p.duration
        if remaining<.4: break
        ideal=min(b-a,remaining,3.8)
        possible=[t-p.duration for t in pulses if 1.0<=t-p.duration<=ideal and t-p.duration>=ideal-.8]
        length=max(possible) if possible else ideal
        text=texts[min(2,int(p.duration/max(target,1)*3))]
        p.clips.append(Clip(path,a,a+length,text,position='Верх',fade=template=='Кинематографичный тизер',color='Фиолетовый' if template=='Выживание / Хоррор' else 'Белый'))
    return p
