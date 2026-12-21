"""Private project only. Batch the stock UI02 asset importer, leaving each input in its own folder."""
from pathlib import Path
import os,runpy,json,unreal as u
here=Path(__file__).resolve().parents[1]
assert Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()==here/'Stage'
root=here.parents[3]
for path in json.loads(Path(os.environ['G01_BAKES']).read_text(encoding='utf8')):
    folder=Path(path).resolve()
    assert (here/'Runs') in folder.parents and (folder/'take.json').is_file()
    os.environ['FLOW_BAKE_DIR']=str(folder)
    runpy.run_path(str(root/'Tools/Desktop/UI02/ue_bake.py'),run_name='__main__')
print('G01_IMPORT_DONE')
