const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const React=require('react'),ts=require('typescript');
const source=fs.readFileSync(path.join(__dirname,'../src/main.tsx'),'utf8');
const code=source.slice(source.indexOf('function KnowledgeChat('),source.indexOf('function DraftRevision('));
const js=ts.transpileModule(code,{compilerOptions:{jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022}}).outputText;
const item={projectId:1,taskId:'pending:example',pendingId:'example',source:'pending',title:'候选事项',projectTitle:'项目',start:600,end:630};
const detail={project:{id:1},materials:[],receipts:[],workflow:[],progress:[],draft:{},official:[]};
function tree(dirty=false){
 let hook=0,work,saved=false;const calls=[];
 const states=[[],undefined,undefined,{day:'2026-11-19',items:[item]},'',[],false,undefined,false];
 const setStates=[];
 const useState=()=>{const i=hook++;return [states[i],v=>setStates.push([i,v])];};
 const api=async(url,method,body)=>{calls.push({url,method,body});return detail;};
 const Chat=new Function('React','useState','useEffect','useRef','api','PersonalRules','HabitMemory','arrangementSource','estimateText','time',js+';return KnowledgeChat;')(
 React,useState,()=>{},()=>({current:null}),api,()=>null,()=>null,entry=>entry.pendingId?'待分配池':'当天正式待排',()=>'',String);
 const root=Chat({detail,busy:false,dirty,run:action=>{work=action();return work;},saved:()=>saved=true,notify:()=>{}});
 return {root,calls,setStates,done:()=>work,isSaved:()=>saved};
}
function nodes(node){return !node||typeof node!=='object'?[]:[node,...React.Children.toArray(node.props?.children).flatMap(nodes)];}
async function main(){
 const test=tree();
 const remove=nodes(test.root).find(node=>node.type==='button'&&node.props.children==='本次不安排');
 remove.props.onClick();assert.equal(test.setStates[0][1].items.length,0);assert.equal(test.calls.length,0);
 nodes(test.root).find(node=>node.type==='button'&&node.props.children==='应用安排').props.onClick();
 await test.done();
 assert.deepEqual(test.calls[0].body,{items:[{projectId:1,taskId:'pending:example',pendingId:'example',start:600,end:630}]});
 assert.equal(test.isSaved(),true);
 assert.equal(nodes(tree(true).root).find(node=>node.type==='button'&&node.props.children==='应用安排').props.disabled,true);
 console.log('PASS: source ID preserved on confirmation, removing suggestions has no write, successful refresh and unsaved-draft protection');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
