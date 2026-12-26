"""Opt-in desktop extension. Register a procedural fixed-proportion body only in the private FlowLab backend."""
import os,sys
from pathlib import Path
if os.environ.get("FLOWLAB_BODY")=="Lab52" and Path(sys.argv[0]).name.lower()=="app.py" and Path(sys.executable).resolve().parent == Path(__file__).resolve().parents[2]/"FlowHMR/runtime":
    home=Path(__file__).resolve().parents[2]/"FlowHMR"
    public=os.environ.get("FLOWLAB_PUBLIC")=="1" and (home.parent/"Quick/hand_landmarker.task").is_file()
    sys.path.insert(0,str(home))
    from flowhmr import model_files as mf
    if not public:
        mf.SMPLH_FILES['lab52']='lab52/Lab52.npz'
        mf.SMPLH_REFERENCE_ORDER=(*mf.SMPLH_REFERENCE_ORDER,'lab52')
    if os.environ.get("FLOWLAB_UI", "1") != "0":
        # The desktop keeps the selected FBX in the library. Only its motion reader
        # uses a locally prepared binding, when one exists for these exact bytes.
        from flowhmr import character_files
        from UI05.bindings import MotionFiles
        character_files.CharacterFiles = MotionFiles
    import flask
    old=flask.Flask
    class LabApp(old):
        def __init__(self,*a,**kw):
            super().__init__(*a,**kw)
            # 01_FlowHMR only. Preserve the stock launcher, model setup and web assets.
            workflow = False
            if os.environ.get("FLOWLAB_UI", "1") != "0":
                from UI01 import install
                install(self)
                if public:
                    from UI08 import attach
                    attach(self)
                else:
                    # UI09 is optional. The CPU distribution and older checkouts
                    # may have neither the workflow package nor its browser host.
                    package = Path(__file__).with_name("UI09")
                    if os.environ.get("FLOWLAB_PUBLIC") != "1" and all(
                        (package / name).is_file() for name in
                        ("__init__.py", "host.js", "index.html", "board.js", "board.css", "player.js", "player.css")
                    ):
                        try:
                            from UI09 import install as install_workflow
                            install_workflow(self)
                        except Exception:
                            self.logger.exception("FlowLab UI09 unavailable, keeping the capture editors")
                        else:
                            workflow = True
            @self.after_request
            def label_body(response):
                if flask.request.path=='/' and response.status_code==200 and response.mimetype=='text/html':
                    response.direct_passthrough=False
                    html=response.get_data(as_text=True)
                    if workflow:
                        html=html.replace('</body>', '<script type="module" src="/workflow/host.js"></script>\n</body>', 1)
                    if mf.smplh_reference()=='lab52':
                        html=html.replace('class="logo">FlowHMR<','class="logo" title="本地固定比例试验人形，无 MANO 精修">FlowHMR · Lab52<')
                    response.set_data(html.replace('<option value="neutral"', '<option value="lab52">Lab52 · 本地测试人形</option><option value="neutral"'))
                    response.headers.pop("ETag",None)
                return response
    flask.Flask=LabApp
    print("FlowLab desktop body",mf.smplh_reference(),flush=True)

