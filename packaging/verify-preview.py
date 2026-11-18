"""Extract the actual EXE, compare its inventory, and launch it with empty data."""
import hashlib, json, os, pathlib, subprocess, sys, uuid, zipfile, re

root=pathlib.Path(__file__).resolve().parents[1]
output=pathlib.Path(sys.argv[1]).resolve()
if output.parent!=root/'delivery':raise RuntimeError('Only workspace delivery folders may be tested')
report=json.loads((output/'交付内容核查.json').read_text(encoding='utf-8'))
setup=output/'WorkbenchPreview-Setup-x64.exe'
assert hashlib.sha256(setup.read_bytes()).hexdigest()==report['installerSha256']
scratch=root/'.local'/('installer-smoke-'+uuid.uuid4().hex)
extracted=scratch/'extracted program';userdata=scratch/'empty user data'
scratch.mkdir()
result=subprocess.run([str(setup),'--extract-test',str(extracted)],timeout=120)
assert result.returncode==0,'Installer extraction failed'
actual={path.relative_to(extracted).as_posix():path for path in extracted.rglob('*') if path.is_file()}
assert set(actual)=={row['path'] for row in report['inventory']},'Unexpected embedded files'
for row in report['inventory']:
    assert hashlib.sha256(actual[row['path']].read_bytes()).hexdigest()==row['sha256'],row['path']
guide=(extracted/'docs/测试版使用说明.md').read_text(encoding='utf-8')
assert [line for line in guide.splitlines() if line.startswith('#')]==['## 安装与启动'],'Embedded guide must contain only installation/startup'
assert guide==(output/'测试版使用说明.md').read_text(encoding='utf-8'),'External and embedded guides differ'
assert not (extracted/'docs/产品使用流程说明书.md').exists(),'Removed detailed guide must not remain in installer'
page=(extracted/'docs/开始使用.html').read_text(encoding='utf-8')
import html
assert '<pre>'+html.escape(guide)+'</pre>' in page,'Launcher guide differs from Markdown'
with zipfile.ZipFile(output/'workbench-planning.zip') as skillzip:
    expected={ 'workbench-planning/'+path.relative_to(extracted/'skill').as_posix():path
               for path in (extracted/'skill').rglob('*') if path.is_file() }
    assert set(skillzip.namelist())==set(expected),'Standalone Skill differs from installed Skill'
    for name,path in expected.items():
        raw=skillzip.read(name)
        assert raw==path.read_bytes(),name
        text=raw.decode('utf-8-sig')
        assert not any(word in text+name for word in ['甲方','乙方','交付','客户','开发方']),name
        for link in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)',text):
            if '://' not in link:assert (path.parent/link).is_file(),(name,link)
    entry=skillzip.read('workbench-planning/SKILL.md').decode('utf-8-sig').replace('\r\n','\n')
    assert entry.startswith('---\nname: workbench-planning\n') and 'description:' in entry.split('---',2)[1]
for path in [output/'测试版使用说明.md',output/'Skill使用说明.md',extracted/'docs/开始使用.html']:
    assert not any(word in path.read_text(encoding='utf-8-sig') for word in ['甲方','乙方','交付','客户','开发方']),path.name
env={**os.environ,'WORKBENCH_AI_KEY':'must-not-inherit-test-key','WORKBENCH_AI_MODEL':'must-not-inherit-model',
     'WORKBENCH_AI_BASE_URL':'https://invalid.example/v1','WORKBENCH_FEISHU_APP_SECRET':'must-not-inherit-secret'}
process=subprocess.run([str(extracted/'工作台.exe'),'--smoke-test',str(userdata)],env=env,timeout=90)
resultfile=userdata/'smoke-result.json'
assert resultfile.exists(),'Launcher did not write a test result'
result=json.loads(resultfile.read_text(encoding='utf-8-sig'))
assert process.returncode==0 and result['passed'],result
assert (userdata/'data/workbench.db').exists(),'Fresh database missing'
assert not (extracted/'data').exists(),'Program directory contains business data'
evidence={'installerHashVerified':True,'embeddedInventoryVerified':True,'embeddedFiles':len(actual),'guidesContainOnlyInstallationAndStartup':True,'standaloneSkillMatchesInstalledSkill':True,'personalWordingChecked':True,
          'includedRuntimeStarts':True,'freshDatabaseCreated':True,'projectsInitiallyEmpty':True,
          'aiInitiallyUnconfigured':True,'developerEnvironmentIgnored':True,'frontendServed':True,
          'method':'Extract actual installer EXE and run its bundled launcher with isolated data; GUI shortcuts and uninstall not automated',
          'installerSha256':report['installerSha256']}
(output/'安装与隐私检查结果.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS actual EXE extraction, full payload hashes, bundled runtime, blank database, no preconfigured AI, inherited developer credentials excluded, frontend serving')
