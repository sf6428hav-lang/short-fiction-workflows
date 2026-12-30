import {gateway} from './gateway.mjs'
import {start} from './server.mjs'
import {mkdtempSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
const {info}=gateway()
const allow=process.argv.includes('--send-once')
if(!allow||!info.enabled||!info.model||info.demo){
  console.log('未发送。请配置正式 HTTPS 网关、模型和密钥，并明确传入 --send-once。')
  process.exitCode=2
}else{
  const folder=mkdtempSync(join(tmpdir(),'dugao-live-'))
  const s=await start({port:0,folder})
  async function api(a,b){
    const r=await fetch(s.url+'/api/'+a,{method:'POST',headers:{'content-type':'application/json',origin:s.url},body:JSON.stringify(b)})
    if(!r.ok)throw Error('本机接口异常 '+a)
    return r.json()
  }
  try{
    let {p}=await api('new',{name:'虚构联调',entry:'idea'})
    const config={...p.nodes.idea.c,model:info.model,prompt:'{{input.脑洞}}'}
    const payload=()=>({pid:p.id,node:'idea',rev:p.rev})
    ;({p}=await api('config',{...payload(),config}))
    const draft=p.nodes.idea.d
    draft.fields.脑洞='虚构样稿。码头的钟只在周三敲响。请只回答“周三”。'
    ;({p}=await api('draft',{...payload(),draft}))
    const {id}=await api('prepare',payload())
    await api('start',{id,consent:true})
    let j
    do{await new Promise(r=>setTimeout(r,350));j=await api('job',{id})}while(['running','queued'].includes(j.status))
    const match=j.status==='succeeded'&&j.result.raw.includes('周三')
    if(match){
      ;({p}=await api('adopt',{...payload(),id}))
      ;({p}=await api('confirm',payload()))
    }
    console.log(JSON.stringify({timestamp:new Date(),id,status:j.status,model:j.result.model,http:j.result.http,usage:j.result.usage,finish:j.result.finish,match,confirmed:!!p.nodes.idea.ok,error:j.result.error},null,2))
    if(!match)process.exitCode=1
  }finally{await s.close()}
}
