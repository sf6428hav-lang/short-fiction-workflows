import {readFileSync} from 'node:fs'
import {requireThat as need} from './public/core.mjs'
export function gateway(env=process.env){
  let key='',url,model=env.DUGAO_MODEL?.trim()||''
  const demo=env.DUGAO_DEMO==='isolated-fixture'
  if(env.DUGAO_BASE_URL){
    url=new URL(env.DUGAO_BASE_URL.trim())
    need(!url.username&&!url.password&&!url.search&&!url.hash,'网关 URL 不能包含认证或参数')
    need(url.protocol==='https:'||(demo&&url.protocol==='http:'&&url.hostname==='127.0.0.1'),'正式接口须为 HTTPS')
    url.pathname=url.pathname.replace(/\/+$/,'')
    if(!url.pathname.endsWith('/chat/completions'))url.pathname=url.pathname.replace(/\/+$/,'')+'/chat/completions'
    key=(env.DUGAO_KEY_FILE?readFileSync(env.DUGAO_KEY_FILE,'utf8'):env[env.DUGAO_KEY_ENV||'DUGAO_API_KEY']||'').trim()
  }
  const info={enabled:!!(url&&key),host:url?.host||'',model,demo}
  const timeout=Number(env.DUGAO_TIMEOUT||240)*1000
  need(timeout>=1000&&timeout<=3600000,'DUGAO_TIMEOUT 应为 1 至 3600 秒')
  async function call(body,signal,checkpoint=()=>{}){
    need(info.enabled,'请先配置服务器网关及密钥')
    need(body.model,'请设置模型 ID')
    const timer=AbortSignal.timeout(timeout)
    let res,partial=''
    try{
      res=await fetch(url,{method:'POST',redirect:'manual',signal:AbortSignal.any([timer,signal]),
        headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:JSON.stringify(body)})
      if(!res.ok){
        await res.body?.cancel()
        return {status:'failed',http:res.status,error:'网关 HTTP '+res.status+'。请检查认证、路由、额度及参数。'}
      }
      let raw='',obj
      const decoder=new TextDecoder()
      const streaming=res.headers.get('content-type')?.includes('text/event-stream')
      if(streaming){
        let done=false,finish='',model='',usage={},last=0,bytes=0
        function consume(line){
          if(!line.startsWith('data:'))return
          const s=line.slice(5).trim()
          if(!s)return
          if(s==='[DONE]'){done=true;return}
          const chunk=JSON.parse(s)
          if(chunk.error)throw Error('模型返回错误')
          const item=chunk.choices?.[0]
          if(chunk.usage)usage=chunk.usage
          if(chunk.model)model=chunk.model
          if(item?.finish_reason)finish=item.finish_reason
          if(typeof item?.delta?.content==='string')partial+=item.delta.content
        }
        for await(const buf of res.body){
          bytes+=buf.length
          if(bytes>30000000||partial.length>2000000)throw Error('流式响应过大')
          raw+=decoder.decode(buf,{stream:true})
          const lines=raw.split(/\r?\n/)
          raw=lines.pop()
          for(const line of lines)consume(line)
          if(partial.includes(key))return {status:'failed',error:'服务回传敏感字段，已停止接收'}
          if(partial&&Date.now()-last>1000){
            checkpoint({http:res.status,raw:partial});last=Date.now()
          }
          if(done)break
        }
        consume(raw+decoder.decode())
        if(!done&&!finish)throw Error('响应中断')
        obj={choices:[{message:{content:partial},finish_reason:finish||'stop'}],model:model||body.model,usage}
      }else{
        for await(const buf of res.body){
          raw+=decoder.decode(buf,{stream:true})
          if(raw.length>6000000)return {status:'failed',http:res.status,error:'响应过大，请缩短单次输出'}
        }
        raw+=decoder.decode()
        try{obj=JSON.parse(raw)}catch{return {status:'failed',http:res.status,error:'未收到 Chat Completions JSON'}}
      }
      if(JSON.stringify(obj).includes(key))return {status:'failed',error:'服务回传敏感字段，已阻止保存'}
      const item=obj?.choices?.[0]
      let text=item?.message?.content
      if(Array.isArray(text))text=text.map(v=>v.text||'').join('')
      const usage=Object.fromEntries(['prompt_tokens','completion_tokens','total_tokens'].filter(k=>Number.isFinite(obj?.usage?.[k])).map(k=>[k,obj.usage[k]]))
      const finish=String(item?.finish_reason||'').slice(0,64)
      const r={http:res.status,usage,finish,model:String(obj?.model||body.model).slice(0,160)}
      if(typeof text!=='string'||!text.trim())return {...r,status:'failed',error:'无可用文本，请检查模型响应'}
      if(finish&&!['stop','STOP','end_turn'].includes(finish))return {...r,status:'partial',raw:text,error:'结束原因 '+finish+'，请核对残稿'}
      return {...r,status:'succeeded',raw:text}
    }catch{
      if(partial&&!partial.includes(key))return {status:'partial',raw:partial,error:'流式响应中断，仅保留已收到的部分。请核实账单。'}
      return {status:'unknown',error:(timer.aborted?'请求超时':'连接中断')+'，上游可能已计费，核对后再决定是否重试'}}
  }
  return {info,call}
}
