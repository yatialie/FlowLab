"""Create an isolated S4 build from the frozen S3Player3 source and assets. No animation is copied."""
import hashlib,shutil
from pathlib import Path
root=Path(__file__).resolve().parents[5]
base=root/'Results/Object01/UE'
old=base/'S3Player3'
out=base/'S4Player'
assert out.resolve()==out and out!=old
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def place(src):
    dest=out/src.relative_to(old)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.is_file() or sha(src)!=sha(dest):shutil.copy2(src,dest)
for rel in ('Source','Config','Content/Watch'):
    for f in (old/rel).rglob('*'):
        if f.is_file() and f.suffix in ('.cpp','.cs','.h','.ini','.uasset'):place(f)
place(old/'CupLab.uproject')
def transform(rel,changes):
    path=out/'Source/CupLab'/rel
    value=path.read_text('utf8')
    for a,b in changes:
        assert a in value,a
        value=value.replace(a,b)
    path.write_text(value,'utf8')
transform('Return.h',[('track[apex].Phase!=2||track[land].Phase!=2||track[0].Valid==0||',
    '''track[apex].Phase!=2||track[0].Valid==0||
       !(track[land].Phase==2||
         (track[land].Phase==3&&track[land-1].Phase==2&&track[land-1].Valid!=0&&
          track[land].Grip>.99&&track[land-1].Grip>.99&&
          FMath::Abs(track[land].Delta.GetLocation().Z-track[0].Delta.GetLocation().Z)<.01))||''')])
transform('CupMode.cpp',[('S3','S4'),('Grip/S4','Grip/S4'),
    ('    if(!bReplay&&!Events())', '''    TArray<FString> rows;
    if(!FFileHelper::LoadFileToStringArray(rows,*(DataDir/TEXT("ownership.csv")))||rows.Num()!=Motion.Num()+1){
        BootError(TEXT("Incomplete ownership evidence"));return;
    }
    for(int i=0;i<Motion.Num();i++){
        TArray<FString> row;rows[i+1].ParseIntoArray(row,TEXT(","),false);
        if(row.Num()<4||FCString::Atoi(*row[0])!=i||
            (row[2]!=TEXT("0")&&row[2]!=TEXT("1"))||((row[2]==TEXT("1"))!=(Motion[i].Phase==2))){
            BootError(TEXT("Ownership mismatch"));return;
        }
    }
    if(!bReplay&&!Events())''')])
print(out)

