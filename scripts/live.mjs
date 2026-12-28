// Same Live session, instructions, speech cadence and 24 kHz format as the two series masters.
// Never pass credentials in arguments, save .env in a job or put voice IDs in distributable files.
import {readFileSync,existsSync,writeFileSync,renameSync,mkdirSync} from 'node:fs';
import {homedir} from 'node:os';
import {resolve,join} from 'node:path';
import {parseEnv} from 'node:util';
import {createHash,randomUUID} from 'node:crypto';
import {setTimeout as pause} from 'node:timers/promises';
const RATE=24000,MODEL='gpt-live-1.2';
let key,voice;
function configure(needKey){
  const base=process.platform==='win32' ? process.env.LOCALAPPDATA||join(homedir(),'AppData','Local') : join(homedir(),'Library','Application Support');
  const p=process.env.ORIGINCODE_VOICE_CONFIG||join(base,'origincode-video','voice.json');
  let cfg={};
  if(existsSync(p))try{cfg=JSON.parse(readFileSync(p,'utf8').replace(/^\uFEFF/,''))}catch{throw Error('本机专属音色配置无法解析，请核对 voice.json')}
  voice=process.env.ORIGINCODE_VOICE_ID||cfg.voice;
  if(!/^voice_[\w-]{8,100}$/.test(voice||''))throw Error('缺少系列专属音色。请设置 ORIGINCODE_VOICE_ID，或配置本机 voice.json。');
  if(createHash('sha256').update(voice).digest('hex')!=='9d9f9d48d8aef69ca40850d982e1ab340a12058519d582a33250729611648a69')throw Error('配置的音色与该系列两部原片不一致，请查原工程的音色授权。');
  if(!needKey)return;
  if(process.env.OPENAI_API_KEY)key=process.env.OPENAI_API_KEY.trim();
  else if(cfg.envFile&&existsSync(cfg.envFile))key=parseEnv(readFileSync(cfg.envFile,'utf8')).OPENAI_API_KEY?.trim();
  if(!key)throw Error('缺少原配音账户的 OPENAI_API_KEY，请检查当前环境或本机配置所指向的文件。');
}
function hide(s){
  let t=String(s);
  for(const v of [key,voice])if(v)t=t.replaceAll(v,'***');
  return t.replace(/(?:sk-|voice_)[\w.*-]+/g,'***').replace(/Bearer\s+\S+/gi,'***').slice(0,310)
}
const clean=s=>s.normalize('NFKC').replace(/[^\p{L}\p{N}]/gu,'').toLowerCase();
const keyOf=s=>createHash('sha256').update(s).digest('hex').slice(0,24);
function loud(b){let s=0;for(let i=0;i+1<b.length;i+=2)s+=b.readInt16LE(i)**2;return Math.sqrt(s/(b.length/2))>180}
function exportClip(dest,body){
  // Trim only leading/trailing silence, keeping the breaths and pauses inside the take.
  const step=480;let i=0,j=body.length;
  while(i<j&&!loud(body.subarray(i,i+step)))i+=step;
  while(j>i&&!loud(body.subarray(j-step,j)))j-=step;
  const b=body.subarray(Math.max(0,i-4*step),Math.min(body.length,j+8*step));
  if(b.length<.6*RATE*2||b.length>12*RATE*2)throw Error('声音过短或过长，请检查分句');
  const buffer=Buffer.alloc(44);buffer.write('RIFF');buffer.writeUInt32LE(36+b.length,4);buffer.write('WAVEfmt ',8);
  buffer.writeUInt32LE(16,16);buffer.writeUInt16LE(1,20);buffer.writeUInt16LE(1,22);
  buffer.writeUInt32LE(RATE,24);buffer.writeUInt32LE(RATE*2,28);buffer.writeUInt16LE(2,32);buffer.writeUInt16LE(16,34);
  buffer.write('data',36);buffer.writeUInt32LE(b.length,40);
  const temp=dest+'.'+randomUUID()+'.tmp';writeFileSync(temp,Buffer.concat([buffer,b]),{mode:0o600});renameSync(temp,dest);
  return b.length/(2*RATE)
}
async function main(){
  const [, ,mode,rawDir,authorized='0']=process.argv;
  if(!['record','cached','doctor'].includes(mode))throw Error('使用 film.py record 准备配音。');
  configure(mode==='doctor');
  if(mode==='doctor'){console.log('配音设置已找到，尚未连接服务。');return}
  const dir=resolve(rawDir), all=JSON.parse(readFileSync(0,'utf8'));
  if(!Array.isArray(all)||all.length<8||all.length>12||!all.every(l=>typeof l==='string'&&l.length<=85&&clean(l)))throw Error('需要 8 至 12 段旁白。');
  const how=`你在给一段一分钟的科技产品短片配旁白。你不是主持人，也不是客服，就是做这个产品的人，坐在朋友旁边，一边放片子一边讲给他听。
声音放松、自然，有一点笃定和小小的得意。句子有轻重，有停顿，有自然的换气；关键的数字和词稍微放慢、咬实；句尾自然落下来，不拖长，不上扬。不要播音腔，不要朗诵腔，不要广告腔，不要热情过头。语速中等。每个字都要咬清楚，尤其是数字、量词和句子最后一个字，不吞字，不赶。
我每次给你一句，你只把这一句说出来，一个字都不改，不加开头、不加结尾、不回应我。整段话是连着的，前后语气要接得上。
整段是：${all.join('')}`;
  const files=all.map(line=>join(dir,keyOf(JSON.stringify([MODEL,voice,'series-v2',line]))+'.wav'));
  const pending=files.map((file,i)=>existsSync(file)?-1:i).filter(i=>i>=0);
  const done=()=>process.stdout.write(JSON.stringify(files)+'\n');
  if(!pending.length)return done();
  const need='镜头 '+pending.map(i=>i+1).join('、')+' 共缺 '+pending.length+' 段原声。';
  if(mode==='cached')throw Error(need+'预览和出片不会触发用量。');
  if(!/^(?:[0-9]|1[0-2])$/.test(authorized)||pending.length>Number(authorized))
    throw Error(need+'本次配音授权不足，未连接服务。确认剩余授权后用 record --approve-voice N。');
  configure(true);
  mkdirSync(dir,{recursive:true,mode:0o700});
  let fault='',take=null;
  const ws=new WebSocket('wss://api.openai.com/v1/live/sessions',{headers:{Authorization:'Bearer '+key}});
  const send=obj=>{if(ws.readyState===1)ws.send(JSON.stringify(obj))};
  const quiet=Buffer.alloc(RATE*2*.04).toString('base64');let pump;
  try{
    await new Promise((ok,bad)=>{
      const fail=s=>{fault=hide(s);bad(Error(fault))};
      const timer=setTimeout(()=>fail('20 秒没接通原有配音服务'),20000);timer.unref();
      ws.onopen=()=>send({type:'session.start',session:{model:MODEL,instructions:how,speech_eagerness:'low',audio:{format:{type:'audio/pcm',rate:RATE},output:{voice:{id:voice}}},delegation:{type:'client'}}});
      ws.onerror=e=>fail(e.error?.message||e.message||'WebSocket 网络连接失败');
      ws.onclose=e=>fail('Live 连接断开 '+e.code);
      ws.onmessage=m=>{
        let e;try{e=JSON.parse(String(m.data))}catch{return}
        if(e.type==='session.started'){clearTimeout(timer);ok()}
        else if(e.type==='error')fail(e.error?.message||'Live 服务返回错误');
        else if(take&&e.type==='session.output_audio.delta'){const b=Buffer.from(e.delta,'base64');take.got.push(b);if(loud(b))take.last=performance.now()}
        else if(take&&e.type==='session.output_transcript.delta'){take.text+=e.delta;take.lastWord=performance.now()}
      };
    });
    pump=setInterval(()=>send({type:'session.input_audio.append',audio:quiet}),40);
    for(const i of pending){
      if(fault)throw Error(fault);
      const line=all[i],from=performance.now();
      take={got:[],text:'',last:0,lastWord:0};
      send({type:'session.instructions.append',event_id:randomUUID(),delegation_id:null,content:`现在说这一句，一字不改：“${line}”`});
      while(!fault&&performance.now()-from<24000){
        const now=performance.now(), transcribed=clean(take.text), target=clean(line);
        // A pause in a multi-sentence take is not a handover to the next shot.
        if(take.last&&transcribed===target&&now-take.last>1450&&now-take.lastWord>1150)break;
        if(take.last&&transcribed!==target&&now-Math.max(take.last,take.lastWord)>4400)break;
        await pause(50)
      }
      if(fault)throw Error(fault);
      const {got,text,last}=take;take=null;
      if(!last||performance.now()-last<1400)throw Error('镜头 '+(i+1)+' 没收到完整发音，已保存此前录音。');
      const pcm=Buffer.concat(got);
      if(clean(text)!==clean(line)){
        const path=join(dir,'待核对-'+(i+1)+'.wav');
        exportClip(path,pcm);
        console.error('镜头 '+(i+1)+' 回传文字不一致，待核对：'+hide(text));
        if(clean(line).startsWith(clean(text)))throw Error('本镜未说完，已停在这里，防止余音进入下一镜。');
      }else{
        const seconds=exportClip(files[i],pcm);
        console.error('原工程配音通过，镜头 '+(i+1)+'，'+seconds.toFixed(2)+' 秒');
      }
      await pause(Math.max(0,pcm.length/2/RATE*1000-(performance.now()-from))+200)
    }
    if(files.some(f=>!existsSync(f)))throw Error('有未通过逐字核对的旁白，请查看提示，修订后只补录缺失部分。');
    done();
  }finally{clearInterval(pump);send({type:'session.close'});await pause(450);ws.close()}
}
main().then(()=>process.exit(0)).catch(e=>{console.error(hide(e.message));process.exit(1)});
