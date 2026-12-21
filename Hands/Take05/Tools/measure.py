from surface_lib import *
import sys,csv
from scipy.spatial.distance import pdist
def report(name):
 data=dict(np.load(D/(name+'.npz')))
 arms=data['P']
 if (D/(name+'diag.npz')).exists():
  n=np.load(D/(name+'diag.npz'))
  for i in [17,38,56,65,76,90,105,120,131,147,161,179]:
   h=n['loc'][i]
   print(i,'Rt',h[2,0,[0,4]].round(2).astype(float).tolist(),'RM',h[0,0,1:4].round(2).astype(float).tolist(),'LT',h[1,1,4].round(2).astype(float).tolist(),'wrz',arms[i,:,0,2].round(1))
 if (L/'Review'/(name+'-touch.csv')).exists():
  t=np.genfromtxt(L/'Review'/(name+'-touch.csv'),dtype=None,encoding='utf8',delimiter=',',names=True)
  for side,k,obj,x,y in [('L','T','pocket',25,70),('L','I','back',20,65),('R','T','card',41,66),('R','T','card',70,92),('R','I','card',70,92),('R','R','back',84,109),('R','P','back',84,109),('L','M','back',108,179),('L','R','back',108,179),('L','T','pocket',108,179),('R','I','card',122,179),('R','T','card',122,179)]:
   r=t[(t['hand']==side)&(t['object']==obj)&(t['finger']==k)&(t['frame']>=x)&(t['frame']<=y)]
   if len(r)<2:continue
   u=np.c_[r['u_mm'],r['v_mm']]
   print(side+k,obj,x,y,np.percentile(r['mm'],[0,50,95,100]).round(2),'center',np.round(np.median(u,0),2),'shift',round(pdist(u).max(),2),'high',r['frame'][r['mm'].argmax()],'index',r['vertex'][len(r)//2])
 for h in range(2):
  a=np.linalg.norm(np.diff(arms[:,h],axis=0,n=2),axis=-1).max(1)
  print('acc','RL'[h],a.max(),np.argsort(a)[-6:]+1)
if __name__=='__main__':report(sys.argv[1])