using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

static class Setup {
    public static readonly string Target=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","WorkbenchPreview");
    [STAThread] static int Main(string[] args) {
        Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
        if(args.Length==2 && args[0]=="--extract-test") {
            try {Extract(Path.GetFullPath(args[1]));return 0;}catch {return 1;}
        }
        Application.Run(new InstallForm());return 0;
    }
    public static void Extract(string target) {
        Directory.CreateDirectory(target);
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("payload.zip"))
        using(var zip=new ZipArchive(stream,ZipArchiveMode.Read)) {
            foreach(var item in zip.Entries) {
                string path=Path.GetFullPath(Path.Combine(target,item.FullName));
                if(!path.StartsWith(Path.GetFullPath(target)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
                if(String.IsNullOrEmpty(item.Name)){Directory.CreateDirectory(path);continue;}
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                using(var source=item.Open())using(var destination=File.Create(path))source.CopyTo(destination);
            }
        }
    }
    public static void Register() {
        string launcher=Path.Combine(Target,"工作台.exe");
        string menu=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"工作台测试版"); Directory.CreateDirectory(menu);
        Shortcut(Path.Combine(menu,"工作台测试版.lnk"),launcher);
        Shortcut(Path.Combine(menu,"卸载工作台测试版.lnk"),Path.Combine(Target,"卸载.exe"));
        Shortcut(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"工作台测试版.lnk"),launcher);
        using(var key=Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\WorkbenchPreview")) {
            key.SetValue("DisplayName","工作台 · 中期测试版");key.SetValue("DisplayVersion","0.1.0-preview");
            key.SetValue("InstallLocation",Target);key.SetValue("DisplayIcon",launcher);
            key.SetValue("UninstallString","\""+Path.Combine(Target,"卸载.exe")+"\"");key.SetValue("NoModify",1);key.SetValue("NoRepair",1);
        }
    }
    static void Shortcut(string path,string target) {
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic shortcut=shell.CreateShortcut(path);shortcut.TargetPath=target;shortcut.WorkingDirectory=Target;shortcut.Save();
        System.Runtime.InteropServices.Marshal.FinalReleaseComObject(shortcut);System.Runtime.InteropServices.Marshal.FinalReleaseComObject(shell);
    }
}
sealed class InstallForm:Form {
    readonly Label status;readonly Button install; readonly ProgressBar progress;bool working,installed;
    public InstallForm() {
        Text="安装工作台测试版";Width=590;Height=330;Font=new Font("Microsoft YaHei UI",10);BackColor=Color.FromArgb(249,245,238);
        FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;
        Controls.Add(new Label {Text="工作台 · 中期测试版",Left=28,Top=24,Width=510,Height=40,Font=new Font(Font.FontFamily,19,FontStyle.Bold)});
        status=new Label {Text="包含运行环境，无需另装 Java / Node。\n新安装使用空白数据，AI 功能需配置自己的密钥。\n仅安装到当前 Windows 用户，不需要管理员权限。",Left=30,Top=85,Width=510,Height=95};Controls.Add(status);
        progress=new ProgressBar {Left=30,Top=192,Width=510,Height=18};Controls.Add(progress);
        install=new Button {Text="安装",Left=350,Top=230,Width=185,Height=40};Controls.Add(install);install.Click+=async(s,e)=>{
            if(installed) {Process.Start(new ProcessStartInfo(Path.Combine(Setup.Target,"工作台.exe")){UseShellExecute=true});Close();return;}
            bool created;
            using(var guard=new Mutex(true,@"Local\WorkbenchPreviewRunning",out created)) {
                if(!created){MessageBox.Show("请先退出已运行的工作台，再安装或更新。");return;}
                working=true;install.Enabled=false;progress.Style=ProgressBarStyle.Marquee;status.Text="正在安装，请稍候…";
                try {await Task.Run(()=>{Setup.Extract(Setup.Target);});Setup.Register();progress.Style=ProgressBarStyle.Continuous;progress.Value=100;
                    status.Text="安装完成。桌面和开始菜单已创建快捷方式。\n更新安装不会覆盖你的数据和模型配置。";install.Text="打开工作台";
                    installed=true;install.Enabled=true;
                }catch {status.Text="安装未完成。请关闭工作台后重试，或检查目录权限和磁盘空间。";install.Enabled=true;progress.Style=ProgressBarStyle.Continuous;}
                finally {working=false;}
            }
        };
        FormClosing+=(s,e)=>{if(working)e.Cancel=true;};
    }
}
