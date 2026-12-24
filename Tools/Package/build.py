"""Compile the Windows online installer from the reviewed source allowlist only."""
from pathlib import Path
import os,subprocess as sp,zipfile,hashlib,sys
here=Path(__file__).resolve().parent
root=here.parents[1]
dst=root/"Results/Package01"/sys.argv[1]
dst.mkdir(exist_ok=False,parents=True)
compiler=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"

def build(src,dest,*flags):
    sp.run([str(compiler),"/nologo","/codepage:65001","/platform:x64","/optimize+","/target:winexe",
            "/r:System.Windows.Forms.dll","/r:System.Drawing.dll","/r:System.IO.Compression.dll",
            "/r:System.IO.Compression.FileSystem.dll","/r:Microsoft.CSharp.dll",
            "/out:"+str(dst/dest),*flags,str(here/src)],check=True)

build("Launch.cs","FlowLab.exe")
files=["LICENSE","THIRD_PARTY_NOTICES.md","Tools/LaunchFlowLab.py","FlowHMR/LICENSE","FlowHMR/THIRD_PARTY_NOTICES.md"]
files+=["FlowHMR/tools/windows/"+s for s in ("desktop.py","start-web.ps1","stop-web.ps1")]
files+=["Tools/Desktop/sitecustomize.py"]
for i in range(1,9):
    for p in sorted((root/f"Tools/Desktop/UI{i:02d}").iterdir()):
        if p.is_file() and p.suffix in (".py",".js",".css",".html") and not p.name.startswith("check"):
            files.append(p.relative_to(root).as_posix())
with zipfile.ZipFile(dst/"overlay.zip","w",zipfile.ZIP_DEFLATED) as z:
    for key in files:
        f=root/key
        assert f.resolve().is_relative_to(root) and f.stat().st_size<2**20
        f.read_text(encoding="utf-8-sig")
        z.write(f,key)
    z.write(dst/"FlowLab.exe","FlowLab.exe")
    z.write(here/"downloads.txt","Tools/Package/downloads.txt")
    if (here/"README.md").exists():
        z.write(here/"README.md","Tools/Package/README.md")
name="FlowLab-Setup-2026.12.24.2-x64.exe"
build("Setup.cs",name,"/resource:"+str(here/"downloads.txt")+",downloads","/resource:"+str(dst/"overlay.zip")+",payload")
sha=hashlib.sha256((dst/name).read_bytes()).hexdigest()
(dst/"SHA256SUMS.txt").write_text(sha+"  "+name+"\n",encoding="ascii")
print("installer",name,(dst/name).stat().st_size,sha)
