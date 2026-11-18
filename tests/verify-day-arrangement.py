import pathlib,tempfile,subprocess,sqlite3,time,datetime,json,urllib.request,urllib.error,threading,http.server,os,uuid,socket
root=pathlib.Path(__file__).resolve().parents[1]
release=(root/'.local/backend-current.txt').read_text(encoding='utf-8-sig').strip()
jar=pathlib.Path(os.environ.get('WORKBENCH_TEST_JAR',str(root/'.local'/release/'workbench-0.1.0.jar')))
with socket.socket() as listener:
 listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
day=(datetime.date.today()+datetime.timedelta(days=1)).isoformat()
pid1=str(uuid.uuid4());pid2=str(uuid.uuid4());expired=str(uuid.uuid4());pid3=str(uuid.uuid4())
mode='mixed';captured=[]
question='Can implement backend?'
link=dict(feature='Submission API',importance='core',ability='Backend implementation',question=question,gap='Needs guidance',task='Build tested API (60 minutes)',evidence='User self report; no code evidence')
class Model(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_POST(self):
  if self.headers.get('Transfer-Encoding','').lower()=='chunked':
   body=b''
   while True:
    size=int(self.rfile.readline().strip(),16)
    if not size:break
    body+=self.rfile.read(size);self.rfile.readline()
  else:body=self.rfile.read(int(self.headers.get('Content-Length',0)))
  context=json.loads(json.loads(body)['messages'][1]['content']);captured.append(context)
  if 'waitingTasks' in context:
   rows=context['waitingTasks'];keys={row['key'] for row in rows}
   assert f'1:pending:{expired}' not in keys
   assert context['occupied']
   if mode=='pending-only':payload={'items':[dict(key=f'3:pending:{pid3}',start=750,end=780)]}
   else:
    assert {'1:formal',f'1:pending:{pid1}',f'1:pending:{pid2}'}<=keys
    assert next(row for row in rows if row['key']==f'1:pending:{pid1}')['source']=='待分配池'
    payload={'items':[dict(key='1:formal',start=540,end=570),dict(key='1:formal',start=600,end=630),
      dict(key=f'1:pending:{pid1}',start=630,end=660),dict(key=f'1:pending:{pid1}',start=660,end=690),
      dict(key=f'1:pending:{pid2}',start=660,end=690),dict(key='999:fake',start=900,end=930)]}
  else:
   payload={'summary':'gap result','options':[link['task']]}
   if mode!='missing-links':payload['links']=[link]
  self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers()
  self.wfile.write(json.dumps({'choices':[{'message':{'content':json.dumps(payload)}}]}).encode())
model=http.server.HTTPServer(('127.0.0.1',0),Model)
threading.Thread(target=model.serve_forever,daemon=True).start()
def api(path,body=None,method=None,expected=200):
 try:
  with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api'+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'},method=method),timeout=5) as response:
   assert response.status==expected
   return json.load(response)
 except urllib.error.HTTPError as ex:
  data=ex.read()
  assert ex.code==expected,(path,ex.code,data.decode())
  return json.loads(data)
