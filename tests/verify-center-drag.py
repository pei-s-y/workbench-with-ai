import pathlib,tempfile,subprocess,sqlite3,time,datetime,json,urllib.request,urllib.error,os,uuid,socket
root=pathlib.Path(__file__).resolve().parents[1]
release=(root/'.local/backend-current.txt').read_text(encoding='utf-8-sig').strip()
jar=pathlib.Path(os.environ.get('WORKBENCH_TEST_JAR',str(root/'.local'/release/'workbench-0.1.0.jar')))
with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
def api(path,body=None,method=None,expected=200):
 try:
  with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api'+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'},method=method),timeout=4) as response:
   assert response.status==expected;return json.load(response)
 except urllib.error.HTTPError as ex:
  body=ex.read();assert ex.code==expected,(ex.code,body.decode());return json.loads(body)
with tempfile.TemporaryDirectory(dir=root/'.local',prefix='center-drag-') as scratch:
 process=subprocess.Popen([str(root/'.local/jdk/bin/java.exe'),'-jar',str(jar),'--server.port='+str(port)],cwd=scratch,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 c=None
 try:
  for _ in range(60):
   try:api('/projects');break
   except urllib.error.URLError:time.sleep(.25)
  c=sqlite3.connect(pathlib.Path(scratch)/'data/workbench.db');day=datetime.date.today().isoformat()
  for pid in [1,2]:
   c.execute('INSERT INTO project VALUES(?,?,?,?)',(pid,'课程','project-'+str(pid),'2030-01-01'))
   for index,name in enumerate(['root','a','b','c']):c.execute('INSERT INTO task VALUES(?,?,?,?,?,?,?)',(pid,name,None if name=='root' else 'root',name,day,day,index))
  pending=str(uuid.uuid4());c.execute('INSERT INTO unassigned_task(id,project_id,title) VALUES(?,?,?)',(pending,1,'pending'));c.commit()
  dates=c.execute('SELECT * FROM task').fetchall()
  def move(task='a',view='list',section='今天',before=None,is_pending=False,expected=200):
   return api('/task-center/move',dict(projectId=1,taskId=task,pending=is_pending,view=view,section=section,beforeKey=before),'POST',expected)
  rows=move('c',before='1:0:a')
  order=sorted([row for row in rows if row['project_id']==1 and not row['pending']],key=lambda row:row['layouts']['list']['position'])
  assert [row['id'] for row in order][:3]==['c','a','b']
  move('b',section='接下来')
  reordered=sorted([row for row in api('/task-center') if row['project_id']==1 and not row['pending']],key=lambda row:row['layouts']['list']['position'])
  assert [row['id'] for row in reordered]==['c','a','b'],'a later move preserves earlier manual order'
  assert next(row for row in api('/task-center') if row['id']=='b' and row['project_id']==1)['layouts']['list']['section']=='接下来'
  assert c.execute('SELECT * FROM task').fetchall()==dates,'manual list groups do not rewrite schedule dates'
  rows=move('a','board','进行中');assert next(row for row in rows if row['id']=='a' and row['project_id']==1)['status']=='doing'
  rows=move('a','board','已完成');a=next(row for row in rows if row['id']=='a' and row['project_id']==1)
  assert a['status']=='done' and a['completed_day']==day
  move('a','board','待办');assert api('/projects/1')['progress'][0]['status']=='todo'
  move('a','quadrants','重要但不紧急')
  a=next(row for row in api('/task-center') if row['id']=='a' and row['project_id']==1);assert a['important']==1
  api('/projects/1/tasks/a/importance',dict(important=False),'PUT')
  a=next(row for row in api('/task-center') if row['id']=='a' and row['project_id']==1)
  assert a['important']==0 and a['layouts']['quadrants']['section']==''
  move('b','list','已完成');api('/projects/1/tasks/b/progress',dict(status='todo',actualMinutes=None),'PUT')
  b=next(row for row in api('/task-center') if row['id']=='b' and row['project_id']==1);assert b['layouts']['list']['section']==''
  move('a','board','进行中','missing-target',expected=400)
  assert next(row for row in api('/task-center') if row['id']=='a' and row['project_id']==1)['status']=='todo'
  move('a','unknown','今天',expected=400)
  rows=move(pending,'board','已完成',is_pending=True)
  assert not any(row['id']==pending for row in rows)
  converted=next(row for row in rows if row['id']=='assistant-pool-'+pending+'-0')
  assert converted['status']=='done' and converted['pending']==0
  assert all(row['status']=='todo' for row in rows if row['project_id']==2)
  print('PASS cross-view reorder persistence, manual groups preserve dates, status/completion sync, quadrant importance, stale-target rejection, pending conversion and project isolation')
 finally:
  if c:c.close()
  process.terminate();process.wait()
