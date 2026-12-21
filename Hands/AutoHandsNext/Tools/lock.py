"""Record the files which generate the joint predictions before reading hold-out labels."""
from record import sha
from stages import R
import json,datetime
predictors=['camera','lens','epipolar','detect','efficient','observe','passes','fusion','joints','guard','skeleton','reconstruct','fit_model','training_input','control']
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def files():
 a=[R/'Tools'/(k+'.py') for k in predictors]+[R/'Models/sequence.npz',R/'Assets/anatomic.npy']
 return {str(k.relative_to(R)):sha(k) for k in a}
def check():
 p=R/'Check/reconstruction_lock.json'
 if not p.is_file():
  p.write_text(json.dumps(dict(stage=now(),files=files(),regression=['Zip','Desk','Domino','Braid'],blind=['Blocks','Dishes','Cloth','Chopsticks','Board'],game=['Arcade','Lab'],controlled='Blindfold'),indent=2))
 expected=json.loads(p.read_text())
 assert files()==expected['files']
 print('LOCKED',expected['stage'],len(expected['files']))
if __name__=='__main__':check()