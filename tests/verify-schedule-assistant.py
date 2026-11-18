"""Exercise assistant schedule operations against an isolated database and model stub."""
import datetime, http.server, json, os, pathlib, socket, sqlite3, subprocess, tempfile, threading, time
import urllib.error, urllib.request, uuid

root = pathlib.Path(__file__).resolve().parents[1]
jar = pathlib.Path(os.environ.get('WORKBENCH_TEST_JAR', str(root/'.local/backend-build-schedule-assistant-20261118/workbench-0.1.0.jar')))
with socket.socket() as listener:
    listener.bind(('127.0.0.1', 0)); port = listener.getsockname()[1]
today = datetime.date.today()
first = today + datetime.timedelta(days=7-today.weekday())
day = first.isoformat()
calls = []

class Model(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_POST(self):
        if self.headers.get('Transfer-Encoding', '').lower() == 'chunked':
            body = b''
            while True:
                size = int(self.rfile.readline().strip(), 16)
                if not size: break
                body += self.rfile.read(size); self.rfile.readline()
        else: body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        context = json.loads(json.loads(body)['messages'][1]['content']); calls.append(context)
        if 'materials' in context: payload = {'materialIds': []}
        else:
            assert 'schedule' in context and context['schedule']['total'] > 0
            payload = {'summary': 'Schedule operation', 'action': 'scheduleRemove',
                       'from': day, 'to': day, 'titleFilter': 'Math'}
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers()
        self.wfile.write(json.dumps({'choices': [{'message': {'content': json.dumps(payload)}}]}).encode())

model = http.server.HTTPServer(('127.0.0.1', 0), Model)
threading.Thread(target=model.serve_forever, daemon=True).start()

def request(path, data=None, expected=200, content_type='application/json'):
    try:
        with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api'+path,
            data=data, headers={'Content-Type': content_type}), timeout=10) as response:
            assert response.status == expected
            return json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode()
        assert error.code == expected, (path, error.code, body)
        return json.loads(body)

def api(path, body=None, expected=200):
    return request(path, None if body is None else json.dumps(body).encode(), expected)

def chat(question, project=1):
    boundary = 'test-'+uuid.uuid4().hex
    body = ''.join(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'
                   for key, value in [('question', question), ('assistant', 'true')])
    return request(f'/projects/{project}/knowledge-chat', (body+f'--{boundary}--\r\n').encode(),
                   content_type='multipart/form-data; boundary='+boundary)