with tempfile.TemporaryDirectory(dir=root/'.local',prefix='daypool-trace-') as scratch:
 process=subprocess.Popen([str(root/'.local/jdk/bin/java.exe'),'-jar',str(jar),'--server.port='+str(port)],cwd=scratch,
  env={**os.environ,'WORKBENCH_AI_BASE_URL':f'http://127.0.0.1:{model.server_port}/v1','WORKBENCH_AI_KEY':'local-test','WORKBENCH_AI_MODEL':'mock'},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 c=None
 try:
  for _ in range(60):
   try:api('/projects');break
   except urllib.error.URLError:time.sleep(.25)
  c=sqlite3.connect(pathlib.Path(scratch)/'data/workbench.db')
  for project in [1,3]:c.execute('INSERT INTO project VALUES(?,?,?,?)',(project,'竞赛',f'project-{project}','2030-01-01'))
  for position,name in enumerate(['root','formal']):c.execute('INSERT INTO task VALUES(?,?,?,?,?,?,?)',(1,name,None if name=='root' else 'root',name,day,day,position))
  for item,title,deadline in [(pid1,'pending-one',day),(pid2,'pending-two',None),(expired,'expired','2020-01-01')]:
   c.execute('INSERT INTO unassigned_task(id,project_id,title,deadline) VALUES(?,?,?,?)',(item,1,title,deadline))
  c.execute('INSERT INTO fixed_block(day,title,starts,ends) VALUES(?,?,?,?)',(day,'class',540,600));c.commit()
  profile=dict(skills='known',evidence='',gaps='',dailyMinutesMin=30,dailyMinutesMax=60,selected=[])
  api('/projects/1/capability',profile,'PUT')
  preview=api('/day/'+day+'/ai-arrange',{},'POST')['items']
  assert len(preview)==2,preview
  pending=next(item for item in preview if item.get('pendingId'))
  assert pending['pendingId']==pid1 and pending['taskId']=='pending:'+pid1
  assert len(api('/projects/1/unassigned'))==3,'preview must not move pending tasks'
  assert c.execute('SELECT COUNT(*) FROM day_slot').fetchone()[0]==0
  # A newly occupied slot invalidates a mixed batch, including earlier formal writes.
  c.execute('INSERT INTO fixed_block(day,title,starts,ends) VALUES(?,?,?,?)',(day,'new conflict',630,660));c.commit()
  api('/day/'+day+'/ai-arrange/confirm',dict(items=preview),'POST',400)
  assert c.execute('SELECT COUNT(*) FROM day_slot').fetchone()[0]==0
  assert len(api('/projects/1/unassigned'))==3
  c.execute("DELETE FROM fixed_block WHERE title='new conflict'");c.commit()
  # Deleted candidates cannot be silently reused; the whole batch stays unchanged.
  c.execute('DELETE FROM unassigned_task WHERE id=?',(pid1,));c.commit()
  api('/day/'+day+'/ai-arrange/confirm',dict(items=preview),'POST',400)
  assert c.execute('SELECT COUNT(*) FROM day_slot').fetchone()[0]==0
  c.execute('INSERT INTO unassigned_task(id,project_id,title,deadline) VALUES(?,?,?,?)',(pid1,1,'pending-one',day));c.commit()
  api('/day/'+day+'/ai-arrange/confirm',dict(items=[pending,pending]),'POST',400)
  assert len(api('/projects/1/unassigned'))==3
  result=api('/day/'+day+'/ai-arrange/confirm',dict(items=preview),'POST')
  assert len([row for row in result if row['minutes'] is not None])==2
  assert {row['id'] for row in api('/projects/1/unassigned')}=={pid2,expired}
  api('/day/'+day+'/ai-arrange/confirm',dict(items=preview),'POST',400)
  bad=dict(projectId=1,taskId='pending:'+pid2,pendingId=pid2,start=900,end=975)
  api('/day/'+day+'/ai-arrange/confirm',dict(items=[bad]),'POST',400)
  assert pid2 in {row['id'] for row in api('/projects/1/unassigned')},'budget failure rolls back conversion'
  assert c.execute('SELECT COUNT(*) FROM task WHERE id=?',('assistant-pool-'+pid2,)).fetchone()[0]==0
  c.execute('INSERT INTO unassigned_task(id,project_id,title) VALUES(?,?,?)',(pid3,3,'pending-only'));c.commit()
  mode='pending-only'
  only=api('/day/'+day+'/ai-arrange',{},'POST')['items']
  assert len(only)==1 and only[0]['pendingId']==pid3,'works with no formal waiting tasks'
  api('/day/'+day+'/ai-arrange/confirm',dict(items=only),'POST')
  assert api('/projects/3/unassigned')==[]
  print('PASS mixed candidates, source labels, no preview writes, fixed conflicts, duplicate filtering, budget, stale candidates, atomic rollback and pending-only days',flush=True)
  # Capability trace is validated, saved with answers and archived exactly once.
  api('/projects/1/workflow/goal',dict(body='Submission API'),'PUT')
  material=api('/projects/1/materials',dict(title='work',body='current API mock'))['materials'][-1]['id']
  answers=[dict(question=question,choice='assisted')]
  request=dict(materialId=material,dailyMinutesMin=30,dailyMinutesMax=60,answers=answers)
  mode='trace'
  gap=api('/projects/1/workflow/gap/preview',request,'POST')
  assert gap['links']==[link]
  updated=dict(profile,answers=answers,links=gap['links'],selected=gap['options'])
  result=api('/projects/1/workflow/gap',dict(body=gap['summary'],capability=updated),'PUT')
  note=next(item for item in result['workflow'] if item['step']=='gap')['body']
  assert 'Submission API' in note and '本轮已选' in note
  result=api('/projects/1/workflow/gap',dict(body=note,capability=updated),'PUT')
  assert next(item for item in result['workflow'] if item['step']=='gap')['body'].count('<!-- workbench-capability-trace -->')==1
  assert api('/projects/1/capability')['links']==[link]
  api('/projects/1/capability',dict(updated,links=[dict(link,question='unknown question')]),'PUT',400)
  assert api('/projects/1/capability')['links']==[link]
  mode='missing-links'
  api('/projects/1/workflow/gap/preview',request,'POST',400)
  print('PASS capability/feature/task trace, question validation, archive persistence, repeat-confirm deduplication and missing-model-links rejection',flush=True)
 finally:
  if c:c.close()
  process.terminate();process.wait();model.shutdown();model.server_close()
