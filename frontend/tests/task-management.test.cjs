const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const React=require('react'),ts=require('typescript');
const source=fs.readFileSync(path.join(__dirname,'../src/main.tsx'),'utf8');
const compile=code=>ts.transpileModule(code,{compilerOptions:{jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022}}).outputText;
const treeNodes=node=>!node||typeof node!=='object'?[]:[node,...React.Children.toArray(node.props?.children).flatMap(treeNodes)];
const today='2026-11-18';
const common={id:'same',title:'测试事项',project_title:'项目',category:'课程',status:'todo',deadline:null,starts:today,ends:today};
async function verify(view,pending,confirmed=true,fail=false){
 let calls=[],work,removed,warning='',failure;
 let tasks=[{...common,project_id:1,pending:1},{...common,project_id:2,pending:0}];
 let state=[tasks,'','',view],hook=0;
 const useState=()=>{const index=hook++;return [state[index],value=>{state[index]=typeof value==='function'?value(state[index]):value;}];};
 const api=async(url,method)=>{calls.push([url,method]);if(method==='DELETE'){if(fail)throw Error('write failed');tasks=tasks.filter(task=>task.project_id!==(pending?1:2));return {project:{id:2}};}return tasks;};
 const code=source.slice(source.indexOf('function TaskCenter('),source.indexOf('function TodayBoard('));
 const Center=new Function('React','useState','useRef','useEffect','api','projectCategories','statusLabels','dateShift','today','window',compile(code)+';return TaskCenter;')(
 React,useState,()=>({current:null}),()=>{},api,['课程'],{todo:'待办',doing:'进行中',done:'已完成'},day=>day,today,{confirm:text=>{warning=text;return confirmed;}});
 const tree=Center({projects:[],busy:false,run:action=>{work=action().catch(error=>failure=error);return work;},onUpdated:()=>{},onDeleted:data=>removed=data,dirtyProjectId:2});
 const buttons=treeNodes(tree).filter(node=>node.type==='button'&&node.props['aria-label']==='删除待办：测试事项');
 assert.equal(buttons.length,2,view+' exposes deletion on both pending and scheduled tasks');
 buttons[pending?0:1].props.onClick();
 if(work)await work;
 if(!confirmed){assert.equal(calls.length,0);return;}
 assert.equal(calls[0][0],pending?'/projects/1/unassigned/same':'/projects/2/tasks/same');
 if(fail){assert.ok(failure);assert.equal(state[0].length,2);return;}
 assert.equal(state[0].length,1);assert.equal(state[0][0].project_id,pending?2:1);
 if(!pending){assert.equal(removed.project.id,2);assert.ok(warning.includes('未保存'));assert.ok(warning.includes('所有日期'));}
}
async function main(){
 for(const view of ['list','board','quadrants']){await verify(view,true);await verify(view,false);}
 await verify('list',true,false);await verify('list',false,true,true);
 const code=source.slice(source.indexOf('function PendingPool('),source.indexOf('function MaterialEditor('));
 let hook=0;const states=[[{id:'same',title:'紧凑待办'}],'',undefined];
 const Pool=new Function('React','useState','useEffect','api','pendingDragType',compile(code)+';return PendingPool;')(
 React,()=>[states[hook++],()=>{}],()=>{},()=>{},'pending');
 const tree=Pool({project:{id:1,title:'项目'},busy:false,compact:true,run:()=>{},onAssigned:()=>{}});
 assert.ok(treeNodes(tree).some(node=>node.type==='button'&&node.props.className==='danger'),'compact sidebar exposes deletion');
 console.log('PASS: deletion in all task views, pending/formal routes, project isolation, cancel, failed writes, dirty-draft warning and compact pool');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
