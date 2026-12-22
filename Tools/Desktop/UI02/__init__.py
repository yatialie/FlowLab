"""One-click animation jobs for both tabs of the existing FlowHMR desktop."""
import os
import re
import subprocess
import threading
import time
from pathlib import Path
from uuid import uuid4
from flask import request, jsonify, send_file, abort
from UI01.jobs import PYTHON, CHILD_ENV, NO_WINDOW, options, load, local, validate_source
from .stream import LAB, EDITOR, PROJECT, ROOT, save

HERE=Path(__file__).resolve().parent
HOME=LAB/'Results/UI02'
MMR_HOME=LAB/'Results/UI03'
ID=re.compile('[0-9a-f]{32}')


def directory(key,*,new_mmr=False):
    if not ID.fullmatch(key):
        raise FileNotFoundError
    root=MMR_HOME if new_mmr or (MMR_HOME/key/'task.json').is_file() else HOME
    if (root/key).resolve().parent!=root.resolve():raise FileNotFoundError
    return root/key


def locations(task):
    mode='Hands' if task['mode']=='hands' else 'Body'
    stem=mode+'_'+task['id'][:12]
    base='/Game/FlowLab/'+mode+'/'+stem+'/'
    return base+'A_'+stem,base+'L_'+stem


class Bridge:
    def __init__(self,hand_jobs):
        self.ordinary=hand_jobs
        self.lock=threading.Lock()
        self.active=None
        self.proc=None

    def get(self,key):
        folder=directory(key)
        with self.lock:
            if self.active and self.active['id']==key:
                return self.active.copy()
        data=load(folder/'task.json')
        if data.get('id')!=key:raise FileNotFoundError
        if data['status'] in ('running','stopping'):
            data.update(status='interrupted',message='上次处理已中断')
        return data

    def history(self):
        rows=[]
        for root in (HOME,MMR_HOME):
            if not root.is_dir():continue
            for p in root.iterdir():
                if ID.fullmatch(p.name):
                    try:rows.append(self.get(p.name))
                    except (FileNotFoundError,ValueError,KeyError):continue
        return sorted(rows,key=lambda i:i['created'],reverse=True)

    def start(self,form,file,secondary=None):
        from UI06.inputs import configure
        mode=form.get('mode')
        if mode not in ('hands','body'):
            raise ValueError('请导入原始视频文件。')
        config=options(form) if mode=='hands' else {'route':form.get('route','MMR')}
        previous=None
        if file and file.filename:
            name=Path(file.filename).name
        elif config.get('preset')=='lidar' and form.get('reuse'):
            previous=self.ordinary.get(form['reuse'])
            if (previous.old or not previous.done or previous.data.get('preset')!='lidar'
                    or not local(previous.source,previous.folder)):
                raise ValueError('无法读取历史 LiDAR 记录，请重新导入 ZIP。')
            name=previous.data['name']
        else:
            raise ValueError('请选择原始视频或手机数据包。')
        ext=Path(name).suffix.lower()
        validate_source(config.get('preset'),ext)
        add_secondary=configure(config,form,secondary,previous)
        if mode=='body' and config['route'] not in ('MMR','UE'):raise ValueError('未知的重定向方式。')
        config.update(movie=False)
        with self.lock:
            if self.active or self.ordinary.active:
                raise ValueError('请等待本窗口的上一个任务完成。')
            key=uuid4().hex
            folder=directory(key,new_mmr=config.get('route')=='MMR')
            folder.mkdir(parents=True)
            dest=folder/('input'+ext)
            if previous:
                import shutil
                shutil.copyfile(previous.source,dest)
                if (not secondary and bool(previous.data.get('paired'))==bool(config.get('paired'))
                        and all(previous.data.get(item)==config[item] for item in ('quality','hand','stabilize'))):
                    config['solvedHand']=previous.key
            else:
                file.save(dest)
            if not dest.stat().st_size:
                dest.unlink();folder.rmdir()
                raise ValueError('视频是空文件。')
            if add_secondary:
                try:
                    add_secondary(folder)
                except Exception:
                    (folder/('secondary'+config['auxExt'])).unlink(missing_ok=True)
                    dest.unlink()
                    folder.rmdir()
                    raise
            data=dict(config,id=key,name=name,mode=mode,ext=ext,review=form.get('review','1')=='1',
                      status='running',message='正在准备原始视频',progress=1,created=time.time())
            save(folder/'task.json',data)
            self.active=data
            threading.Thread(target=self.run,args=(folder,data),daemon=True).start()
            return key

    def run(self,folder,data):
        out=folder/'Manny'
        rc=-1
        failure='转换未完成，请查看 run.log'
        try:
            with (folder/'run.log').open('w',encoding='utf-8') as log:
                with self.lock:
                    if data['status']=='stopping':return
                    p=self.proc=subprocess.Popen([str(PYTHON),'-B','-u',str(HERE/'pipeline.py'),str(folder)],
                         cwd=LAB,env=CHILD_ENV,creationflags=NO_WINDOW,stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace')
                with p.stdout:
                    for line in p.stdout:
                        log.write(line);log.flush()
                        if line.startswith('UE_STEP '):
                            _,pct,note=line.strip().split(' ',2)
                            with self.lock:
                                if data['status']=='running':
                                    data.update(progress=max(data['progress'],int(pct)),message=note)
                        elif line.startswith('UE_FAILED '):
                            failure=line[10:].strip()[:220]
                rc=p.wait()
        except OSError as exc:
            failure=str(exc)
        finally:
            with self.lock:
                self.proc=None
                assets=load(out/'assets.json')
                expected,level=locations(data)
                if assets.get('asset')==expected and assets.get('level')==level:
                    data.update({k:assets[k] for k in ('asset','level','frames','bones','reachClamped','fbx')})
                done=load(out/'complete.json')
                if data['status']=='stopping':
                    data.update(status='cancelled',message='已停止')
                elif rc==0 and done.get('asset')==expected:
                    data.update(status='done',message='UE 动画已生成',progress=100,fps=done['fps'],
                                video=bool(done['review']),elapsed=round(done['totalSeconds'],1))
                    if data.get('paired') and not done.get('pair',{}).get('enabled'):
                        data.update(pairFallback=True,message='UE 已生成 · 仅用主机。'+done.get('pair',{}).get('reason',''))
                else:
                    data.update(status='failed',message=failure)
                self.active=None
                save(folder/'task.json',data)

    def stop(self,key):
        with self.lock:
            if not self.active or self.active['id']!=key or self.active['status']!='running':
                raise ValueError('任务已结束，请刷新。')
            p=self.proc
            if p and p.poll() is None:
                r=subprocess.run(['taskkill.exe','/PID',str(p.pid),'/T','/F'],capture_output=True,creationflags=NO_WINDOW)
                if r.returncode:raise ValueError('进程已退出或无法停止，请刷新。')
            self.active.update(status='stopping',message='正在停止')


def attach(app,api,hand_jobs):
    bridge=Bridge(hand_jobs)
    @app.before_request
    def bridge_guard():
        if bridge.active and request.method=='POST' and request.path in ('/hands/jobs','/api/runtime/select','/api/upload'):
            return jsonify(error='请先等待 UE 转换结束。'),409

    @api.get('/ue/static/<item>')
    def bridge_static(item):
        if item not in ('bridge.js','bridge.css'):abort(404)
        return send_file(HERE/item,conditional=False,mimetype='text/javascript' if item.endswith('.js') else 'text/css')

    @api.get('/ue/jobs')
    def bridge_list():
        return jsonify(bridge.history())

    @api.get('/ue/jobs/<key>')
    def bridge_get(key):
        return jsonify(bridge.get(key))

    @api.post('/ue/jobs')
    def bridge_create():
        return jsonify(id=bridge.start(request.form,request.files.get('video'),request.files.get('secondary'))),202

    @api.post('/ue/jobs/<key>/stop')
    def bridge_stop(key):
        bridge.stop(key)
        return jsonify(ok=True)

    @api.get('/ue/jobs/<key>/file/<what>')
    def bridge_media(key,what):
        d=bridge.get(key)
        folder=directory(key)/'Manny'
        if what=='fbx' and d.get('asset'):
            name=locations(d)[0].split('/')[-1]+'.fbx'
        elif what=='video' and d.get('video'):
            name='Compare.mp4'
        else:abort(404)
        if not local(folder/name,directory(key)):abort(404)
        return send_file(folder/name,as_attachment=what=='fbx',conditional=True,download_name=name)

    @api.post('/ue/jobs/<key>/open/<what>')
    def bridge_open(key,what):
        d=bridge.get(key)
        folder=directory(key)
        asset,level=locations(d)
        if what=='folder':
            os.startfile(folder/'Manny' if d.get('status')=='done' else folder)
        elif d.get('asset')==asset and what=='play':
            if not local(ROOT/'Content'/(asset[6:]+'.uasset'),ROOT/'Content'):
                raise FileNotFoundError
            run=[str(EDITOR),str(PROJECT),level,'-NoSplash','-NoLiveCoding','-nop4','-NoPythonPipInstall']
            run+=['-game','-windowed','-ResX=1600','-ResY=900','-NoScreenMessages']
            subprocess.Popen(run,cwd=ROOT,env=CHILD_ENV)
        else:abort(404)
        return jsonify(ok=True)
