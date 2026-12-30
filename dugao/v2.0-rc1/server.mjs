import {createServer} from 'node:http'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync,mkdirSync} from 'node:fs'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {gateway} from './gateway.mjs'
import {project,flow,uuid,date,resolve,fresh,change,saveDraft,confirm,prepare,matches,unpack,same} from './engine.mjs'
import {requireThat as need,inspect} from './public/core.mjs'

const dir=fileURLToPath(new URL('.',import.meta.url))
const files={'/':['index.html','text/html'],'/app.mjs':['app.mjs','text/javascript'],'/core.mjs':['core.mjs','text/javascript'],'/style.css':['style.css','text/css']}
const json=JSON.stringify
const busy=new Set(['queued','running'])
export async function start({port=Number(process.env.DUGAO_PORT||8831),folder=process.env.DUGAO_DATA||join(dir,'data'),env=process.env,seed}={}){
  const {info,call}=gateway(env)
  mkdirSync(folder,{recursive:true,mode:0o700})
  const db=new DatabaseSync(join(folder,'studio.sqlite'))
  db.exec(`PRAGMA journal_mode=WAL;PRAGMA synchronous=FULL;PRAGMA busy_timeout=4000;
    CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT,entry TEXT,updated TEXT,body TEXT);
    CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,id TEXT UNIQUE,pid TEXT,node TEXT,kind TEXT,v INT,ts TEXT,body TEXT);
    CREATE INDEX IF NOT EXISTS bypid ON events(pid,seq);
    CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY,type TEXT,title TEXT,text TEXT,ts TEXT);
    CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,pid TEXT,node TEXT,ts TEXT,updated TEXT,status TEXT,audit INT,v INT,model TEXT,snapshot TEXT,result TEXT);
    CREATE INDEX IF NOT EXISTS queue ON jobs(status,ts);`)
  const row=(sql,...v)=>db.prepare(sql).get(...v)
  const all=(sql,...v)=>db.prepare(sql).all(...v)
  const run=(sql,...v)=>db.prepare(sql).run(...v)
  function tx(fn){db.exec('BEGIN IMMEDIATE');try{let out=fn();db.exec('COMMIT');return out}catch(e){db.exec('ROLLBACK');throw e}}
  function get(id){
    let t=row('SELECT body FROM projects WHERE id=?',id)
    need(t,'作品不存在');return JSON.parse(t.body)
  }
  function write(p){
    p.rev++
    run('INSERT OR REPLACE INTO projects VALUES(?,?,?,?,?)',p.id,p.name,p.entry,date(),json(p))
    return view(p)
  }
  function event(p,id,kind){
    const n=p.nodes[id]
    run('INSERT INTO events(id,pid,node,kind,v,ts,body) VALUES(?,?,?,?,?,?,?)',kind==='确认'?n.ok.id:uuid(),p.id,id,kind,n.v,date(),json(n))
  }
  function create(p){
    for(const id of p.path)event(p,id,'初始')
    return write(p)
  }
  function view(p){
    return {p,states:resolve(p),jobs:all('SELECT id,node,status,ts,updated,audit,v,model FROM jobs WHERE pid=? AND status<>? ORDER BY rowid DESC',p.id,'prepared')}
  }
  function assets(){return all('SELECT * FROM assets ORDER BY rowid DESC')}
  function asset(a){
    need(['kb','material'].includes(a.type)&&a.title?.trim()&&a.text?.trim(),'资料名称和内容不能为空')
    const id='a'+uuid()
    run('INSERT INTO assets VALUES(?,?,?,?,?)',id,a.type,a.title,a.text,date())
    return id
  }
  if(seed&&info.demo&&!row('SELECT id FROM projects LIMIT 1'))tx(()=>seed({create,asset,project,change,saveDraft,resolve}))
  function job(id){
    const j=row('SELECT * FROM jobs WHERE id=?',id)
    need(j,'任务不存在')
    j.snapshot=JSON.parse(j.snapshot);j.result=JSON.parse(j.result)
    return j
  }
  function status(j,s,r={}){
    run('UPDATE jobs SET status=?,updated=?,result=? WHERE id=?',s,date(),json(r),j.id)
  }
  let worker=null,closed=false
  async function pump(){
    if(closed||worker)return
    const first=row("SELECT id FROM jobs WHERE status='queued' ORDER BY rowid LIMIT 1")
    if(!first)return
    const j=job(first.id),ac=new AbortController()
    if(!info.enabled||info.host!==j.snapshot.host||info.demo!==j.snapshot.demo||!matches(get(j.pid),j.snapshot)){
      status(j,'failed',{error:'启动时配置或草稿变化，请重新核对后发送'})
      return setImmediate(pump)
    }
    worker={id:j.id,ac};status(j,'running')
    try{
      const r=await call(j.snapshot.body,ac.signal,partial=>{
        if(!closed&&!ac.signal.aborted)status(j,'running',partial)
      })
      if(!closed&&job(j.id).status==='running'){
        if(r.status==='succeeded'){
          try{r.output=unpack(j.snapshot,r.raw)
            if(!j.audit){
              const d={...j.snapshot.draft,data:r.output,skip:false,ticks:[],manual:[],pick:0}
              const check=inspect(j.snapshot.config,d,j.snapshot.input)
              r.check={n:check.n,structural:check.structural,issues:check.issues}
            }
          }catch(e){r.status='invalid';r.error=e.message}
        }
        status(j,r.status,r)
      }
    }catch{if(!closed&&job(j.id).status==='running')status(j,'unknown',{error:'运行中断，请核实账单'})}
    finally{worker=null;if(!closed)setImmediate(pump)}
  }
  function api(a,b){
    if(a==='home')return {info,entries:flow.entries,projects:all('SELECT id,name,entry,updated FROM projects ORDER BY updated DESC'),assets:assets()}
    if(a==='asset'){asset(b);return assets()}
    if(a==='new')return create(project(b.name,b.entry))
    if(a==='job')return job(b.id)
    if(a==='start'||a==='cancel'){
      const j=job(b.id)
      if(a==='start'&&j.status==='prepared'){
        need(b.consent===true&&matches(get(j.pid),j.snapshot)&&info.host===j.snapshot.host&&info.demo===j.snapshot.demo,'草稿或配置已改变，请重新预览')
        need(!row("SELECT id FROM jobs WHERE pid=? AND node=? AND status in ('queued','running')",j.pid,j.node),'此节点已有任务运行')
        status(j,'queued');setImmediate(pump)
      }
      if(a==='cancel'&&(busy.has(j.status)||j.status==='prepared')){
        status(j,'cancelled',{...j.result,error:j.status==='running'?'已停止等待，服务商可能已计费':'已取消，未发送'})
        if(worker?.id===j.id)worker.ac.abort()
      }
      return {id:j.id,status:job(j.id).status}
    }
    const p=get(b.pid)
    if(a==='open')return view(p)
    if(a==='jobs')return view(p).jobs
    if(a==='recover'){
      const j=job(b.id),s=j.snapshot
      need(j.pid===p.id&&s.seq,'不能恢复该任务')
      const copy=project(p.name.slice(0,75)+' · 任务副本',p.entry)
      const saved=all('SELECT node,body FROM events WHERE seq IN (SELECT MAX(seq) FROM events WHERE pid=? AND seq<=? GROUP BY node)',p.id,s.seq)
      for(const rec of saved)copy.nodes[rec.node]=JSON.parse(rec.body)
      need(matches(copy,s),'历史版本不完整')
      create(copy)
      const key=uuid()
      run('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?)',key,copy.id,j.node,j.ts,date(),busy.has(j.status)?'unknown':j.status,j.audit,j.v,j.model,json({...s,seq:row('SELECT MAX(seq) AS seq FROM events WHERE pid=?',copy.id).seq}),json({...j.result,sourceJob:j.id}))
      return view(copy)
    }
    if(a==='history')return all("SELECT id,node,kind,v,ts FROM events WHERE pid=? ORDER BY seq DESC",p.id)
    if(['restore','read','fork'].includes(a)){
      const e=row('SELECT * FROM events WHERE pid=? AND id=?',p.id,b.event)
      need(e,'记录不存在')
      const s=JSON.parse(e.body)
      if(a==='read')return s
      if(a==='fork'){
        const copy=project(p.name.slice(0,80)+' · 副本',p.entry)
        for(const rec of all('SELECT node,body FROM events WHERE seq IN (SELECT MAX(seq) FROM events WHERE pid=? AND seq<=? GROUP BY node)',p.id,e.seq))copy.nodes[rec.node]=JSON.parse(rec.body)
        return create(copy)
      }
      need(e.node===b.node,'该版本来自其他节点')
      b.saved=s
    }
    need(b.rev===p.rev,'其他窗口已保存新版本。请先复制当前修改，再刷新页面。')
    const id=b.node,n=p.nodes[id]
    const checkKB=c=>need(c.kb?.every(key=>row("SELECT id FROM assets WHERE id=? AND type='kb'",key)),'未找到知识库，请重新关联')
    if(a==='pack'){
      need(b.pack?.format==='dugao-config/1'&&b.pack.entry===p.entry,'请选择相同入口的配置包')
      for(const [key,patch] of Object.entries(b.pack.nodes)){
        need(p.path.includes(key),'不识别节点 '+key)
        const old=p.nodes[key].c
        const next={...old,...patch}
        checkKB(next)
        if(change(p,key,next))event(p,key,'导入配置')
      }
      return write(p)
    }
    need(p.path.includes(id),'不识别节点')
    const r=resolve(p)[id]
    if(a==='prepare'){
      const s=prepare(p,id,!!b.audit,assets(),info),jid=uuid()
      s.seq=row('SELECT MAX(seq) AS seq FROM events WHERE pid=?',p.id).seq
      run('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?)',jid,p.id,id,date(),date(),'prepared',+s.audit,n.v,s.body.model,json(s),'{}')
      return {id:jid,...s}
    }
    if(a==='config'){
      checkKB(b.config)
      if(!change(p,id,b.config))return view(p)
      event(p,id,'配置')
    }else if(a==='draft'){
      if(same(n.d,b.draft))return view(p)
      saveDraft(n,b.draft,r)
      event(p,id,'草稿')
    }else if(a==='confirm'){
      need(!r.ready,'已确认，无新修改')
      confirm(p,id);event(p,id,'确认')
    }else if(a==='rebase'){
      need(!r.missing.length,'请先确认上游')
      n.base=r.refs;n.d=fresh(n.c);n.dirty=true
      event(p,id,'重新交接')
    }else if(a==='restore'){
      const s=b.saved
      checkKB(s.c)
      change(p,id,s.c)
      if(!b.configOnly){
        n.d=s.d;n.base=s.base;n.dirty=true
      }
      event(p,id,b.configOnly?'恢复配置':'恢复草稿')
    }else if(a==='adopt'){
      const j=job(b.id),s=j.snapshot
      need(j.pid===p.id&&j.node===id&&!s.audit,'该结果不能回填至本节点')
      need(matches(p,s),'草稿、配置或上游已变化。可从历史查看原结果，不能直接覆盖。')
      need(j.status==='succeeded'||(['partial','invalid'].includes(j.status)&&typeof b.repaired==='string'),'此任务没有可用结果')
      const data=b.repaired===undefined?j.result.output:unpack(s,b.repaired)
      saveDraft(n,{...n.d,data,source:j.id,pick:0,skip:false,ticks:[],manual:[]},r)
      n.base=r.refs;event(p,id,'载入结果')
    }else if(a==='revision'){
      const target=p.nodes[b.target]
      need(target&&n.ok&&r.ready&&p.path.indexOf(b.target)<p.path.indexOf(id)&&target.c.kind==='text'&&r.refs[b.target]===target.ok?.id,'原稿版本已改变，无法采纳')
      need(b.before&&target.d.data.split(b.before).length===2&&typeof b.after==='string','请提供在原稿中唯一出现的原句')
      saveDraft(target,{...target.d,data:target.d.data.replace(b.before,()=>b.after),manual:[]},resolve(p)[b.target])
      event(p,b.target,'采纳修订')
    }else throw Error('不存在此操作')
    return write(p)
  }
  const server=createServer(async(req,res)=>{
    res.setHeader('Cache-Control','no-store')
    res.setHeader('X-Content-Type-Options','nosniff')
    res.setHeader('Content-Security-Policy',"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
    const reply=(code,x)=>{res.writeHead(code,{'Content-Type':'application/json; charset=utf-8'});res.end(json(x))}
    try{
      const host=req.headers.host
      need(['127.0.0.1','localhost'].some(h=>host===h+':'+server.address().port),'访问地址无效')
      if(req.method==='GET'&&Object.hasOwn(files,req.url)){
        const [file,type]=files[req.url],data=readFileSync(join(dir,'public',file))
        res.writeHead(200,{'Content-Type':type+'; charset=utf-8'});return res.end(data)
      }
      if(req.method!=='POST'||!/^\/api\/[a-z]+$/.test(req.url))return reply(404,{error:'无此页面'})
      if(req.headers.origin!=='http://'+host||req.headers['content-type']!=='application/json')return reply(403,{error:'请从本站发起请求'})
      let parts=[],length=0
      for await(const chunk of req){length+=chunk.length;need(length<=12582912,'提交不能超过 12 MB');parts.push(chunk)}
      let body
      try{body=JSON.parse(Buffer.concat(parts).toString())}catch{throw Error('请求格式错误')}
      const a=req.url.slice(5)
      const result=tx(()=>api(a,body))
      reply(a==='start'?202:200,result)
    }catch(e){reply(400,{error:e.code?'存储或服务异常，未完成操作':e.message})}
  })
  await new Promise((yes,no)=>server.once('error',no).listen(port,'127.0.0.1',yes))
  for(const {id} of all("SELECT id FROM jobs WHERE status='running'")){
    const j=job(id)
    status(j,j.result.raw?'partial':'unknown',{...j.result,error:'服务重启，结果未确认。请核实网关账单，不会自动重试。'})
  }
  run("DELETE FROM jobs WHERE status='prepared'")
  setImmediate(pump)
  return {url:'http://127.0.0.1:'+server.address().port,close:async()=>{
    closed=true;worker?.ac.abort()
    await new Promise(r=>server.close(r));db.close()
  }}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  start().then(s=>console.log('渡稿 · 本机工作台 '+s.url)).catch(()=>{console.error('启动失败，请检查端口、数据目录和网关配置。');process.exitCode=1})
}
