// Run with node --experimental-default-type=module tests/test_follow.mjs on Node 22.
import assert from 'node:assert/strict';
import * as T from '../assets/库/three/three.module.js';
import {bindMotion} from '../assets/follow.js';
const root=new T.Group(),ids=new Map(),parts=[];
const V=(...x)=>new T.Vector3(...x);
function add(id,parent,pose,object=new T.Group()){
 (ids.get(parent)||root).add(object);ids.set(id,object);parts.push([{id,...pose},object]);return object;
}
const base=add('base',null,{});
base.scale.set(2,.7,1.1);base.rotation.z=.54;
const tip=add('tip','base',{follow:[{path:'rail',anchor:[0,-1,0]},{target:'socket',anchor:[0,-1,0],point:[.1,.3,.2],during:[.6,.9]}]});
const carried=add('carried',null,{follow:[{target:'tip',point:[0,0,.2]}]});
const holder=add('holder',null,{});
const socket=add('socket','holder',{});
const rail=new T.CatmullRomCurve3([V(-1,0,1),V(0,2,0),V(1,0,-1)]);
const line=add('rail','holder',{draw:[.1,.6]},new T.Mesh(new T.TubeGeometry(rail,48,.1,10,false)));
const reverse=add('reverse',null,{follow:[{path:'static',range:[1,0]}]});
const straight=new T.LineCurve3(V(0,0,0),V(1,0,0));
add('static',null,{},new T.Mesh(new T.TubeGeometry(straight,48,.1,10,false)));
const run=bindMotion(parts,ids);
const same=(a,b)=>assert.ok(a.distanceTo(b)<1e-8);
for(const t of [.95,.33,.1,.47,.6,.81,.33,0,1]){
 tip.position.set(8,8,8);tip.scale.set(2,.9,1);tip.rotation.x=t;
 holder.position.x=1+t;holder.rotation.y=t;socket.position.y=t;
 const end=Math.floor(48*Math.min(1,Math.max(0,(t-.1)/.5)));
 line.geometry.setDrawRange(0,end*60);
 run(t);root.updateMatrixWorld(true);
 const contact=tip.localToWorld(V(0,-1,0));
 if(t>=.1&&t<.6)same(contact,line.localToWorld(rail.getPointAt(end/48)));
 else if(t>=.6&&t<=.9)same(contact,socket.localToWorld(V(.1,.3,.2)));
 else same(tip.position,V(8,8,8));
 same(carried.getWorldPosition(V()),tip.localToWorld(V(0,0,.2)));
 same(reverse.position,V(1-t,0,0));
}
console.log('OK · transformed anchors, two modes, chain, boundary, reverse, random seeks');
