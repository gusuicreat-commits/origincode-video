// 自己合成的配乐和音效，不用别人的曲子。时间从片头算起。
import{writeFileSync}from'node:fs';import{readFileSync}from'node:fs';const {HEAD:H,LEN,BODY,shots}=JSON.parse(readFileSync('plan.json','utf8'));
const R=48000,N=Math.ceil(LEN*R),L=new Float32Array(N),Q=new Float32Array(N),hz=m=>440*2**((m-69)/12),TP=2*Math.PI;let sd=7;const rn=()=>{sd=(sd*16807)%2147483647;return sd/1073741823.5-1};
const add=(i,l,r)=>{if(i>=0&&i<N){L[i]+=l;Q[i]+=r}},run=(a,d,f)=>{const o=Math.floor(a*R),n=Math.floor(d*R);for(let i=0;i<n;i++){const v=f(i/R,i);add(o+i,v[0],v[1])}};
const kick=(a,g=.5)=>{let p=0;run(a,.42,t=>{p+=TP*(46+120*Math.exp(-t*34))/R;const v=Math.sin(p)*Math.exp(-t*8)*g;return[v,v]})};
const boom=(a,g=.7)=>{let p=0,y=0;run(a,3.2,t=>{p+=TP*(31+46*Math.exp(-t*9))/R;y+=.05*(rn()-y);const v=(Math.tanh(Math.sin(p)*1.8)*Math.exp(-t*1.7)+y*2.4*Math.exp(-t*4.5))*g;return[v,v]})};
const riser=(a,d,g=.2)=>{let y=0,z=0;run(a,d,t=>{const k=t/d,c=.015+.42*k*k;y+=c*(rn()-y);z+=c*.8*(rn()-z);const e=k**2.4*g*Math.min(1,(d-t)/.02);return[y*e*2,z*e*2]})};
const whoosh=(a,g=.22,d=.55)=>{let y=0;run(a-d*.6,d,t=>{const k=t/d,e=Math.sin(Math.PI*k)**2;y+=(.05+.3*e)*(rn()-y);return[y*e*g*2*(1-k*.6),y*e*g*2*(.4+k*.6)]})};
const tick=(a,g=.12,f=2600)=>run(a,.06,t=>{const v=(Math.sin(TP*f*t)*.6+rn()*.4)*Math.exp(-t*90)*g;return[v,v]});
const bell=(a,m,g=.08,p=.5)=>{const f=hz(m);run(a,2.4,t=>{const v=(Math.sin(TP*f*t)*Math.exp(-t*2.4)+.4*Math.sin(TP*f*2.76*t)*Math.exp(-t*6))*Math.min(1,t/.003)*g;return[v*(1-p),v*p]})};
const saw=(f,t)=>{let s=0;for(let k=1;k<8;k++)s+=Math.sin(TP*f*k*t)/k*Math.exp(-k*.32);return s};
const pad=(a,d,ns,g)=>{for(const m of ns)for(const[dt,p]of[[-.07,.25],[.06,.75]]){const f=hz(m+dt);run(a,d+1.2,t=>{const e=Math.min(1,t/.6)*Math.min(1,(d+1.2-t)/1.2),v=saw(f,t)*e*g*(.8+.2*Math.sin(t*1.7+m));return[v*(1-p),v*p]})}};
const pluck=(a,m,g,p)=>{const f=hz(m);run(a,.34,t=>{const v=saw(f,t)*Math.exp(-t*13)*Math.min(1,t/.003)*g;return[v*(1-p),v*p]})};
const bass=(a,m,g=.2)=>{const f=hz(m);run(a,.27,t=>{const v=Math.tanh(saw(f,t)*1.6)*Math.exp(-t*7)*Math.min(1,t/.004)*g;return[v,v]})};

// 原片的片头、片尾和 100 BPM 底乐。每个事件与对应的镜头共用时钟。
const E=BODY-4.4;
pad(0,6.6,[38,50,57,62],.03);riser(2.9,1.45,.24);boom(4.35,.5);bell(4.75,74,.05,.4);bell(4.95,81,.05,.6);riser(5.9,1.3,.3);
boom(H+.3,.5);riser(H+2.9,1.45,.32);boom(H+4.35,.5);
for(const [i,s] of shots.entries()){
 if(!i)continue;
 const a=H+s.a,d=s.d;
 boom(a,.44);whoosh(a,i===1?.35:.28);
 if(s.tap){bell(a+.69*d,76,.05);tick(a+.69*d,.27,1300)}
 if(s.kind==='compare')for(const b of [.08,.37]){
  for(let j=0;j<12;j++)tick(a+d*(b+j*.026),.085,1900+j*68);
  bell(a+d*(b+.35),81,.075)
 }
 if(s.kind==='flow')for(let j=0;j<3;j++)bell(a+d*(.13+j*.23),74+j*5,.075,.3+.2*j)
 if(s.kind==='team'||s.kind==='district'){
  const n=s.count||3;
  for(let j=0;j<n;j++){
   const beat=s.kind==='team'?.14+.49*j/(n-1):.13+.57*j/n;
   tick(a+d*beat,.14,1000+j*240);bell(a+d*beat,69+2*j,.055)
  }
 }
}
riser(E-1.6,1.9,.5);boom(E+.33,1.05);for(const[i,m]of[62,69,74,78].entries())bell(E+.4+i*.05,m,.07,.2+i*.2);
bell(BODY+.4,74,.05);bell(BODY+.8,81,.045);
const b=.3,ch=[[38,[62,65,69]],[34,[62,65,70]],[41,[60,65,69]],[36,[60,64,67]]];
for(let t=H+shots[1].a,n=0;t<E-.5;t+=b,n++){
 const c=ch[Math.floor(n/16)%4],q=shots.findLast(s=>t>=H+s.a)?.kind==='film';
 if(n%16===0)pad(t,Math.min(4.8,E-.4-t),[c[0]+12,...c[1]],q?.014:.022);
 if(q)continue;if(n%2===0)kick(t,n%4===0?.42:.2);bass(t,c[0]+(n%8===6?12:0),.13);
 pluck(t,c[1][n%3]+12+(n%6>3?12:0),.032,.25+.5*(n%2));if(n%4===2)tick(t,.07,5200)
}
pad(E+.35,3.6,[38,50,57,62,66],.036);pad(BODY-.2,3.6,[43,55,62,66],.026);

const u=Buffer.alloc(44+N*4);u.write('RIFF',0);u.writeUInt32LE(36+N*4,4);u.write('WAVEfmt ',8);u.writeUInt32LE(16,16);u.writeUInt16LE(1,20);u.writeUInt16LE(2,22);u.writeUInt32LE(R,24);u.writeUInt32LE(R*4,28);u.writeUInt16LE(4,32);u.writeUInt16LE(16,34);u.write('data',36);u.writeUInt32LE(N*4,40);for(let i=0;i<N;i++){const f=Math.min(1,(N-i)/R/1.6);u.writeInt16LE(Math.round(Math.tanh(L[i]*.9)*f*31000),44+i*4);u.writeInt16LE(Math.round(Math.tanh(Q[i]*.9)*f*31000),46+i*4)}writeFileSync('bed.wav',u);
