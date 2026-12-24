using System;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Forms;
using System.Drawing;
using System.Threading;
using System.Linq;
using Microsoft.Win32;
[assembly: AssemblyTitle("FlowLab Setup")]
[assembly: AssemblyVersion("2026.12.24.2")]
class Setup:Form {
 const string VersionName="2026.12.24.2", AppName="FlowLab 动捕";
 static string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"FlowLabWin");
 static string cache=Path.Combine(root,"Cache");
 static string Target {get{return Path.Combine(root,"app-"+VersionName);}}
 static string Launcher {get{return Path.Combine(Target,"FlowLab.exe");}}
 static bool test;
 static readonly System.Collections.Generic.HashSet<string> installed=new System.Collections.Generic.HashSet<string>(StringComparer.OrdinalIgnoreCase);
 static Stream Resource(string n){return Assembly.GetExecutingAssembly().GetManifestResourceStream(n);}
 static string Q(string s){return "\""+s+"\"";}
 static int Run(string path,string args,string dir){
    var info=new ProcessStartInfo(path,args){WorkingDirectory=dir,CreateNoWindow=true,UseShellExecute=false};
    using(var p=Process.Start(info)){p.WaitForExit();return p.ExitCode;}
 }
 static bool Valid(string path,long length,string hash){
    if(!File.Exists(path)||new FileInfo(path).Length!=length)return false;
    using(var sha=SHA256.Create())using(var data=File.OpenRead(path))
       return BitConverter.ToString(sha.ComputeHash(data)).Replace("-","").ToLowerInvariant()==hash;
 }
 static void Unpack(Stream src,string dest){
   string prefix=Path.GetFullPath(dest).TrimEnd('\\')+"\\";
   using(var zip=new ZipArchive(src,ZipArchiveMode.Read)){
    foreach(var e in zip.Entries){
      if(e.FullName.Contains(":"))throw new InvalidDataException();
      string file=Path.GetFullPath(Path.Combine(prefix,e.FullName));
      if(!file.StartsWith(prefix,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
      if(e.Name.Length==0)continue;
      Directory.CreateDirectory(Path.GetDirectoryName(file));
      e.ExtractToFile(file,true);
      installed.Add(file.Substring(Target.Length+1));
    }
   }
 }
 static void Shortcut(Environment.SpecialFolder folder,bool remove){
   string path=Path.Combine(Environment.GetFolderPath(folder),AppName+".lnk");
   dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
   dynamic link=shell.CreateShortcut(path);
   if(remove){
    if(File.Exists(path)&&String.Equals((string)link.TargetPath,Launcher,StringComparison.OrdinalIgnoreCase))File.Delete(path);
   }else{
    if(File.Exists(path)&&!((string)link.TargetPath).StartsWith(root+"\\",StringComparison.OrdinalIgnoreCase))return;
    link.TargetPath=Launcher;link.WorkingDirectory=Target;link.Description=AppName;link.Save();
   }
 }
 const string RegPath=@"Software\Microsoft\Windows\CurrentVersion\Uninstall\FlowLabWin"+VersionName;
 static void Register(){
   Shortcut(Environment.SpecialFolder.Programs,false);
   Shortcut(Environment.SpecialFolder.DesktopDirectory,false);
   using(var key=Registry.CurrentUser.CreateSubKey(RegPath)){
     key.SetValue("DisplayName",AppName+" "+VersionName);key.SetValue("DisplayVersion",VersionName);
     key.SetValue("DisplayIcon",Launcher);key.SetValue("Publisher","FlowLab");
     key.SetValue("InstallLocation",Target);key.SetValue("UninstallString",Q(Path.Combine(Target,"Setup.exe"))+" /remove");
   }
 }
 static void Remove(){
   if(!String.Equals(Application.StartupPath,Target,StringComparison.OrdinalIgnoreCase))return;
   if(MessageBox.Show("请先关闭 FlowLab。仅卸载此版程序。用户结果和下载缓存保留于\n"+root,AppName,MessageBoxButtons.OKCancel)!=DialogResult.OK)return;
   int fail=0;
   foreach(string rel in File.ReadAllLines(Path.Combine(Target,"installed.txt"))){
     string file=Path.GetFullPath(Path.Combine(Target,rel));
     if(!file.StartsWith(Target+"\\",StringComparison.OrdinalIgnoreCase))continue;
     try{if(File.Exists(file))File.Delete(file);}catch{fail++;}
   }
   if(fail>0){MessageBox.Show("有文件仍在使用，关闭应用后重试。");return;}
   Shortcut(Environment.SpecialFolder.DesktopDirectory,true);
   Shortcut(Environment.SpecialFolder.Programs,true);
   Registry.CurrentUser.DeleteSubKeyTree(RegPath,false);
   File.Delete(Path.Combine(Target,"installed.txt"));
   MessageBox.Show("卸载完成。缓存、卸载器和用户数据保留于\n"+root);
 }
 static bool WebView(){
   foreach(var hive in new[]{Registry.LocalMachine,Registry.CurrentUser})
    foreach(var name in new[]{@"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients",@"SOFTWARE\Microsoft\EdgeUpdate\Clients"})
     using(var sub=hive.OpenSubKey(name))if(sub!=null)foreach(var id in sub.GetSubKeyNames())
      using(var item=sub.OpenSubKey(id))if(item!=null&&Convert.ToString(item.GetValue("name")).ToLowerInvariant().Contains("webview")&&!String.IsNullOrEmpty(Convert.ToString(item.GetValue("pv"))))return true;
   return false;
 }
 static void Install(Action<int,string> report){
   if(!File.Exists(Path.Combine(Environment.SystemDirectory,"curl.exe")))throw new Exception("需要 Windows 10 1803 以上版本自带的 curl.exe。");
   if(!Environment.Is64BitOperatingSystem)throw new Exception("需要 Windows x64");
   if(File.Exists(Launcher)&&File.Exists(Path.Combine(Target,"installed.txt"))){if(!test)Register();return;}
   Directory.CreateDirectory(cache);
   if(new DriveInfo(Path.GetPathRoot(root)).AvailableFreeSpace<3300000000L)throw new Exception("需要至少 3.3 GB 可用空间");
   var rows=new StreamReader(Resource("downloads")).ReadToEnd().Split(new[]{'\n'},StringSplitOptions.RemoveEmptyEntries).Select(x=>x.Trim().Split('|')).ToArray();
   long done=0;
   foreach(var f in rows){
     string file=Path.Combine(cache,f[0]);long size=long.Parse(f[1]);
     report((int)(done/10000000),"校验 "+f[0]);
     if(!Valid(file,size,f[2])){
       string part=file+".part",curl=Path.Combine(Environment.SystemDirectory,"curl.exe");
       var psi=new ProcessStartInfo(curl,"-fsSL --proto =https --proto-redir =https --retry 3 --connect-timeout 30 --speed-time 120 --speed-limit 64 --output "+Q(part)+" "+Q(f[3])){CreateNoWindow=true,UseShellExecute=false,WorkingDirectory=cache};
       using(var child=Process.Start(psi)){
        while(!child.WaitForExit(450)){
          long now=File.Exists(part)?new FileInfo(part).Length:0;
          report((int)((done+Math.Min(size,now))/10000000),"下载 "+f[0]+"    "+((done+Math.Min(size,now))/1000000)+" / 760 MB");
        }
        if(child.ExitCode!=0)throw new Exception("下载失败，请检查网络后重试。已校验文件会复用。\n"+new Uri(f[3]).Host+"  错误 "+child.ExitCode);
       }
       if(!Valid(part,size,f[2]))throw new Exception("文件校验失败，未运行该文件。\n"+f[0]);
       if(File.Exists(file))File.Replace(part,file,null);else File.Move(part,file);
     }
     done+=size;
   }
   if(File.Exists(Path.Combine(Target,"installed.txt")))throw new Exception("安装目录不完整，请先卸载旧版。");
   Directory.CreateDirectory(Target);
   report(77,"正在解压独立运行环境…");
   foreach(var f in rows){
     string path=Path.Combine(cache,f[0]);
     if(f[0].EndsWith(".task")){Directory.CreateDirectory(Path.Combine(Target,"Quick"));File.Copy(path,Path.Combine(Target,"Quick",f[0]),true);installed.Add(Path.Combine("Quick",f[0]));}
     else using(var input=File.OpenRead(path))Unpack(input,f[0].EndsWith(".whl")?Path.Combine(Target,"Quick"):Target);
   }
   report(90,"安装 FlowLab 工作台…");
   using(var input=Resource("payload"))Unpack(input,Target);
   string req=Path.Combine(Target,@"FlowHMR\runtime\prerequisites");
   bool needVC=!File.Exists(Path.Combine(Environment.SystemDirectory,"msvcp140.dll"))||!File.Exists(Path.Combine(Environment.SystemDirectory,"vcruntime140_1.dll"));
   if(test)Console.WriteLine("WebView2="+WebView()+", VC missing="+needVC);
   if(!test&&needVC){
      int code=Run(Path.Combine(req,"vc_redist.x64.exe"),"/install /passive /norestart",req);
      if(code!=0&&code!=3010&&code!=1638)throw new Exception("VC++ 安装失败 "+code);
   }
   if(!test&&!WebView()){
      report(93,"安装 Microsoft WebView2…");
      if(Run(Path.Combine(req,"MicrosoftEdgeWebView2RuntimeInstallerX64.exe"),"/silent /install",req)!=0&&!WebView())throw new Exception("WebView2 安装失败，请检查系统权限。");
   }
   report(95,"验证 CPU 推理与桌面组件…");
   if(Run(Path.Combine(Target,@"FlowHMR\runtime\python.exe"),"-I -B Tools\\Desktop\\UI08\\worker.py --check",Target)!=0)
     throw new Exception("环境自检失败。请检查系统版本和 VC++ 运行库。");
   File.Copy(Application.ExecutablePath,Path.Combine(Target,"Setup.exe"),true);
   File.WriteAllLines(Path.Combine(Target,"installed.txt"),installed);
   if(!test)Register();
   report(100,"安装完成");
 }
 bool busy;
 Setup(){
   Text=AppName+"  ·  "+VersionName;Font=new Font("Microsoft YaHei UI",10);
   ClientSize=new Size(610,340);FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;
   StartPosition=FormStartPosition.CenterScreen;BackColor=Color.FromArgb(19,29,42);ForeColor=Color.White;
   var title=new Label(){Text="FlowLab    /    视频动捕",Font=new Font(Font.FontFamily,20,FontStyle.Bold)};
   title.SetBounds(30,23,545,46);
   var desc=new Label(){Text="Windows x64   ·   "+VersionName+"\n首次联网获取约 760 MB 运行库与模型，需约 3.3 GB 可用空间。\n基础动捕在本机运行，高级功能另需授权资源。\n安装到 "+Target};
   desc.SetBounds(33,81,550,108);desc.ForeColor=Color.FromArgb(195,213,232);
   var progress=new ProgressBar();var status=new Label();var start=new Button();
   progress.SetBounds(33,200,538,9);status.SetBounds(33,220,548,44);status.Text="安装后可从桌面或开始菜单打开。";
   start.SetBounds(399,271,173,43);start.Text="下载并安装";start.FlatStyle=FlatStyle.Flat;start.BackColor=Color.FromArgb(75,222,187);start.ForeColor=Color.FromArgb(13,33,42);
   var notices=new LinkLabel(){Text="查看许可与下载来源",LinkColor=Color.LightSkyBlue};
   notices.SetBounds(33,280,240,31);notices.LinkClicked+=(s,e)=>Process.Start("https://github.com/yatialie/FlowLab/blob/desktop-v2026.12.24.2/Tools/Package/README.md");
   Controls.AddRange(new Control[]{title,desc,status,progress,start,notices});FormClosing+=(s,e)=>e.Cancel=busy;
   start.Click+=(s,e)=>{
    start.Enabled=false;busy=true;
    var installer=new Thread(()=>{
     string error=null;
     try{Install((n,t)=>Invoke((Action)(()=>{progress.Value=n;status.Text=t;})));}catch(Exception exc){error=exc.Message;}
     Invoke((Action)(()=>{busy=false;start.Enabled=true;
       if(error!=null){MessageBox.Show(this,error,"FlowLab");start.Text="重试安装";return;}
       Process.Start(Launcher);Close();
     }));
    }){IsBackground=true};installer.SetApartmentState(ApartmentState.STA);installer.Start();
   };
 }
 [STAThread] static int Main(string[] args){
   Application.EnableVisualStyles();
   if(args.Length==1&&args[0]=="/remove"){Remove();return 0;}
   if(args.Length==3&&args[0]=="--verify-install"){
     test=true;root=Path.GetFullPath(args[1]);cache=Path.GetFullPath(args[2]);
     if(Directory.Exists(root))return 2;
     try{Install((n,t)=>Console.WriteLine(n+" "+t));return 0;}catch(Exception e){Console.Error.WriteLine(e);return 1;}
   }
   using(var m=new Mutex(false,@"Local\FlowLabSetup"+VersionName)){
     if(!m.WaitOne(0)){MessageBox.Show("安装程序正在运行。");return 1;}
     Application.Run(new Setup());
   }
   return 0;
 }
}
