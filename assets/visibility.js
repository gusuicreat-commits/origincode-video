// Inspection only. Work in the 1080 × 608 stage, before the portrait surround.
// A run of high-contrast glyph-like shapes is a *candidate*, never OCR or a verdict.
export function regions(p,w,h){
 const mask=new Uint8Array(w*h),stack=new Int32Array(w*h),letters=[];
 for(let y=1;y<h-1;y++)for(let x=1,i=y*w+1;x<w-1;x++,i++){
   const a=i*4;
   let slope=0;
   for(let k=0;k<3;k++){
     slope=Math.max(slope,Math.abs(p[a+4+k]-p[a-4+k]),Math.abs(p[a+4*w+k]-p[a-4*w+k]));
   }
   if(slope>=58)mask[i]=1;
 }
 for(let i=w;i<mask.length-w;i++){
   if(!mask[i])continue;
   let n=1,l=w,t=h,r=0,b=0;
   mask[i]=0;stack[0]=i;
   for(let j=0;j<n;j++){
     const k=stack[j],x=k%w,y=Math.floor(k/w);
     l=Math.min(l,x);t=Math.min(t,y);r=Math.max(r,x);b=Math.max(b,y);
     for(let d=-w;d<=w;d+=w)for(let v=k+d-1;v<=k+d+1;v++)if(mask[v]){
       stack[n++]=v;mask[v]=0;
     }
   }
   const H=b-t+1,W=r-l+1;
   if(H>=8&&H<Math.min(110,h*.25)&&W>=3&&W<=H*1.75&&n>H*1.4)letters.push({l,t,r,b,H});
 }
 if(letters.length>5000)return [];
 // Merge only adjacent, similarly tall glyphs on the same baseline, preserving word gaps.
 const groups=[];
 letters.sort((a,b)=>a.l-b.l);
 for(const c of letters){
   let best=null;
   for(let i=groups.length-1;i>=0;i--){
     const g=groups[i];
     if(c.l-g.r>g.H*.34||c.l<g.r-1||Math.abs(c.t-g.t)>g.H*.22||
        Math.abs(c.b-g.b)>g.H*.22||Math.abs(c.H-g.H)>g.H*.28)continue;
     if(!best||best.r<g.r)best=g;
   }
   if(!best)groups.push({...c,n:1});
   else{best.r=c.r;best.n++;best.top=Math.min(best.top??best.t,c.t);best.bottom=Math.max(best.bottom??best.b,c.b)}
 }
 return groups.filter(g=>g.n>=2&&g.r-g.l>=.82*g.H&&g.r-g.l<w*.8)
    .sort((a,b)=>b.H-a.H).slice(0,220)
    .map(g=>[g.l/w,(g.top??g.t)/h,(g.r+1)/w,((g.bottom??g.b)+1)/h]);
}
export function readRegions(image){
 const c=document.createElement('canvas'),scale=Math.min(1,1280/image.naturalWidth,1080/image.naturalHeight);
 const w=c.width=Math.round(image.naturalWidth*scale),h=c.height=Math.round(image.naturalHeight*scale);
 const ctx=c.getContext('2d',{willReadFrequently:true});
 ctx.drawImage(image,0,0,w,h);
 return regions(ctx.getImageData(0,0,w,h).data,w,h);
}
export function bounds(pts){
 const x=pts.map(a=>a[0]),y=pts.map(a=>a[1]);
 return [Math.min(...x),Math.min(...y),Math.max(...x),Math.max(...y)];
}
export function cut([l,t,r,b],masks=[]){
 const w=r-l,h=b-t;
 if(w<.1||h<.1||!Number.isFinite(w+h))return ['过小',100];
 const loss=[-l/w,-t/h,(r-1080)/w,(b-608)/h];
 const worst=Math.max(...loss);
 if(worst>=1)return ['出画',100];
 let side=worst>0?['左','上','右','下'][loss.indexOf(worst)]:'',pct=Math.max(0,worst);
 for(const [x,y,u,v,what] of masks){
   const overlap=Math.max(0,Math.min(u,r)-Math.max(l,x))*Math.max(0,Math.min(v,b)-Math.max(t,y))/(w*h);
   if(overlap>pct){side=what;pct=overlap}
 }
 return [side,Math.round(100*pct)];
}
export function edgeHints(boxes,project,masks){
 const best=new Map();
 for(const b of boxes){
   const rect=project(b);
   if(!rect)continue;
   const [l,t,r,d]=rect,h=d-t;
   if(h<24||h>150||r-l>860||r<12||d<12||t>596||l>1068)continue;
   const [side,loss]=cut(rect,masks);
   if(loss<9||loss>87||!['左','上','右','下'].includes(side))continue;
   const key=b.map(v=>Math.round(v*1000)).join(',');
   const score=h*(side==='右'||side==='左'?1.2:1)*Math.min(1,loss/25);
   if(!best.has(side))best.set(side,[]);
   best.get(side).push([score,key,loss,Math.round(h)]);
 }
 // Several rows can hit the same edge. Ranking only one per side hides
 // a second, equally important reading in a column of values.
 return [...best].flatMap(([side,rows])=>rows.sort((a,b)=>b[0]-a[0]).slice(0,6)
     .map(([,key,loss,h])=>[side,key,loss,h]));
}
