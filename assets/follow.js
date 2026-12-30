// Optional constraints. Evaluated from the current pose only, before projection.
// Local points on both sides retain their own parent, rotation and scale.
export function bindMotion(parts, ids){
 const index=new Map(parts.map(pair=>[pair[1],pair])),seen=new Set(),ordered=[];
 function visit(obj){
   if(!index.has(obj)||seen.has(obj))return;
   seen.add(obj);
   const [p]=index.get(obj);
   visit(obj.parent);
   if(!p.follow)return;
   const links=p.follow.map(f=>{
     const ref=ids.get(f.path??f.target),[q]=index.get(ref);
     visit(ref);
     const draw=f.path?q.draw:null;
     const [a,b]=f.during??draw??[0,1];
     return {f,ref,draw,a,b};
   });
   ordered.push({obj,links});
 }
 for(const [,obj] of parts)visit(obj);
 return t=>{
   for(const {obj,links} of ordered){
     // At a shared boundary the incoming segment takes precedence.
     let active;
     for(const l of links)if(t>=l.a&&t<=l.b)active=l;
     if(!active)continue;
     const {f,ref,draw,a,b}=active;
     obj.parent.updateWorldMatrix(true,false);
     if(obj.parent.matrixWorld.determinant()===0)continue; // invisible collapsed ancestor
     const pt=obj.position.clone();
     if(f.path){
       const geo=ref.geometry,[lo,hi]=f.range??[0,1];
       // Snap to the final visible ring, including the empty first instant.
       const s=draw?geo.drawRange.count/geo.index.count:lo+(hi-lo)*(t-a)/(b-a);
       geo.parameters.path.getPointAt(Math.min(1,Math.max(0,s)),pt);
     }else pt.fromArray(f.point??[0,0,0]);
     const anchor=obj.position.clone().fromArray(f.anchor??[0,0,0]).multiply(obj.scale).applyQuaternion(obj.quaternion);
     obj.position.copy(obj.parent.worldToLocal(ref.localToWorld(pt))).sub(anchor);
   }
 };
}
