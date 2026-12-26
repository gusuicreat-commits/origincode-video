// 用法：node cuts.mjs 录屏.mp4 [新目录]
// 把长视频按画面变化切成小段，每段给一张图和起止秒数，结果在“切片”文件夹。原视频不会被改动。
import{execFileSync as x,spawnSync}from'node:child_process';import fs from'node:fs';import path from'node:path';
if(process.platform==='win32'&&process.env.LOCALAPPDATA){
 const bin=path.join(process.env.LOCALAPPDATA,'origincode-video','bin');
 if(fs.existsSync(bin))process.env.PATH+=path.delimiter+bin;
}
const f=process.argv[2]&&path.resolve(process.argv[2]);if(!f||!fs.existsSync(f)){console.error('停下了：找不到视频。用法：node cuts.mjs 录屏.mp4 [新目录]');process.exit(1)}
const rel=path.relative('.',f).split(path.sep).join('/'),L=+x('ffprobe',['-v','error','-show_entries','format=duration','-of','csv=p=0',f]);
const job=spawnSync('ffmpeg',['-hide_banner','-nostats','-i',f,'-an','-vf',"fps=5,scale=480:-2,select='gt(scene,0.035)',showinfo",'-f','null','-'],{encoding:'utf8',maxBuffer:1e8});if(job.status!==0)throw Error('无法解析视频');const log=job.stderr,cut=[...log.matchAll(/pts_time:([\d.]+)/g)].map(m=>+m[1]);
// 太短的并到一起（至少 2 秒），太长的切开（最多 8 秒）
const P=[0];for(const c of cut)if(c-P.at(-1)>=2&&L-c>=2)P.push(c);P.push(L);const seg=[];for(let i=0;i+1<P.length;i++){const a=P[i],d=P[i+1]-a,n=Math.ceil(d/8);for(let k=0;k<n;k++)seg.push([a+d*k/n,a+d*(k+1)/n])}
const D=process.argv[3]||'切片/'+path.parse(f).name;if(fs.existsSync(D)){console.error('目标目录已存在。另选一个新目录');process.exit(1)}fs.mkdirSync(D,{recursive:true});const r=n=>n.toFixed(1),row=[];
seg.forEach(([a,b],i)=>{const no=String(i+1).padStart(2,'0'),img=`${no}_${r(a)}到${r(b)}秒.jpg`;
 // 一张图里左边是开头，右边是结尾，一眼看出这段发生了什么
 x('ffmpeg',['-v','error','-y','-ss',String(Math.min(a+.15,a+(b-a)*.15)),'-i',f,'-ss',String(Math.max(a,b-.35)),'-i',f,'-filter_complex','[0:v]scale=-2:400,setsar=1[a];[1:v]scale=-2:400,setsar=1[b];[a][b]hstack','-frames:v','1','-q:v','3',D+'/'+img]);row.push(`| ${no} | ${r(a)} | ${r(b)} | ${r(b-a)} | ${img} | |`)});
fs.writeFileSync(D+'/切片表.md',`# 切片表\n\n原视频：${rel}，共 ${r(L)} 秒，切成 ${seg.length} 段。\n每张图左边是这段的开头，右边是这段的结尾。\n\n| 编号 | 起 | 止 | 秒数 | 图 | 画面里发生了什么 |\n|---|---|---|---|---|---|\n${row.join('\n')}\n`);
console.log(`做好了：${D}/切片表.md，共 ${seg.length} 段。下一步：看图，把“画面里发生了什么”填上。`);
