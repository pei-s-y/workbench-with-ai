using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;
static class Uninstall {
    [STAThread] static int Main(string[] args) {
        string target=Path.GetFullPath(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","WorkbenchPreview"));
        if(args.Length==2 && args[0]=="--remove") {
            if(!String.Equals(Path.GetFullPath(args[1]),target,StringComparison.OrdinalIgnoreCase) || !File.Exists(Path.Combine(target,"workbench-preview.marker")))return 1;
            Thread.Sleep(1500);
            try {
                Directory.Delete(target,true);
                string desktop=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"工作台测试版.lnk");if(File.Exists(desktop))File.Delete(desktop);
                string menu=Path.GetFullPath(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"工作台测试版"));if(Directory.Exists(menu))Directory.Delete(menu,true);
                Registry.CurrentUser.DeleteSubKeyTree(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\WorkbenchPreview",false);
                MessageBox.Show("已卸载程序。个人数据和模型配置保留在当前用户的 WorkbenchPreview 数据目录。","卸载完成");return 0;
            }catch {MessageBox.Show("有文件仍在使用，请退出工作台后重新卸载。个人数据没有被删除。");return 1;}
        }
        bool created;
        using(var mutex=new Mutex(true,@"Local\WorkbenchPreviewRunning",out created)) {
            if(!created){MessageBox.Show("请先退出工作台，再卸载。");return 1;}
            if(MessageBox.Show("卸载工作台程序？个人数据与模型配置将保留。","卸载工作台",MessageBoxButtons.YesNo)!=DialogResult.Yes)return 0;
            string copy=Path.Combine(Path.GetTempPath(),"WorkbenchUninstall-"+Guid.NewGuid().ToString("N")+".exe");
            File.Copy(Application.ExecutablePath,copy);
            Process.Start(new ProcessStartInfo(copy,"--remove \""+target+"\""){UseShellExecute=false,CreateNoWindow=true});return 0;
        }
    }
}
