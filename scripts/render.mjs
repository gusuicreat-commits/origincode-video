// Drive a disposable Chromium profile through Node's built-in WebSocket client.
// No user browser, extension, cloud rendering service or npm installation is involved.
import {spawn} from 'node:child_process';
import {mkdtemp,readFile,rm,writeFile} from 'node:fs/promises';
import {join,basename} from 'node:path';
import {createInterface} from 'node:readline';
import {tmpdir} from 'node:os';
import {setTimeout as sleep} from 'node:timers/promises';

const [exe,luid,required,port]=process.argv.slice(2);
class GPUNotReady extends Error{}
const address='127.0.0.1';
const W=1080,H=1920;
function frames(s){
  if(/^\d+-\d+$/.test(s)){
    const [a,b]=s.split('-').map(Number);
    if(b>=a&&b<=2400)return Array.from({length:b-a+1},(_,i)=>a+i);
  }else if(/^\d+(,\d+)*$/.test(s))return s.split(',').map(Number);
  throw Error('无效的帧号');
}
function confirm(renderer){
  if(!renderer||/SwiftShader|llvmpipe|Microsoft Basic Render|software rasterizer/i.test(renderer))
    throw Error('需要硬件加速的 WebGL 2，当前设备 '+(renderer||'不可用')+'。请检查显卡驱动和浏览器硬件加速。');
  if(required&&!renderer.toLowerCase().includes(required.toLowerCase()))
    throw Error('要求使用 '+required+'，实际 WebGL 设备为 '+renderer+'，已停止。');
}
async function connect(profile,child){
  let endpoint;
  for(let i=0;i<210;i++){
    if(child.exitCode!==null||child.signalCode)throw Error('浏览器提前退出，请检查可执行文件路径及运行权限');
    try{
      const [n,path]=(await readFile(join(profile,'DevToolsActivePort'),'utf8')).split(/\r?\n/);
      if(/^\d+$/.test(n)&&/^\/devtools\/browser\/[-\w]+$/.test(path)){
        endpoint='ws://'+address+':'+n+path;
        break;
      }
    }catch(e){if(!['ENOENT','EBUSY','EACCES'].includes(e.code))throw e}
    await sleep(100);
  }
  if(!endpoint)throw Error('启动超时，请确认允许本机临时浏览器及回环端口。');
  const socket=new WebSocket(endpoint);
  let next=0,sessionId;
  const pending=new Map(),errors=[];
  socket.onmessage=({data})=>{
    const m=JSON.parse(data);
    if(m.id&&pending.has(m.id)){
      const p=pending.get(m.id);
      pending.delete(m.id);
      clearTimeout(p.timer);
      if(m.error)p.reject(Error(m.error.message));else p.resolve(m.result);
    }else if(m.method==='Runtime.exceptionThrown'){
      const e=m.params.exceptionDetails;
      errors.push(e.exception?.description||e.text);
    }else if(m.method==='Runtime.consoleAPICalled'&&m.params.type==='error'){
      errors.push(m.params.args.map(a=>a.value||a.description).join(' ').slice(0,420));
    }
  };
  socket.onclose=()=>{
    for(const p of pending.values()){clearTimeout(p.timer);p.reject(Error('浏览器连接中断'))}
    pending.clear();
  };
  await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(Error('本机浏览器连接超时')),12000);
    socket.onopen=()=>{clearTimeout(timer);resolve()};
    socket.onerror=()=>{clearTimeout(timer);reject(Error('无法连接本机浏览器'))};
  });
  function send(method,params={},root=false){
    return new Promise((resolve,reject)=>{
      const id=++next;
      const timer=setTimeout(()=>{pending.delete(id);reject(Error('浏览器响应超时 '+method))},45000);
      pending.set(id,{resolve,reject,timer});
      socket.send(JSON.stringify({id,method,params,...(!root&&sessionId?{sessionId}:{})}));
    });
  }
  async function evaluate(expression){
    const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
    if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);
    if(errors.length)throw Error(errors[0]);
    return r.result.value;
  }
  const {targetId}=await send('Target.createTarget',{url:'about:blank'});
  sessionId=(await send('Target.attachToTarget',{targetId,flatten:true})).sessionId;
  await send('Runtime.enable');
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride',{width:W,height:H,deviceScaleFactor:1,mobile:false});
  return {send,evaluate,close:async()=>{
    if(socket.readyState===1)await send('Browser.close',{},true).catch(()=>{});
    socket.close();
  }};
}

