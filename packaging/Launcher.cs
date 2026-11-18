using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using System.Xml.Serialization;

[Serializable]
public class ModelConfig {
    public string BaseUrl = "", Model = "", Key = "", VisionModel = "";
}
static class Program {
    public const string MutexName = @"Local\WorkbenchPreviewRunning";
    public static readonly string AppRoot = AppDomain.CurrentDomain.BaseDirectory;
    public static readonly string UserRoot = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "WorkbenchPreview");
    [STAThread] static int Main(string[] args) {
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        if (args.Length == 2 && args[0] == "--smoke-test") return SmokeTest(Path.GetFullPath(args[1]));
        bool created;
        using (var mutex = new Mutex(true, MutexName, out created)) {
            if (!created) { MessageBox.Show("工作台已在运行，请使用已打开的启动窗口。", "工作台测试版"); return 0; }
            try { Application.Run(new MainForm()); return 0; }
            catch { MessageBox.Show("启动失败，请检查安装目录是否完整，或重新安装。用户数据不会被覆盖。", "工作台测试版"); return 1; }
        }
    }
    public static ModelConfig LoadConfig() {
        string file = Path.Combine(UserRoot, "model-config.bin");
        if (!File.Exists(file)) return new ModelConfig();
        byte[] raw = ProtectedData.Unprotect(File.ReadAllBytes(file), null, DataProtectionScope.CurrentUser);
        using (var stream = new MemoryStream(raw)) return (ModelConfig)new XmlSerializer(typeof(ModelConfig)).Deserialize(stream);
    }
    public static void SaveConfig(ModelConfig config) {
        Directory.CreateDirectory(UserRoot);
        using (var stream = new MemoryStream()) {
            new XmlSerializer(typeof(ModelConfig)).Serialize(stream, config);
            byte[] encrypted = ProtectedData.Protect(stream.ToArray(), null, DataProtectionScope.CurrentUser);
            string target = Path.Combine(UserRoot, "model-config.bin"), temp = target + ".new";
            File.WriteAllBytes(temp, encrypted);
            if (File.Exists(target)) File.Replace(temp, target, null); else File.Move(temp, target);
        }
    }
    public static void Open(string target) { Process.Start(new ProcessStartInfo(target) { UseShellExecute = true }); }
    static int SmokeTest(string scratch) {
        Directory.CreateDirectory(scratch);
        using (var server = new Backend(scratch, new ModelConfig())) {
            try {
                server.Start();
                for (int i=0; i<100; i++) {
                    if (server.HasExited) throw new Exception("Backend exited");
                    if (server.Ready()) {
                        string projects = server.Get("/api/projects").Trim();
                        string model = server.Get("/api/model");
                        if (projects != "[]" || !model.Contains("\"configured\":false")) throw new Exception("Not a clean installation");
                        if (!server.Get("/").Contains("<html")) throw new Exception("Frontend missing");
                        File.WriteAllText(Path.Combine(scratch,"smoke-result.json"), "{\"passed\":true,\"emptyProjects\":true,\"aiUnconfigured\":true,\"frontendServed\":true}");
                        return 0;
                    }
                    Thread.Sleep(300);
                }
                throw new Exception("Readiness timeout");
            } catch (Exception ex) {
                File.WriteAllText(Path.Combine(scratch,"smoke-result.json"), "{\"passed\":false,\"reason\":\""+ex.GetType().Name+"\"}");
                return 1;
            }
        }
    }
}
sealed class Backend : IDisposable {
    Process process; readonly string data; readonly ModelConfig config; int port;
    public Backend(string data, ModelConfig config) { this.data=data; this.config=config; }
    public bool HasExited { get { return process==null || process.HasExited; } }
    public string Url { get { return "http://127.0.0.1:"+port; } }
    public void Start() {
        Directory.CreateDirectory(data);
        var listener=new TcpListener(IPAddress.Loopback,0); listener.Start(); port=((IPEndPoint)listener.LocalEndpoint).Port; listener.Stop();
        string root=Program.AppRoot.Replace('\\','/');
        var start=new ProcessStartInfo(Path.Combine(Program.AppRoot,"runtime","bin","java.exe")) {
            Arguments="-jar \""+Path.Combine(Program.AppRoot,"app","workbench.jar")+"\" --server.address=127.0.0.1 --server.port="+port+
                " --spring.web.resources.static-locations=\"file:"+root+"frontend/\"",
            WorkingDirectory=data, UseShellExecute=false, CreateNoWindow=true, RedirectStandardOutput=true, RedirectStandardError=true
        };
        // The recipient never inherits developer or unrelated account credentials.
        var keys=new System.Collections.Generic.List<string>();
        foreach (string key in start.EnvironmentVariables.Keys) if (key.StartsWith("WORKBENCH_",StringComparison.OrdinalIgnoreCase) ||
            key=="JAVA_TOOL_OPTIONS" || key=="JDK_JAVA_OPTIONS" || key=="_JAVA_OPTIONS") keys.Add(key);
        foreach(string key in keys)start.EnvironmentVariables.Remove(key);
        if (!String.IsNullOrWhiteSpace(config.Key)) {
            start.EnvironmentVariables["WORKBENCH_AI_BASE_URL"]=config.BaseUrl;
            start.EnvironmentVariables["WORKBENCH_AI_MODEL"]=config.Model;
            start.EnvironmentVariables["WORKBENCH_AI_KEY"]=config.Key;
            if(!String.IsNullOrWhiteSpace(config.VisionModel))start.EnvironmentVariables["WORKBENCH_AI_VISION_MODEL"]=config.VisionModel;
        }
        process=new Process {StartInfo=start};
        // Do not write request bodies or provider credentials into delivery logs.
        process.OutputDataReceived+=(s,e)=>{}; process.ErrorDataReceived+=(s,e)=>{};
        process.Start(); process.BeginOutputReadLine(); process.BeginErrorReadLine();
    }
    public string Get(string path) {
        var request=(HttpWebRequest)WebRequest.Create(Url+path); request.Proxy=null; request.Timeout=1500;
        using(var response=request.GetResponse())using(var reader=new StreamReader(response.GetResponseStream()))return reader.ReadToEnd();
    }
    public bool Ready() { try { return !HasExited && Get("/api/projects").StartsWith("["); } catch { return false; } }
    public void Dispose() {
        if(process!=null) { try { if(!process.HasExited) { process.Kill(); process.WaitForExit(5000); } } catch {} process.Dispose(); process=null; }
    }
}
sealed class MainForm : Form {
    Backend server; readonly Label status; readonly Button open; readonly System.Windows.Forms.Timer poll;
    bool opened; int attempts;
    public MainForm() {
        Text="工作台 · 中期测试版"; Width=540; Height=290; FormBorderStyle=FormBorderStyle.FixedDialog; MaximizeBox=false;
        StartPosition=FormStartPosition.CenterScreen; BackColor=Color.FromArgb(249,245,238); Font=new Font("Microsoft YaHei UI",10);
        Controls.Add(new Label {Text="个人工作台",Font=new Font(Font.FontFamily,19,FontStyle.Bold),Left=28,Top=22,AutoSize=true});
        status=new Label {Text="正在启动本机服务…",Left=30,Top=80,Width=470,Height=44}; Controls.Add(status);
        Controls.Add(new Label {Text="保留本窗口以使用工作台；退出会关闭本机服务。",Left=30,Top=132,Width=470,Height=28});
        open=Button("打开工作台",30,178,(s,e)=>Program.Open(server.Url)); open.Enabled=false;
        Button("模型设置",182,178,(s,e)=>{
            ModelConfig config; try {config=Program.LoadConfig();}catch {MessageBox.Show("旧配置无法读取，请重新填写。密钥不会显示在错误信息中。");config=new ModelConfig();}
            using(var dialog=new ConfigForm(config)) if(dialog.ShowDialog(this)==DialogResult.OK)Restart();
        });
        Button("使用说明",334,178,(s,e)=>Program.Open(Path.Combine(Program.AppRoot,"docs","开始使用.html")));
        poll=new System.Windows.Forms.Timer {Interval=500}; poll.Tick+=(s,e)=>{
            if(server.HasExited) {poll.Stop();status.Text="启动失败，请重新安装完整测试版或检查运行环境。";return;}
            if(server.Ready()) {poll.Stop();status.Text="服务已就绪，数据保存在当前 Windows 用户的本机目录。";open.Enabled=true;if(!opened){opened=true;Program.Open(server.Url);}}
            else if(++attempts>100){poll.Stop();status.Text="启动超时，请关闭后重试。";}
        };
        Shown+=(s,e)=>Restart(); FormClosed+=(s,e)=>{poll.Stop();if(server!=null)server.Dispose();};
    }
    Button Button(string text,int left,int top,EventHandler click) {
        var button=new Button {Text=text,Left=left,Top=top,Width=140,Height=38}; button.Click+=click;Controls.Add(button);return button;
    }
    void Restart() {
        poll.Stop();if(server!=null)server.Dispose();open.Enabled=false;status.Text="正在启动本机服务…";attempts=0;
        ModelConfig config;
        try {config=Program.LoadConfig();}catch {config=new ModelConfig();status.Text="配置无法读取，可在模型设置重新填写。";}
        server=new Backend(Program.UserRoot,config);server.Start();poll.Start();
    }
}
sealed class ConfigForm : Form {
    readonly TextBox url,model,key,vision;
    public ConfigForm(ModelConfig config) {
        Text="配置自己的 AI 模型"; Width=570;Height=375;FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;MinimizeBox=false;
        StartPosition=FormStartPosition.CenterParent;Font=new Font("Microsoft YaHei UI",9);
        url=Field("HTTPS Base URL（含版本路径）",config.BaseUrl,20,false);
        model=Field("模型 ID（按服务商提供的填写）",config.Model,78,false);
        key=Field("API Key（仅保存在本机，加密）",config.Key,136,true);
        vision=Field("视觉模型 ID（可选，使用同一密钥）",config.VisionModel,194,false);
        var save=new Button {Text="保存并重启服务",Left=310,Top=270,Width=205,Height=38};Controls.Add(save);
        save.Click+=(s,e)=>{
            Uri parsed;
            if(!Uri.TryCreate(url.Text.Trim(),UriKind.Absolute,out parsed) || parsed.Scheme!="https" || !String.IsNullOrEmpty(parsed.UserInfo) ||
               !String.IsNullOrEmpty(parsed.Query) || !String.IsNullOrEmpty(parsed.Fragment) || String.IsNullOrWhiteSpace(model.Text) || String.IsNullOrWhiteSpace(key.Text) ||
               parsed.AbsolutePath.EndsWith("/chat/completions") || parsed.AbsolutePath.EndsWith("/responses")) {
                MessageBox.Show("请填写 HTTPS API 基地址、模型 ID 和自己的密钥；基地址不要填写完整接口路径。");return;
            }
            try {Program.SaveConfig(new ModelConfig {BaseUrl=url.Text.Trim().TrimEnd('/'),Model=model.Text.Trim(),Key=key.Text.Trim(),VisionModel=vision.Text.Trim()});DialogResult=DialogResult.OK;Close();}
            catch {MessageBox.Show("配置保存失败，请检查当前用户目录是否可写。");}
        };
        Controls.Add(new Label {Text="未配置也能使用手动任务、资料和排期功能。",Left=22,Top=275,Width=270,Height=45});
    }
    TextBox Field(string label,string value,int top,bool secret) {
        Controls.Add(new Label {Text=label,Left=22,Top=top,Width=500,Height=22});
        var text=new TextBox {Text=value,Left=22,Top=top+24,Width=495,UseSystemPasswordChar=secret};Controls.Add(text);return text;
    }
}
