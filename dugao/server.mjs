import http from 'node:http'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {messages,kinds,version} from './prompts.mjs'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
const html=readFileSync(new URL('./app.html',import.meta.url))
const env=process.env
const validTask=(k,d)=>d&&typeof d==='object'&&(
 ['front','back'].includes(k)?d.lead?.trim()&&d.lock?.entries?.length===5&&d.lock.entries.every(v=>v.trim())&&(k!=='back'||d.front?.startsWith(d.lead+'\n\n')) :
 k==='locks'?d.lead?.trim():k==='dirs'?d.formula?.trim():k==='split'?d.books?.length===1:
 ['one','five'].includes(k)?d.idea?.trim()||d.books?.length>0&&d.books.length<=5:d.source?.trim())
export function makeServer(cfg={}){
 const mock=!!cfg.testOnly
 const base=(cfg.base||'').replace(/\/+$/,'')
 const model=cfg.model||'', token=cfg.key||''
 const enabled=Boolean(base&&model&&token)
 const port=Number(cfg.port||8831)
 let endpoint
 if(enabled){
   endpoint=new URL(base.endsWith('/chat/completions')?base:base+'/chat/completions')
   if(!(endpoint.protocol==='https:'||mock&&endpoint.hostname==='127.0.0.1')||endpoint.username||endpoint.password||endpoint.search||endpoint.hash)throw Error('请使用不含密钥和查询串的 HTTPS 网关 Base URL。')
 }
 const local='http://127.0.0.1:'+port,allowed=new Set([local,'http://localhost:'+port])
 if(cfg.origin){let u=new URL(cfg.origin);if(u.protocol!=='https:')throw Error('外部源须用 HTTPS');allowed.add(u.origin)}
 const results=new Map(),times=[];let active=0
 const brief={model:enabled?model:'未配置',host:endpoint?.host||'',enabled,mock,version}
 const server=http.createServer(async(req,res)=>{
 const reply=(code,j)=>{if(res.writableEnded||res.destroyed)return;res.writeHead(code,{'Content-Type':'application/json;charset=utf-8'});res.end(JSON.stringify(j))}
 const error=(code,msg)=>reply(code,{error:msg})
 res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('X-Frame-Options','DENY');res.setHeader('Referrer-Policy','no-referrer')
 if(![...allowed].some(x=>new URL(x).host===req.headers.host))return error(403,'主机不匹配')
 if(req.method==='GET'&&req.url==='/'){res.writeHead(200,{'Content-Type':'text/html;charset=utf-8'});return res.end(html)}
 if(req.method==='GET'&&req.url==='/api/config')return reply(200,brief)
 if(req.method==='GET'&&req.url==='/favicon.ico'){res.writeHead(204);return res.end()}
 if(!enabled)return error(503,'未配置模型网关。')
 if(req.method!=='POST'||req.url!=='/api/run')return error(404,'接口不存在')
 if(!allowed.has(req.headers.origin)||!req.headers['content-type']?.startsWith('application/json')||req.headers['x-dugao']!=='1')return error(403,'请从本站页面发起')
 try{
 let chunks=[],size=0
 for await(const buf of req){size+=buf.length;if(size>1200000)return error(413,'输入超过 1.2 MB，请分段。');chunks.push(buf)}
 let {id,k,input,temp,consent,target}=JSON.parse(Buffer.concat(chunks).toString())
 if(!consent||target!==brief.host+' / '+model)return error(409,'模型发生变化，请重新核对。')
 if(!kinds.includes(k)||!/^[a-z0-9-]{10,64}$/i.test(id)||!validTask(k,input))return error(400,'任务输入缺失')
 let hash=createHash('sha256').update(JSON.stringify([k,input,temp])).digest('hex')
 let now=Date.now()
 for(const [key,r] of results)if(now-r.when>1800000)results.delete(key)
 while(times.length&&times[0]<now-60000)times.shift()
 if(results.has(id)){
 let prev=results.get(id);if(prev.hash!==hash)return error(409,'同一任务编号的输入已更改。')
 return reply(...await prev.promise)
 }
 if(active>=2||times.length>=24)return error(429,'任务繁忙，请稍后手动重试。')
 active++;times.push(now)
 let ctrl=new AbortController(),timeout=setTimeout(()=>ctrl.abort(),Number(cfg.timeout||240)*1000)
 res.once('close',()=>{if(!res.writableEnded)ctrl.abort()})
 async function call(){
 try{
 let payload={model,messages:messages(k,input),stream:false}
 if(cfg.temperature!==false)payload.temperature=Math.min(2,Math.max(0,Number.isFinite(+temp)?+temp:.7))
 if(cfg.json)payload.response_format={type:'json_object'}
 if(cfg.limit)payload.max_tokens=Number(cfg.limit)
 let up=await fetch(endpoint,{method:'POST',redirect:'error',signal:ctrl.signal,headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify(payload)})
 if(!up.ok)return [502,{error:'网关返回 HTTP '+up.status+'。请检查地址、模型权限与配额。未自动重试。'}]
 let body=await up.json(),raw=body.choices?.[0]?.message?.content
 if(Array.isArray(raw))raw=raw.map(r=>r.text||'').join('')
 if(typeof raw!=='string'||!raw.trim()||raw.includes(token))return [502,{error:'网关未返回可用文本。'}]
 if(body.choices[0].finish_reason==='length')return [422,{error:'输出截断，未覆盖已有稿件。',partial:raw.slice(0,40000)}]
 try{
 let parsed=JSON.parse(raw.trim().replace(/^```(?:json)?\s*/i,'').replace(/\s*```$/,''))
 if(!Object.hasOwn(parsed,'result'))throw Error()
 if(JSON.stringify(parsed).includes(token))throw Error()
 return [200,{result:parsed.result,version,usage:{prompt:body.usage?.prompt_tokens,completion:body.usage?.completion_tokens}}]
 }catch{return [422,{error:'返回格式不符，已保留片段。',partial:raw.slice(0,40000)}]}
 }catch{return [502,{error:ctrl.signal.aborted?'请求超时或已中断，请先核实网关账单。':'无法读取网关响应，未自动重试。'}]}
 finally{clearTimeout(timeout);active--}
 }
 if(results.size>=50)results.delete(results.keys().next().value)
 let promise=call();results.set(id,{promise,hash,when:now})
 reply(...await promise)
 }catch{error(400,'请求格式有误')}
 })
 return server
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const port=Number(env.DUGAO_PORT||8831)
 const key=env.DUGAO_KEY_FILE?readFileSync(env.DUGAO_KEY_FILE,'utf8').trim():env[env.DUGAO_KEY_ENV||'DUGAO_API_KEY']
 const s=makeServer({base:env.DUGAO_BASE_URL,key,model:env.DUGAO_MODEL,port,origin:env.DUGAO_PUBLIC_ORIGIN,temperature:env.DUGAO_TEMPERATURE!=='off',json:env.DUGAO_JSON==='on',timeout:env.DUGAO_TIMEOUT,limit:env.DUGAO_MAX_TOKENS})
 s.listen(port,'127.0.0.1',()=>console.log('渡稿 · http://127.0.0.1:'+port+' · '+(env.DUGAO_BASE_URL&&env.DUGAO_MODEL&&key?'网关已配置，待作者授权':'未配置接口，不会发起调用')))
}
