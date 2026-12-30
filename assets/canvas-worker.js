// Dedicated worker. No Node bindings, DOM, network, dynamic imports or child workers.
// The renderer serves this file with its own restrictive CSP.
'use strict';
const W=1080,H=608, emit=self.postMessage.bind(self), makeCode=Function;
let factory,ready=false;
const mini=new OffscreenCanvas(108,61),probe=mini.getContext('2d',{willReadFrequently:true});

function watchText(g,marks){
 for(const key of ['fillText','strokeText']){
  const native=g[key].bind(g);
  g[key]=(s,x,y,...args)=>{
   native(s,x,y,...args);
   if(!String(s).trim()||g.globalAlpha<.5||marks.length>=220)return;
   const m=g.measureText(s),tr=g.getTransform();
   const left=x-m.actualBoundingBoxLeft,right=x+m.actualBoundingBoxRight;
   const top=y-m.actualBoundingBoxAscent,bottom=y+m.actualBoundingBoxDescent;
   const p=[[left,top],[left,bottom],[right,top],[right,bottom]].map(([x,y])=>tr.transformPoint({x,y}));
   const xs=p.map(v=>v.x),ys=p.map(v=>v.y);
   const box=[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)];
   if(box.every(Number.isFinite)&&box[0]<W&&box[1]<H&&box[2]>0&&box[3]>0)
    marks.push([String(s).slice(0,22),box]);
  };
 }
}
function pixels(canvas,marks){
 probe.clearRect(0,0,108,61);probe.drawImage(canvas,0,0,108,61);
 const img=probe.getImageData(0,0,108,61).data;
 let hash=2166136261,blank=true,transparent=false;
 for(let j=0;j<img.length;j++){
  hash=Math.imul(hash^img[j],16777619);
  if(Math.abs(img[j]-img[j%4])>5)blank=false;
  if(j%4===3&&img[j]<246)transparent=true;
 }
 return {hash:hash>>>0,blank,transparent,marks};
}
self.onmessage=async({data})=>{
 try{
  if(!ready){
   if(data.fonts){
    for(const [family,buffer,weight] of data.fonts){
     const face=new FontFace(family,buffer,{weight});
     await face.load();self.fonts.add(face);
    }
   }
   // Compile once. Recreate the drawing closure for every seek, including the wipe.
   factory=makeCode('"use strict";\n'+data.source+'\n;return typeof draw==="function" ? draw : null;');
   ready=true;
  }
  const draw=factory();
  if(!draw)throw Error('需要定义 function draw(g,t,d)');
  const canvas=new OffscreenCanvas(W,H),g=canvas.getContext('2d'),marks=[];
  if(data.inspect)watchText(g,marks);
  const r=draw(g,data.t,data.d);
  if(r&&typeof r.then==='function')throw Error('draw 需同步绘制');
  if(canvas.width!==W||canvas.height!==H)throw Error('不能修改画布宽高');
  const info=data.inspect?pixels(canvas,marks):null;
  const bitmap=data.inspect?null:canvas.transferToImageBitmap();
  emit({info,bitmap},bitmap?[bitmap]:[]);
 }catch(e){emit({error:String(e?.message||e).slice(0,250)})}
};

