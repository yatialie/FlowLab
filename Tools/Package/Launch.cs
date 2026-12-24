using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
class Launch {
 [STAThread] static void Main(){
  try{
   string root=Application.StartupPath;
   var info=new ProcessStartInfo(Path.Combine(root,@"FlowHMR\runtime\pythonw.exe"),"-I -B Tools\\LaunchFlowLab.py"){
     UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=root
   };
   info.EnvironmentVariables["FLOWLAB_PUBLIC"]="1";
   info.EnvironmentVariables["PYTHONNOUSERSITE"]="1";
   info.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"]="1";
   info.EnvironmentVariables.Remove("PYTHONHOME");
   Process.Start(info);
  }catch(Exception e){MessageBox.Show(e.Message,"FlowLab");}
 }
}
