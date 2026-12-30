// Only the stage owns captions, cuts, audio and the final canvas.
const W=1080,H=608;
let last,fonts;
async function start(shot){
 if(last?.shot===shot)return last;
 last?.worker.terminate();last=null;
 if(!globalThis.Worker||!globalThis.OffscreenCanvas)throw Error('二维动画需要带 OffscreenCanvas 的本机 Chrome 或 Edge');
 fonts??=Promise.all([['SeriesSans','NotoSansSC','100 900'],['SeriesMono','RobotoMono','100 700']].map(async ([name,file,weight])=>{
  const r=await fetch('./fonts/'+file+'.ttf');
  if(!r.ok)throw Error('未找到系列字体 '+file);
  return [name,await r.arrayBuffer(),weight];
 }));
 const bundle=await fonts;
 const worker=new Worker('./canvas-worker.js');
 return last={shot,worker,init:{source:shot.canvasSource,fonts:bundle}};
}
async function frame(shot,t,index,inspect){
 const state=await start(shot),worker=state.worker;
 const {d}=shot;
 t=Math.max(0,Math.min(d,t));
 return new Promise((resolve,reject)=>{
  const stop=msg=>{
   clearTimeout(timer);worker.terminate();last=null;
   reject(Error('镜头 '+(index+1)+' 二维脚本 '+t.toFixed(2)+' 秒，'+msg));
  };
  const timer=setTimeout(()=>stop('单帧超时，检查循环和计算量'),state.init?10000:3000);
  worker.onerror=e=>{e.preventDefault();stop(e.message||'绘制进程启动失败')};
  worker.onmessage=({data})=>{
   clearTimeout(timer);
   if(data?.error)return stop(data.error);
   if(inspect?!data?.info:!(data?.bitmap instanceof ImageBitmap))return stop('绘制返回类型无效');
   resolve(data);
  };
  worker.postMessage({...state.init,t,d,inspect});state.init=null;
 });
}
export async function paint(g,shot,t,index){
 const {bitmap}=await frame(shot,t,index,false);
 g.save();g.fillStyle='#000';g.fillRect(0,0,W,H);g.drawImage(bitmap,0,0);g.restore();bitmap.close();
 return {};
}
function loss([a,b,c,d],masks){
 if(c<=a||d<=b)return 0;
 return Math.min(100,Math.round(masks.reduce((sum,[l,u,r,v])=>sum+
  Math.max(0,Math.min(c,r)-Math.max(a,l))*Math.max(0,Math.min(d,v)-Math.max(b,u)),0)*100/((c-a)*(d-b))));
}
export async function inspectDrawing(shot,index,overlays){
 const fields=(shot.focus||[]).map(({box:[x,y,w,h]})=>[x*W,y*H,(x+w)*W,(y+h)*H]);
 const samples=[];
 for(let j=0;j<=30;j++){
  const t=j/30,{info}=await frame(shot,shot.d*t,index,true),m=overlays(t);
  const row={hash:info.hash,blank:info.blank,transparent:info.transparent,mask:fields.map(b=>loss(b,m))};
  for(const [s,box] of info.marks){
   const [l,u,r,b]=box;
   if(l<0||u<0||r>W||b>H)row.clipped??=s;
   if(loss(box,m)>18)row.covered??=s;
   if(b-u<20&&s.length>=2)row.small??=s;
  }
  samples.push(row);
 }
 const again=await frame(shot,shot.d*.5,index,true);
 if(again.info.hash!==samples[15].hash)throw Error('镜头 '+(index+1)+' 同一时刻画面不一致。移除随机数、系统时钟和跨帧状态，按 t 重算');
 return samples;
}