with tempfile.TemporaryDirectory(dir=root/'.local', prefix='schedule-assistant-') as scratch:
    dbpath = pathlib.Path(scratch)/'data/workbench.db'; dbpath.parent.mkdir()
    c = sqlite3.connect(dbpath)
    # Simulate a legacy installation: fixed blocks exist without provenance.
    c.execute('CREATE TABLE fixed_block(id INTEGER PRIMARY KEY,day TEXT NOT NULL,title TEXT NOT NULL,starts INTEGER NOT NULL,ends INTEGER NOT NULL)')
    c.execute('INSERT INTO fixed_block VALUES(1,?,?,?,?)', (day, 'Legacy class', 900, 960))
    c.execute('INSERT INTO fixed_block VALUES(2,?,?,?,?)', ('2020-01-01', 'Past class', 900, 960)); c.commit()
    process = subprocess.Popen([str(root/'.local/jdk/bin/java.exe'), '-jar', str(jar), '--server.port='+str(port)], cwd=scratch,
        env={**os.environ, 'WORKBENCH_AI_BASE_URL': f'http://127.0.0.1:{model.server_port}/v1',
             'WORKBENCH_AI_KEY': 'local-test', 'WORKBENCH_AI_MODEL': 'mock'}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            try: api('/projects'); break
            except urllib.error.URLError: time.sleep(.25)
        for project in [1, 2]:
            c.execute('INSERT INTO project VALUES(?,?,?,?)', (project, '课程', f'Courses-{project}', '2030-01-01'))
        c.execute('INSERT INTO material(project_id,title,body) VALUES(1,?,?)', ('Existing notes', 'No confirmed goal needed'))
        c.commit()
        api('/schedule/import', {'startDay': day, 'weeks': 2, 'items': [
            {'title': 'Math', 'weekday': 1, 'start': 540, 'end': 600, 'weekPattern': 'all'}]})
        api('/day/'+day+'/fixed', {'title': 'Doctor', 'starts': 720, 'ends': 780})
        assert dict(c.execute('SELECT source,COUNT(*) FROM fixed_block_origin GROUP BY source')) == {'import': 2, 'manual': 1}
        c.execute('INSERT INTO task VALUES(1,?,?,?,?,?,?)', ('root', None, 'Root', day, day, 0))
        c.execute('INSERT INTO task VALUES(1,?,?,?,?,?,?)', ('task', 'root', 'Keep task', day, day, 1))
        c.execute('INSERT INTO day_slot(project_id,task_id,day,minutes,ends) VALUES(1,?,?,?,?)', ('task', day, 1080, 1110)); c.commit()
        count = c.execute('SELECT COUNT(*) FROM fixed_block').fetchone()[0]
        inspected = chat('查看现有课表')['schedule']
        assert not inspected['removal'] and 'token' not in inspected and inspected['count'] == 4
        preview = chat('帮我清空课表设置，我要重新导入课表')['schedule']
        assert preview['removal'] and preview['count'] == 4 and calls == [], 'Exact commands must not require the model'
        assert c.execute('SELECT COUNT(*) FROM fixed_block').fetchone()[0] == count, 'Preview must not delete'
        imports = [row['id'] for row in preview['items'] if row['source'] == 'import']
        legacy = next(row['id'] for row in preview['items'] if row['source'] == 'unknown')
        body = {'token': preview['token'], 'ids': imports}
        api('/projects/2/schedule/remove', body, 400)
        api('/projects/1/schedule/remove', {'token': body['token'], 'ids': [2]}, 400)
        api('/projects/1/schedule/remove', {'token': body['token'], 'ids': imports*2}, 400)
        c.execute('UPDATE fixed_block SET title=? WHERE id=?', ('Legacy changed', legacy)); c.commit()
        api('/projects/1/schedule/remove', {'token': body['token'], 'ids': imports+[legacy]}, 400)
        assert c.execute('SELECT COUNT(*) FROM fixed_block').fetchone()[0] == count, 'Stale batch must roll back'
        result = api('/projects/1/schedule/remove', body)
        assert result['removed'] == 2
        api('/projects/1/schedule/remove', body, 400)
        assert c.execute('SELECT COUNT(*) FROM fixed_block_origin WHERE source=?', ('import',)).fetchone()[0] == 0
        assert c.execute('SELECT COUNT(*) FROM fixed_block').fetchone()[0] == 3, 'Keep manual, unknown and past'
        assert c.execute('SELECT COUNT(*) FROM day_slot').fetchone()[0] == 1
        assert c.execute('SELECT COUNT(*) FROM task').fetchone()[0] == 2
        assert c.execute("SELECT COUNT(*) FROM operation_receipt WHERE label='课表清理'").fetchone()[0] == 1
        preview = api('/projects/1/schedule/preview', {'from': day, 'to': day, 'titleFilter': 'Legacy'})
        assert preview['count'] == 1 and preview['items'][0]['source'] == 'unknown'
        c.execute("UPDATE schedule_operation_preview SET created_at='2020-01-01' WHERE token=?", (preview['token'],)); c.commit()
        api('/projects/1/schedule/remove', {'token': preview['token'], 'ids': [legacy]}, 400)
        preview = api('/projects/1/schedule/preview', {'from': day, 'to': day, 'titleFilter': 'Legacy'})
        api('/projects/1/schedule/remove', {'token': preview['token'], 'ids': [legacy]})
        # Broader wording uses the model, which receives actual shared fixed-block context.
        api('/schedule/import', {'startDay': day, 'weeks': 1, 'items': [
            {'title': 'Math', 'weekday': 1, 'start': 540, 'end': 600}]})
        routed = chat('请把下周一的数学课从课表移除')['schedule']
        assert routed['count'] == 1 and routed['items'][0]['title'] == 'Math'
        assert any('schedule' in call for call in calls)
        assert c.execute('SELECT COUNT(*) FROM fixed_block').fetchone()[0] == 3, 'Model cannot directly delete'
        print('PASS legacy migration, no-model commands, model context/routing, provenance, preview-only, selective clearing, shared-scope notice, date/name filters, stale/expired/foreign/replayed tokens, atomic validation, task preservation and receipts')
    finally:
        c.close(); process.terminate(); process.wait(timeout=10); model.shutdown()
