import bpy,sys,math
from pathlib import Path
args=sys.argv[sys.argv.index('--')+1:]
name=args[0]
folder=Path('C:/FlowLab/Official/Results')/name
bpy.ops.wm.open_mainfile(filepath=str(folder/(name+'.blend')))
s=bpy.context.scene
s.render.resolution_x=576;s.render.resolution_y=720
s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=93
s.display.render_aa='8'
s.display.shading.show_shadows=False
s.display.shading.show_cavity=False
s.display.shading.show_specular_highlight=True
s.display.shading.studio_light='paint.sl'
s.view_settings.view_transform='Standard'
s.camera.data.ortho_scale=max(s.camera.data.ortho_scale,2.45)
s.camera.location.x-=1.7;s.camera.rotation_euler[2]=0
if name=='Tennis':s.camera.data.ortho_scale=max(s.camera.data.ortho_scale,3.05)
directory=folder/'render';directory.mkdir(exist_ok=True)
for frame in (range(1,s.frame_end+1,1) if len(args)==1 else map(int,args[1:])):
 s.frame_set(frame)
 s.render.filepath=str(directory/f'{frame:04d}.jpg')
 bpy.ops.render.render(write_still=True)
