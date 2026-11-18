"""Build a clean, self-contained Windows installer from an explicit allowlist."""
import hashlib, html, io, json, os, pathlib, re, shutil, subprocess, sys, uuid, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUILD = ROOT/'.local'/('package-build-'+uuid.uuid4().hex)
PAYLOAD = BUILD/'payload'
OUT = ROOT/'delivery'/('WorkbenchPreview-'+uuid.uuid4().hex[:8])
CSC = pathlib.Path(os.environ.get('WINDIR', r'C:\Windows'))/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
REFS = ['System.Windows.Forms.dll', 'System.Drawing.dll', 'System.Security.dll', 'System.Xml.dll',
        'System.Core.dll', 'Microsoft.CSharp.dll', 'System.IO.Compression.dll', 'System.IO.Compression.FileSystem.dll']
VERSION = '0.1.0-preview-20261118'

def compile_exe(source, destination, resource=None):
    args = [str(CSC), '/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/debug-', '/utf8output',
            '/out:'+str(destination)] + ['/reference:'+ref for ref in REFS]
    if resource: args.append('/resource:'+str(resource)+',payload.zip')
    result = subprocess.run(args+[str(ROOT/'packaging'/source)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode: raise RuntimeError(result.stdout+result.stderr)

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''): h.update(block)
    return h.hexdigest()

def private_scan(data, name):
    # Personal identifiers are rejected, including paths compiled into artifacts.
    needles = ['peish', 'wxid_g22449seip3y22', 'D:/project/other/t2', 'D:\\project\\other\\t2',
               'WeChatchat', 'codex-clipboard-', 'protectedSecret', 'protectedVisionKey']
    for value in needles:
        for encoding in ['utf-8','utf-16le']:
            if value.lower().encode(encoding) in data.lower(): raise RuntimeError('Private marker found in '+name)
    if re.search(rb'(?:(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{18,}|gh[pousr]_[A-Za-z0-9]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----(?:\r?\n|\\n)[A-Za-z0-9+/]{20,})',data):
        raise RuntimeError('Possible credential in '+name)

def inspect_jar(data, name, depth=0):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.infolist():
            filename=item.filename
            if filename.endswith(('.java','.tsx','.ts','.map','.pdb','.db','.sqlite','.sqlite3')):
                raise RuntimeError('Unexpected source/data file in '+name+': '+filename)
            raw=archive.read(item)
            if filename.endswith('.jar') and depth<2: inspect_jar(raw,name+'!'+filename,depth+1)
            else: private_scan(raw,name+'!'+filename)

def build():
    BUILD.mkdir(parents=True);PAYLOAD.mkdir();OUT.mkdir(parents=True)
    release=(ROOT/'.local/backend-current.txt').read_text(encoding='utf-8-sig').strip()
    if not re.fullmatch(r'backend-build-[a-f0-9]{32}',release): raise RuntimeError('Invalid release pointer')
    source_jar=ROOT/'.local'/release/'workbench-0.1.0.jar'
    (PAYLOAD/'app').mkdir()
    with zipfile.ZipFile(source_jar) as original, zipfile.ZipFile(PAYLOAD/'app/workbench.jar','w',zipfile.ZIP_DEFLATED) as target:
        for item in original.infolist():
            if item.filename.startswith('META-INF/maven/local/workbench/'): continue
            target.writestr(item,original.read(item))
    # Runtime files only: no compiler commands, headers, debug symbols, caches, or source archives.
    runtime=ROOT/'.local/jdk'
    for directory in ['bin','conf','legal','lib']:
        for source in (runtime/directory).rglob('*'):
            if not source.is_file():continue
            if source.suffix.lower() in ['.pdb','.lib','.h','.jsa','.map'] or source.name in ['ct.sym','src.zip']:continue
            if source.suffix.lower()=='.exe' and source.name.lower() not in ['java.exe','javaw.exe']:continue
            destination=PAYLOAD/'runtime'/source.relative_to(runtime)
            destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,destination)
    shutil.copyfile(runtime/'release',PAYLOAD/'runtime/release')
    for source in (ROOT/'frontend/dist').rglob('*'):
        if source.is_file():
            if source.suffix=='.map':raise RuntimeError('Frontend sourcemap must not be shipped')
            destination=PAYLOAD/'frontend'/source.relative_to(ROOT/'frontend/dist')
            destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,destination)
    docs=PAYLOAD/'docs';docs.mkdir()
    intro='''## 安装与启动
1. 双击测试版安装程序，点击安装。无需管理员权限；安装到当前用户的 Programs/WorkbenchPreview 目录。
2. 双击桌面的“工作台测试版”。启动窗口会打开系统浏览器；保留窗口，退出窗口时本机服务关闭。
3. 首次使用为空白数据。请创建项目、上传自己的资料，再使用任务、排期、课表和复盘功能。
4. 需要 AI 功能时点击启动窗口的“模型设置”，填写服务商的 HTTPS Base URL、模型 ID 和自己的 API Key。
   可选视觉模型共用该密钥；AI 调用需要联网，费用由自己的服务商账户承担。
5. 设置保存后服务自动重启。重新点击“打开工作台”获取当前地址，旧浏览器标签可关闭。
6. 在工作区→AI 助理测试模型连接。AI 功能会把本次操作所需的资料交给你配置的模型服务商。
'''
    (docs/'测试版使用说明.md').write_text(intro,encoding='utf-8')
    (docs/'开始使用.html').write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>工作台测试版使用说明</title>'
        '<style>body{max-width:900px;margin:40px auto;padding:24px;background:#f9f5ee;color:#382b20;font:16px/1.8 "Microsoft YaHei",sans-serif}pre{white-space:pre-wrap;font:inherit}</style><pre>'+html.escape(intro)+'</pre></html>',encoding='utf-8')
    for name in ['SKILL.md','QUICKSTART.md']:
        destination=PAYLOAD/'skill'/name;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/'skill'/name,destination)
    shutil.copytree(ROOT/'skill/references',PAYLOAD/'skill/references')
    (PAYLOAD/'workbench-preview.marker').write_text(VERSION,encoding='ascii')
    # Keep the standalone Skill and installed Skill identical.
    with zipfile.ZipFile(OUT/'workbench-planning.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for source in sorted((PAYLOAD/'skill').rglob('*')):
            if source.is_file():
                archive.write(source,'workbench-planning/'+source.relative_to(PAYLOAD/'skill').as_posix())
    (OUT/'Skill使用说明.md').write_text('''# 个人规划 Skill 使用说明

1. 解压同目录的 `workbench-planning.zip`，得到 `workbench-planning` 文件夹。
2. 在支持 Skill 的 AI 工具中导入该文件夹，入口为 `SKILL.md`。工具若支持直接导入 ZIP，也可选择原压缩包。
3. 具体用法见文件夹内的 `QUICKSTART.md`；示例位于 `references/demo.md`。
4. 从自己的资料、项目目标和可用时间开始，按能力选择、任务预览、确认排期与复盘的顺序使用。

Skill 是规划指引，不是另一个工作台程序；导入后不会自动连接工作台或获取本机文件权限。没有连接工作台时，可先生成建议，再自行核对保存。
''',encoding='utf-8')
    compile_exe('Launcher.cs',PAYLOAD/'工作台.exe');compile_exe('Uninstaller.cs',PAYLOAD/'卸载.exe')
    inventory=[]
    for path in sorted(PAYLOAD.rglob('*')):
        if not path.is_file():continue
        relative=path.relative_to(PAYLOAD).as_posix()
        if any(part in ['.git','.codex','.agents','node_modules','data','.local','tests'] for part in path.relative_to(PAYLOAD).parts):raise RuntimeError('Forbidden path '+relative)
        if path.suffix.lower() in ['.db','.sqlite','.sqlite3','.log','.pdb','.map','.java','.cs','.tsx','.ts','.ps1','.bat'] or '.env' in path.name:raise RuntimeError('Forbidden delivery item '+relative)
        raw=path.read_bytes()
        if relative.startswith(('skill/','docs/')):
            text=raw.decode('utf-8-sig')
            if any(word in text for word in ['甲方','乙方','交付','客户','开发方']):
                raise RuntimeError('Non-personal wording in '+relative)
        if path==PAYLOAD/'app/workbench.jar': inspect_jar(raw,relative)
        else: private_scan(raw,relative)
        inventory.append({'path':relative,'bytes':path.stat().st_size,'sha256':sha(path)})
    payload_zip=BUILD/'payload.zip'
    with zipfile.ZipFile(payload_zip,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for row in inventory: archive.write(PAYLOAD/row['path'],row['path'])
    setup=OUT/'WorkbenchPreview-Setup-x64.exe';compile_exe('Installer.cs',setup,payload_zip)
    report={'version':VERSION,'files':len(inventory),'payloadBytes':sum(row['bytes'] for row in inventory),
            'installerBytes':setup.stat().st_size,'installerSha256':sha(setup),'method':'clean allowlist assembly; recursive application JAR and personal marker checks',
            'excluded':['Git repository and history','developer source and tests','databases and project files','chat screenshots and client requirements',
                        'AI keys, account/proxy configs, environment files','logs, sourcemaps, build cache and machine paths'],
            'checksPassed':True,'inventory':inventory}
    (OUT/'交付内容核查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'SHA256.txt').write_text(sha(setup)+'  '+setup.name+'\n',encoding='ascii')
    shutil.copyfile(docs/'测试版使用说明.md',OUT/'测试版使用说明.md')
    (BUILD/'build-paths.json').write_text(json.dumps({'output':str(OUT),'payload':str(PAYLOAD),'installer':str(setup)},ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'build':str(BUILD),'output':str(OUT),'installerMB':round(setup.stat().st_size/1024/1024,1),'files':len(inventory)},ensure_ascii=False),flush=True)

if __name__=='__main__':build()
