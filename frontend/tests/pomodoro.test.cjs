const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const React=require('react');
const ts=require('typescript');
const source=fs.readFileSync(path.join(__dirname,'../src/main.tsx'),'utf8');
const compile=code=>ts.transpileModule(code,{compilerOptions:{jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022}}).outputText;
const dayHelper=source.slice(source.indexOf('const currentLocalDay ='),source.indexOf('const today ='));
const hookCode=source.slice(source.indexOf('function usePomodoro()'),source.indexOf('function PomodoroPage('));
let now=new Date(2026,10,18,23,50).getTime();
class TestDate extends Date{constructor(...args){super(...(args.length?args:[now]));}static now(){return now;}}
const storage=new Map([['pomodoro:2026-11-18','4'],['pomodoro:2026-11-19','2']]);
const localStorage={getItem:key=>storage.get(key)??null,setItem:(key,value)=>storage.set(key,value)};
let cursor=0,dirty=false,timerId=0;const slots=[],effects=[],timers=new Map();
const window={setInterval:callback=>{timers.set(++timerId,callback);return timerId;},clearInterval:id=>timers.delete(id)};
const document={title:'test'};
function useState(initial){const id=cursor++;if(!slots[id])slots[id]={value:typeof initial==='function'?initial():initial};return [slots[id].value,value=>{const next=typeof value==='function'?value(slots[id].value):value;if(!Object.is(next,slots[id].value)){slots[id].value=next;dirty=true;}}];}
function useRef(initial){const id=cursor++;return slots[id]??(slots[id]={current:initial});}
function useEffect(callback,deps){const id=cursor++,old=slots[id];if(!old||deps.some((dep,index)=>!Object.is(dep,old.deps[index])))effects.push(()=>{old?.cleanup?.();slots[id]={deps,cleanup:callback()};});}
const hook=new Function('useState','useRef','useEffect','Date','localStorage','window','document','pomodoroModes','clock','baseTitle',compile(dayHelper+hookCode)+';return usePomodoro;')(
 useState,useRef,useEffect,TestDate,localStorage,window,document,{focus:'focus',short:'short',long:'long'},String,'test');
let state;
function render(){let iterations=0;do{dirty=false;cursor=0;state=hook();while(effects.length)effects.shift()();assert.ok(++iterations<20,'hook must settle');}while(dirty);return state;}
function tick(ms){now+=ms;for(const callback of [...timers.values()])callback();render();}
render();assert.equal(state.doneToday,4);
state.setLinkedTask({projectId:1,taskId:'task',title:'跨日任务'});render();
state.toggleTimer();render();
tick(10*60*1000); // Midnight: a running session must retain its original task and date.
assert.equal(state.day,'2026-11-19');assert.equal(state.doneToday,2);
state.toggleTimer();render(); // Pause and resume on the next day.
state.toggleTimer();render();
tick(15*60*1000);
assert.equal(state.running,false);
assert.equal(state.doneToday,3);
assert.equal(storage.get('pomodoro:2026-11-18'),'4');
assert.equal(storage.get('pomodoro:2026-11-19'),'3');
assert.deepEqual(state.pendingLog,{task:{projectId:1,taskId:'task',title:'跨日任务'},minutes:25,day:'2026-11-18'});
tick(24*60*60*1000);
assert.equal(state.doneToday,0,'daily count resets without losing pending logs');
assert.equal(state.pendingLog.day,'2026-11-18');
const pageCode=source.slice(source.indexOf('function PomodoroPage('),source.indexOf('function stageColors('));
let saved,work,dismissed=false;
const api=async(url,method,body)=>{if(method==='PUT'){saved=body;return {};}return [{task_id:'task',day:'2026-11-18',kind:'工作',minutes:10},{task_id:'task',day:'2026-11-20',minutes:99}];};
const Page=new Function('React','useState','useEffect','api','pomodoroModes','clock','time',compile(pageCode)+';return PomodoroPage;')(
 React,()=>[[],()=>{}],()=>{},api,{focus:'focus',short:'short',long:'long'},String,String);
const tree=Page({state:{...state,dismissLog:()=>dismissed=true},busy:false,run:action=>{work=action();return work;},setNotice:()=>{}});
function walk(node){return !node||typeof node!=='object'?[]:[node,...React.Children.toArray(node.props?.children).flatMap(walk)];}
walk(tree).find(node=>node.type==='button'&&node.props.children==='记入时间日志').props.onClick();
work.then(()=>{
 assert.deepEqual(saved,{taskId:'task',day:'2026-11-18',kind:'工作',minutes:35});
 assert.equal(dismissed,true);
 console.log('PASS: midnight rollover, paused session attribution, daily counts, delayed logging date and same-day accumulation');
}).catch(error=>{console.error(error);process.exitCode=1;});
