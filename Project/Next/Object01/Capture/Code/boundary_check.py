"""Controls and time-remapping checks. Test schedules never enter the estimator."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
import boundary
from boundary import digest,estimate,load


def fixture(fps=30,pause=.65,rise=4.,flat=.2,seed=1):
    up=.78+flat
    down=up+.30+pause+.30
    t=np.arange(0,down+.95,1/fps)
    ratio=np.clip(np.minimum((t-up)/.30,(down-t)/.30),0.,1.)
    p=np.column_stack([.5*ratio,-.25*ratio,rise*ratio])
    noise=np.random.default_rng(seed).normal(0.,.001,p.shape)
    w=p+[1,3,-2]
    w[:,1]+=np.clip(np.maximum(up-.20-t,t-down-.20),0.,.5)*28
    x=dict(t=t,p=p+noise,w=w,seen=np.ones(len(t),bool),
           near=(t>up-.50)&(t<down+.50),touch=(t>up-.25)&(t<down+.25),
           wrap=(t>up-.18)&(t<down+.18),coherent=(ratio>0)&(ratio<1))
    return x,(up,down)


def controls():
    completed=[]
    for fps in (24,30,60):
        for pause,initial in [(.13,.11),(.82,.53),(2.12,1.6)]:
            data,(up,down)=fixture(fps,pause,flat=initial)
            result=estimate(**data)
            assert result['status']=='candidate',result
            assert result['attach'] and result['detach'],result
            # Window localization, not zero-error interpolation between samples.
            assert abs(result['departure']['seconds'][1]-up)<=2/fps
            assert abs(result['return_to_support']['seconds'][1]-down)<=2/fps
            completed.append(f'{fps}fps dwell={pause}s start={initial}s')
    for height in [.3,.5]:
        data,truth=fixture(rise=height)
        result=estimate(**data)
        assert result['status']=='candidate',result
        completed.append(f'{height*10:g}mm transient')
    for case in ['pass','touch_only','slide','coincident_object','no_motion_vote','already_held',
                 'lost_before_release','short_occlusion_at_lift','long_gap','two_grasps',
                 'impulse','insufficient_height','noisy_support','moving_support']:
        x,(up,down)=fixture()
        t=x['t']
        if case=='pass':
            x['touch'][:]=False
            x['wrap'][:]=False
        elif case=='touch_only':
            x['wrap'][:]=False
        elif case=='slide':
            x['p'][:,2]=0.
        elif case=='coincident_object':
            x['w'][:]=0
        elif case=='no_motion_vote':
            x['coherent'][:]=False
        elif case=='already_held':
            for k in ('near','touch','wrap'):
                x[k][:]=True
        elif case=='lost_before_release':
            x['seen'][t>down-.1]=False
        elif case=='short_occlusion_at_lift':
            x['seen'][np.searchsorted(t,up)]=False
        elif case=='long_gap':
            x['seen'][(up-.11<t)&(t<up+.18)]=False
        elif case=='two_grasps':
            for k in ('near','touch','wrap'):
                x[k][(up+.41<t)&(t<up+.77)]=False
        elif case=='impulse':
            x['p'][:,2]=0.
            x['p'][np.searchsorted(t,up)+2,2]=2.
        elif case=='insufficient_height':
            x['p'][:,2]*=.02
        elif case=='noisy_support':
            x['p'][:,2]+=np.random.default_rng(0).normal(0,1,len(t))
        elif case=='moving_support':
            x['p'][:,2]+=t*5
        result=estimate(**x)
        assert result['status']=='uncertain' and result['attach'] is None and result['detach'] is None,(case,result)
        completed.append(case)
    d,_=fixture()
    d['t'][1]=d['t'][0]
    try:
        estimate(**d)
    except ValueError:
        completed.append('non_monotonic_clock')
    else:
        raise AssertionError('Non-monotonic sample times accepted')
    return completed


def remap(data,result):
    """Only use the interior of the estimated plateau for dwell changes."""
    if result['status']!='candidate':
        raise ValueError('Needs an already detected complete movement to run sensitivity checks')
    clock=data['t']
    peak=np.percentile(data['p'][:,2],95)
    still=abs(data['p'][:,2]-peak)<.10
    s,e=max(boundary.spans(still),key=lambda p:p[1]-p[0])
    i,j=clock[s],clock[e]
    if j-i<.2:
        raise ValueError('No sufficiently long stationary interval')
    tests=[]
    for hz in (24,30,60):
        for hold in (.42,1.,1.66):
            for shift in (0.,.37):
                original=[clock[0],i,j,clock[-1]]
                new=np.array([clock[0],i,i+hold*(j-i),clock[-1]+(hold-1)*(j-i)])+shift
                t=np.arange(0,new[-1]+.01,1/hz)
                physical=np.interp(t,new,original)
                x={'t':t}
                nearest=np.argmin(abs(clock[:,None]-physical[None,:]),axis=0)
                for k,v in data.items():
                    if k=='t':
                        continue
                    if v.ndim==2:
                        x[k]=np.stack([np.interp(physical,clock,col) for col in v.T],axis=1)
                    else:
                        x[k]=v[nearest]
                y=estimate(**x)
                report=dict(fps=hz,hold_scale=hold,extra_initial_s=shift,status=y['status'],
                            reason=y.get('reason'),both_windows=bool(y['attach'] and y['detach']))
                if y['status']=='candidate':
                    for k in ('departure','return_to_support'):
                        ref=clock[result[k]['frame']]
                        report[k+'_delta_ms']=round(1000*(physical[y[k]['frame']]-ref),4)
                tests.append(report)
    return tests


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--save',type=Path)
    a=p.parse_args()
    checks=controls()
    data=load(a.source)
    result=estimate(**data)
    tests=remap(data,result)
    obj=dict(command=sys.argv,check_sha256=digest(Path(__file__)),
             algorithm_sha256=digest(Path(boundary.__file__)),controls=checks,
             source_sha256=digest(a.source/'rays.npz'),remapped=tests,
             limit='Relative timing stability of the same waveform, not independent ground truth.')
    print('controls:',len(checks),'passed')
    print('retimed:',len(tests),'of which complete:',sum(x['status']=='candidate' for x in tests))
    for x in tests:
        print(x)
    if a.save:
        with a.save.open('x',encoding='utf-8') as f:
            json.dump(obj,f,indent=2,allow_nan=False)
