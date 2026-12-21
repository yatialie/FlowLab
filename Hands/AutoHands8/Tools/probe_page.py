"""Publish the original 149-tip control fixture separately from the real gameplay comparisons."""
from reel8 import *
from viewer import case,write
def assemble():
 home=Q/'Occlusion';home.mkdir(exist_ok=True)
 folder=R/'Runs/Repeated/Export'
 for k in ('Benchmark-Compare.mp4','Benchmark-UE.mp4','Benchmark-sync.json'):
  if (R/'Check/SimMedia'/k).is_file():copy(R/'Check/SimMedia'/k,home/k)
  else:assert (home/k).is_file()
 for k in ('summary.json','tracking.csv','review.csv','finger_evidence.csv','Hands.npz','RigTargets.npz','Benchmark.ahp','UE-pose.bin','bridged.json','delivery-between.json','presence.json'):copy(folder/k,home/k)
 for q in ('Benchmark-viewport.json','Benchmark-luma.csv','Benchmark-proof.json'):copy(R/'Check/SimViewport'/q,home/q)
 item=case('Benchmark','受控遮挡 · 同一帧对照',home,home,home,'合成回测  /  30 fps','左侧为原有 UE 合成测试输入，右侧是本轮独立程序重建。按 B 切换同一动作有无遮挡的帧。第一遍和第二遍各 42 秒，含固定灰色分隔帧。')
 item['alternate']=1260
 item['notice']='这条是有已知骨骼的回测。按 B 切到另一遍的同一帧，I 跳到推算，K 查看关节。两段完整旧录像和新游戏的对比在主审片页。'
 write(home/'Review.html',[item])
if __name__=='__main__':assemble()