async function capture({send,evaluate}){
  // A fresh Windows process can accept CDP before ANGLE has finished enumerating adapters.
  // Wait for a working context on a blank page before loading Three.js or validating the device.
  let device;
  for(let n=0;n<8&&!device;n++){
    await sleep(n===0?700:550);
    device=await evaluate(`(()=>{
      const gl=document.createElement('canvas').getContext('webgl2',{powerPreference:'high-performance'});
      if(!gl)return '';
      const ext=gl.getExtension('WEBGL_debug_renderer_info');
      return gl.getParameter(ext?ext.UNMASKED_RENDERER_WEBGL:gl.RENDERER)
    })()`);
  }
  if(!device)throw new GPUNotReady('浏览器未能初始化硬件 WebGL 2。请检查显卡驱动和浏览器硬件加速。');
  confirm(device);
  if(port==='--probe'){
    console.log('WebGL 2:',device);
    return;
  }
  if(!/^\d+$/.test(port))throw Error('无效的回环端口');
  const {errorText}=await send('Page.navigate',{url:'http://'+address+':'+port+'/index.html'});
  if(errorText)throw Error(errorText);
  let ready;
  for(let i=0;i<360;i++){
    await sleep(100);
    try{
      ready=await evaluate("window.ready && [window.stageGPU,innerWidth,innerHeight,devicePixelRatio]");
    }catch(e){if(/Execution context was destroyed|Cannot find context/i.test(e.message))continue;throw e}
    if(ready)break;
  }
  if(!ready)throw Error('舞台初始化超时，请检查素材、字体和 WebGL 2');
  const [gpu,width,height,scale]=ready;
  confirm(gpu);
  if(width!==W||height!==H||scale!==1)throw Error('浏览器实际画幅异常');
  // One validated context serves the preview and every batch, including long takes.
  console.log('WebGL 2:',gpu);
  const input=createInterface({input:process.stdin,crlfDelay:Infinity});
  try{
    for await(const line of input){
      const [dir,spec]=JSON.parse(line);
      const list=frames(spec);
      await batch(dir,list,send,evaluate);
      if(basename(dir)==='sample'){
        const metrics=await evaluate('window.inspectFilm()');
        await writeFile(join(dir,'sight.json'),JSON.stringify(metrics),{flag:'wx'});
      }
      console.log('OK',list.length);
    }
  }finally{input.close();process.stdin.pause()}
}
async function batch(dir,list,send,evaluate){
  for(const f of list){
    try{
      await evaluate('at('+f+'/30).then(()=>{if(window.stageLost)throw Error("WebGL 设备中断");return 1})');
      const {data}=await send('Page.captureScreenshot',{format:'jpeg',quality:95,fromSurface:true,
        captureBeyondViewport:false,optimizeForSpeed:true,clip:{x:0,y:0,width:W,height:H,scale:1}});
      const image=Buffer.from(data,'base64');
      if(image.length<1024||image[0]!==255||image[1]!==216)throw Error('浏览器没有返回完整图像');
      await writeFile(join(dir,String(f).padStart(5,'0')+'.jpg'),image,{flag:'wx'});
    }catch(e){throw Error('第 '+f+' 帧出图失败，'+e.message)}
  }
}
async function main(){
  const profile=await mkdtemp(join(tmpdir(),'oc-film-'));
  let child,client,launchError,done=false;
  const args=['--user-data-dir='+profile,'--headless=new','--enable-gpu','--force-high-performance-gpu',
    '--remote-debugging-address='+address,'--remote-debugging-port=0','--force-color-profile=srgb',
    '--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-extensions',
    '--disable-sync','--disable-default-apps','--mute-audio','--disable-background-timer-throttling',
    '--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows','--hide-scrollbars',
    '--force-device-scale-factor=1','--window-size='+W+','+H,'--lang=zh-CN'];
  if(process.platform==='win32')args.push('--use-angle=d3d11');
  if(luid)args.push('--use-adapter-luid='+luid);
  try{
    const env={...process.env};
    for(const k of Object.keys(env))if(/^(OPENAI_|ORIGINCODE_VOICE)/i.test(k))delete env[k];
    child=spawn(exe,[...args,'about:blank'],{stdio:'ignore',env,windowsHide:true});
    child.on('error',e=>{launchError=e;done=true});
    child.on('exit',()=>{done=true});
    client=await connect(profile,child);
    await capture(client);
  }catch(e){throw launchError||e}
  finally{
    if(client)await client.close().catch(()=>{});
    for(let i=0;child&&!done&&i<40;i++)await sleep(80);
    if(child&&!done)child.kill();
    await rm(profile,{recursive:true,force:true,maxRetries:8,retryDelay:250});
  }
}
async function start(){
  // Retry only a failed device start, never a frame, recording or network task.
  for(let attempt=1;attempt<=3;attempt++){
    try{return await main()}
    catch(e){
      if(!(e instanceof GPUNotReady)||attempt===3)throw e;
      await sleep(attempt*850);
    }
  }
}
start().catch(e=>{console.error(String(e.message).replace(/[\r\n]+/g,' ').slice(0,1200));process.exitCode=1});
