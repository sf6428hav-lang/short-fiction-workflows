import {makeServer} from './server.mjs'
import {kinds,messages} from './prompts.mjs'
import http from 'node:http'
import assert from 'node:assert/strict'
import {randomUUID} from 'node:crypto'
const key=randomUUID(),model='gemini-fixture-local',port=19283,mp=19284,origin='http://127.0.0.1:'+port
let counts={},seen=[],bad=false
const label=s=>[s,'测试字段'+s]
function answer(k,a){
 let table=Array.from({length:14},(_,i)=>label('栏'+i))
 if(k==='split')return table.slice(0,11)
 if(k==='dirs')return Array.from({length:3},(_,i)=>['目标'+i,'改法','梗概','情绪','开场'])
 if(k==='one'||k==='five')return Array.from({length:a.count},(_,i)=>({title:'候选'+i,lead:'我在海边等船。'+(a.idea||'')+'\n只剩第'+i+'封信。',rows:[...table,label(i+'叠梗')],rule:'只剩第'+i+'封信。'}))
 if(k==='locks')return Array.from({length:5},(_,i)=>({s:'设定'+i}))
 if(k==='front'||k==='back')return Array.from({length:k==='front'?4:6},(_,i)=>'第'+(i+(k==='front'?1:5))+'章 小标题\n门开了。')
 if(k==='analysis')return {selling:'卖点',end:'总结',chapters:a.chapters.map(s=>({quote:s.slice(-3),rows:table.slice(0,9)}))}
 if(k==='tips')return '编辑建议 '+counts[k]
 return {reason:'试改',before:a.source.trim().split('\n')[0],after:'我等了一艘船。'}
}
const ms=http.createServer(async(req,res)=>{
 let chunks=[];for await(let buf of req)chunks.push(buf)
 let {messages:arr,model:m}=JSON.parse(Buffer.concat(chunks).toString())
 if(req.url!=='/v1/chat/completions'||req.headers.authorization!=='Bearer '+key||m!==model){bad=true;res.writeHead(400);return res.end()}
 let k=kinds.find(t=>messages(t,{source:''})[0].content===arr[0].content),arg=JSON.parse(arr[1].content)
 counts[k]=(counts[k]||0)+1;seen.push(k)
 if(arg.source==='ERR'){res.writeHead(429);res.end(key);return}
 let result=answer(k,arg)
 let content=arg.source==='BROKEN'?'{"wrong"':JSON.stringify({result})
 res.end(JSON.stringify({choices:[{message:{content}}]}))
})
const host=makeServer({port,testOnly:true,base:'http://127.0.0.1:'+mp+'/v1',key,model})
for(let srv of [ms,host])await new Promise(r=>srv.listen(srv===ms?mp:port,'127.0.0.1',r))
try{
 let cfg=await (await fetch(origin+'/api/config')).text();assert(!cfg.includes(key));assert(!cfg.includes('api_key'))
 let raw=await (await fetch(origin)).text();assert(!raw.includes(key));let id=randomUUID()
 async function send(q,orig=origin){
 let r=await fetch(origin+'/api/run',{method:'POST',headers:{'content-type':'application/json',origin:orig,'x-dugao':'1'},body:JSON.stringify({k:'review',input:{source:'测试正文'},id,consent:true,target:'127.0.0.1:'+mp+' / '+model,...q})});let text=await r.text();assert(!text.includes(key));return r.status}
 assert.equal(await send({consent:false}),409)
 assert.equal(await send({},'https://invalid.example'),403)
 assert.equal(await send({}),200);assert.equal(await send({}),200);assert.equal(counts.review,1)
 assert.equal(await send({input:{source:'改了一次'}}),409)
 assert.equal(await send({id:randomUUID(),input:{source:'ERR'}}),502)
 assert.equal(await send({id:randomUUID(),input:{source:'BROKEN'}}),422)
 assert.equal(await send({k:'detect',id:randomUUID()}),400)
 assert.equal(bad,false)
 console.log('PASS 密钥隔离、模型转发、来源与确认拦截、同键去重、异常回包、检测禁用')
 if(process.argv.includes('--browser')){
 const {createRequire}=await import('node:module')
 const require=createRequire(import.meta.url)
 const go=require('./adapter.cjs');await go(origin)
 for(let k of kinds)assert(seen.includes(k),'未覆盖 '+k)
 assert.equal(bad,false)
 console.log('PASS 网关版界面所有生成类型 '+[...new Set(seen)].join(', '))
 }
}finally{host.close();ms.close()}
