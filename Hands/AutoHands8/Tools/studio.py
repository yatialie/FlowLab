"""Native Windows launcher. Each input gets its own run and all inference is local."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import subprocess as sp,threading,queue,ctypes,os,time,re,sys,json
ROOT=Path(__file__).resolve().parents[1]
PY=ROOT.parents[1]/'FlowHMR/runtime/python.exe'
EXE=ROOT/'Player/Windows/NightShift.exe'
HOME=ROOT/'UserRuns'
bg='#0f171e';panel='#19242e';fore='#edf5f7';gray='#a7b8c6';teal='#81e4ca';amber='#f4c18c'
def command(video,quality,fov,blend,movie,profile='game'):
 a=[str(PY),'-u',str(ROOT/'Tools/pipeline.py'),video,'--quality',quality,'--profile',profile]
 if fov:a+=['--fov',fov]
 if not blend:a+=['--no-blender']
 if not movie:a+=['--no-video']
 return a
class Studio:
 def __init__(self,root,source=''):
  self.win=root;root.title('AutoHands 8.1   /   第一人称手部动捕');root.configure(bg=bg)
  scaling=min(float(root.tk.call('tk','scaling')),max(1.,(root.winfo_screenheight()-134)/420.),max(1.,(root.winfo_screenwidth()-50)/485.))
  root.tk.call('tk','scaling',scaling)
  root.minsize(690,540)
  HOME.mkdir(exist_ok=True)
  self.video=tk.StringVar(value=source);self.quality=tk.StringVar(value='full');self.profile=tk.StringVar(value='game')
  self.fov=tk.StringVar();self.blend=tk.BooleanVar(value=True);self.render=tk.BooleanVar(value=True)
  self.status=tk.StringVar(value='选择一段实录或游戏录像');self.hint=tk.StringVar(value='自动估计镜头。游戏模式校准手型并检查重复轨迹。遮挡推算单独标记。')
  self.result=None;self.active=False;self.proc=None;self.job=None;self.queue=queue.Queue()
  self.timeText=tk.StringVar(value='');self.logpath=None
  def label(host,msg,pt=11,col=fore,bold=False):
   a={'text':msg} if isinstance(msg,str) else {'textvariable':msg}
   return tk.Label(host,**a,font=('Microsoft YaHei UI',pt,'bold' if bold else 'normal'),bg=host.cget('bg'),fg=col,anchor='w',justify='left')
  def block(host,color=panel):
   p=tk.Frame(host,bg=color);p.pack(fill='x',padx=28,pady=6);return p
  def button(host,text,func,fill='#263c49',fg=fore):
   return tk.Button(host,text=text,command=func,font=('Microsoft YaHei UI',10,'bold'),relief='flat',bd=0,padx=14,pady=9,bg=fill,activebackground='#488072',activeforeground=fore,fg=fg,disabledforeground='#718790',cursor='hand2')
  header=block(root,bg);label(header,'AutoHands 8.1',20,teal,True).pack(side='left',pady=(15,8))
  label(header,'   第一人称手部动捕',13,fore).pack(side='left',pady=(22,8))
  button(header,'查看测试片',self.examples).pack(side='right',pady=(14,8))
  box=block(root);label(box,'输入视频',11,fore,True).pack(fill='x',padx=18,pady=(14,7))
  row=tk.Frame(box,bg=panel);row.pack(fill='x',padx=18,pady=(0,15))
  button(row,'选择文件',self.pick).pack(side='right',padx=(10,0))
  tk.Entry(row,textvariable=self.video,bd=0,relief='flat',font=('Microsoft YaHei UI',11),fg=fore,insertbackground=fore,bg=bg).pack(side='left',fill='x',expand=True,ipady=9)
  opts=block(root)
  row=tk.Frame(opts,bg=panel);row.pack(fill='x',padx=18,pady=(11,6))
  label(row,'动作来源',11,fore,True).pack(side='left',padx=(0,20))
  for text,value in [('普通第一人称游戏','game'),('真人实录','real')]:
   tk.Radiobutton(row,text=text,value=value,variable=self.profile,**self.fmt()).pack(side='left',padx=(0,10))
  row=tk.Frame(opts,bg=panel);row.pack(fill='x',padx=18,pady=4)
  label(row,'双向识别',11,fore,True).pack(side='left',padx=(0,20))
  for text,value in [('精度优先  FAH-L','full'),('轻量  FAH-S','fast')]:
   tk.Radiobutton(row,text=text,value=value,variable=self.quality,**self.fmt()).pack(side='left',padx=(0,10))
  row=tk.Frame(opts,bg=panel);row.pack(fill='x',padx=18,pady=5)
  label(row,'水平视角',11,fore,True).pack(side='left',padx=(0,20))
  tk.Entry(row,textvariable=self.fov,width=7,bg=bg,fg=fore,relief='flat',insertbackground=fore,font=('Consolas',11)).pack(side='left',ipady=5)
  label(row,'  °    留空自动估算，已知镜头参数时可填写',10,gray).pack(side='left')
  row=tk.Frame(opts,bg=panel);row.pack(fill='x',padx=18,pady=(7,13))
  label(row,'附加输出',11,fore,True).pack(side='left',padx=(0,20))
  for text,v in [('Blender 和 FBX',self.blend),('录制 UE 和同步对比',self.render)]:
   tk.Checkbutton(row,text=text,variable=v,**self.fmt()).pack(side='left',padx=(0,15))
  status=block(root)
  head=tk.Frame(status,bg=panel);head.pack(fill='x',padx=18,pady=(12,6))
  label(head,self.timeText,10,gray).pack(side='right')
  label(head,self.status,11,teal,True).pack(fill='x')
  sty=ttk.Style(root);sty.theme_use('clam')
  sty.configure('TProgressbar',troughcolor=bg,background=teal,bordercolor=bg,darkcolor=teal,lightcolor=teal)
  self.bar=ttk.Progressbar(status,mode='determinate',maximum=100);self.bar.pack(fill='x',padx=18,pady=6)
  self.info=label(status,self.hint,10,gray);self.info.configure(wraplength=638);self.info.pack(fill='x',padx=18,pady=(4,14))
  ctl=block(root,bg)
  self.launch=button(ctl,'开始自动识别',self.start,teal,bg);self.launch.pack(side='left',pady=5)
  self.cancel=button(ctl,'停止',self.stop);self.cancel.pack(side='left',padx=10);self.cancel['state']='disabled'
  self.openbtn=button(ctl,'输出目录',self.files);self.openbtn.pack(side='right')
  self.playbtn=button(ctl,'UE 播放',self.play);self.playbtn.pack(side='right',padx=10)
  self.reviewbtn=button(ctl,'同步审片',self.review);self.reviewbtn.pack(side='right')
  line=block(root,bg);label(line,'每次生成独立文件夹。保留原始跟踪和复查记录，不改动输入视频。',10,gray).pack(fill='x')
  self.recent();root.update_idletasks()
  wid=min(root.winfo_screenwidth()-20,max(760,root.winfo_reqwidth()+52))
  height=min(root.winfo_screenheight()-82,max(580,root.winfo_reqheight()+27))
  root.geometry(f'{wid}x{height}');root.minsize(wid,height)
  root.protocol('WM_DELETE_WINDOW',self.close);root.after(150,self.poll)
 def fmt(self):
  return dict(bg=panel,fg=fore,activebackground=panel,activeforeground=teal,selectcolor=bg,highlightthickness=0,font=('Microsoft YaHei UI',10),cursor='hand2')
 def recent(self):
  files=sorted(HOME.glob('*/Export/说明.md'),key=lambda p:p.stat().st_mtime)
  if files:self.result=files[-1].parent
 def pick(self):
  file=filedialog.askopenfilename(title='选择动捕视频',filetypes=[('视频','*.mp4 *.mov *.avi *.mkv *.webm *.m4v'),('所有文件','*.*')])
  if file:self.video.set(file);self.status.set('已选择 '+Path(file).name[:32])
 def files(self):os.startfile(str(self.result or HOME))
 def play(self):
  if not EXE.exists():return messagebox.showerror('找不到播放器',str(EXE))
  a=[str(EXE),'-windowed','-ResX=1920','-ResY=1080','-Info','-LoopReel','-NoSplash','-NoScreenMessages']
  if self.result and (self.result/'Performance.ahp').exists():a.append('-Take='+str(self.result/'Performance.ahp'))
  sp.Popen(a,cwd=EXE.parent)
 def examples(self):
  menu=ROOT/'Gallery.txt'
  if menu.exists():
   index=Path(menu.read_text(encoding='utf8').strip())
   if index.is_file():return os.startfile(str(index))
  messagebox.showinfo('样片不可用','请核对交付目录内的 Review.html 与 Clips 文件夹。')
 def review(self):
  if self.result:
   file=self.result/'Review.html'
   if file.exists():return os.startfile(str(file))
   return messagebox.showinfo('本次没有录制','可直接选择 UE 播放或在下一次勾选录制。')
  loc=ROOT/'Gallery.txt'
  if loc.exists() and Path(loc.read_text(encoding='utf8').strip()).exists():os.startfile(loc.read_text(encoding='utf8').strip())
  else:messagebox.showinfo('没有可用审片','请先运行带录制的识别任务。')
 def start(self):
  if self.active:return
  path=Path(self.video.get().strip().strip('"'))
  if not path.is_file():return self.pick()
  f=self.fov.get().strip()
  try:
   if f and not 10<=float(f)<=155:raise ValueError
  except ValueError:return messagebox.showwarning('视角','请输入 10 至 155 之间的角度，或留空。')
  cmd=command(str(path.resolve()),self.quality.get(),f,self.blend.get(),self.render.get(),self.profile.get())
  self.begin=time.time();self.active=True;self.canceled=False;self.stage=0;self.level=0;self.launch['state']='disabled';self.cancel['state']='normal';self.playbtn['state']='disabled'
  self.status.set('准备本地环境');self.hint.set('模型在本机运行，请保持足够的磁盘空间。');self.bar['value']=0
  self.logpath=HOME/('run-'+time.strftime('%Y%m%d-%H%M%S')+'.log')
  threading.Thread(target=self.worker,args=(cmd,),daemon=True).start()
 def worker(self,cmd):
  try:
   with self.logpath.open('w',encoding='utf8') as out:
    p=sp.Popen(cmd,stdout=sp.PIPE,stderr=sp.STDOUT,stdin=sp.DEVNULL,text=True,encoding='utf8',errors='replace',cwd=ROOT,creationflags=sp.CREATE_NO_WINDOW,env={**os.environ,'PYTHONUTF8':'1','AUTO_DEVICE':'cpu','OMP_NUM_THREADS':'4','OPENBLAS_NUM_THREADS':'1'})
    self.proc=p
    for line in iter(p.stdout.readline,''):
     out.write(line);out.flush();self.queue.put(line.strip())
    code=p.wait()
    self.proc=None
    self.queue.put(('end',code))
  except Exception as e:self.queue.put(('end',str(e)))
 def stop(self):
  p=self.proc
  if not p or p.poll() is not None:return
  self.canceled=True
  # Terminate only the process tree this GUI just started on explicit user request.
  sp.run(['taskkill.exe','/PID',str(p.pid),'/T','/F'],creationflags=sp.CREATE_NO_WINDOW,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
 def close(self):
  if self.active:
   if not messagebox.askyesno('还有任务在运行','停止本次识别并退出吗？'):return
   self.stop()
  self.win.destroy()
 def poll(self):
  while not self.queue.empty():
   line=self.queue.get()
   if isinstance(line,tuple):
    self.active=False;self.launch['state']='normal';self.playbtn['state']='normal';self.cancel['state']='disabled'
    if self.canceled:self.status.set('已停止');self.hint.set('输入文件保持不变。')
    elif line[1]!=0:self.status.set('未完成，详见运行日志');self.hint.set(str(self.logpath))
    else:self.status.set('已完成');self.hint.set(str(self.result))
    continue
   if line.startswith('@@ '):
    _,x,msg=line.split(' ',2);self.stage=float(x);self.level=100*self.stage;self.status.set(msg)
   elif line.startswith('OUTPUT_DIR '):self.result=Path(line[11:])
   elif line.startswith('INPUT '):self.hint.set('直接导出独立播放器动作文件及逐帧跟踪数据。')
   elif line.startswith('>> '):
    for key,hint in [('continuity.py','分析前后帧和遮挡证据'),('reconstruct.py','估计手型和每根指骨的长度'),('sleeve.py','识别袖口与前臂方向'),('solve.py','按人体关节约束重定向'),('separate.py','检查手指和两手的网格交叠'),('subcheck.py','验证帧与帧之间的姿势'),('quality.py','生成复查标记和动作文件')]:
     if key in line:self.hint.set(hint)
   elif line.startswith('ENCODE '):self.hint.set('合成原片与实机同步画面')
   else:
    m=re.match(r'^(read|viewport|verify frame) (\d+) / (\d+)',line)
    if m:
     n=int(m[2]);total=int(m[3]);duration={'read':24.,'viewport':12.,'verify frame':6.}[m[1]]
     self.level=min(99.,100*self.stage+(.8 if self.stage==.59 else duration)*n/total);self.hint.set(f'当前阶段已处理 {n:,} / {total:,} 帧')
   self.bar['value']=self.level
  if self.active:
   t=int(time.time()-self.begin);self.timeText.set(f'第 {t//60:02d} 分 {t%60:02d} 秒')
  self.win.after(160,self.poll)
if __name__=='__main__':
 try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
 except Exception:pass
 w=tk.Tk()
 if '--smoke' in sys.argv or '--trial' in sys.argv:w.withdraw()
 ui=Studio(w,sys.argv[1] if len(sys.argv)>1 and '--smoke' not in sys.argv else '')
 if '--smoke' in sys.argv:
  w.update_idletasks();print('Widget size',w.winfo_reqwidth(),w.winfo_reqheight(),'engine',EXE.exists(),'python',PY.exists(),ui.quality.get(),ui.profile.get());w.destroy()
 elif '--trial' in sys.argv:
  ui.video.set(sys.argv[-1]);ui.start()
  def check():
   if ui.active:w.after(500,check);return
   print(ui.status.get(),ui.hint.get(),ui.timeText.get(),flush=True);w.destroy()
  w.after(300,check);w.mainloop()
 else:
  if len(sys.argv)>1 and Path(sys.argv[1]).is_file():w.after(700,ui.start)
  w.mainloop()