import {createServer} from 'node:http'
import {randomUUID} from 'node:crypto'
import {setTimeout as wait} from 'node:timers/promises'
import {project,change} from '../engine.mjs'
export const material=[
  {title:'寄往周三的明信片',text:'星期二，江禾在旧码头捡到一张明信片。\n\n收信人是明天的她。背面只有五个字，别上末班船。'},
  {title:'灯塔的影子',text:'退潮后，废弃的灯塔在水底投下一道光。守塔人沿着光走了三里，迎面碰见十岁的自己。'},
  {title:'雨夜失物招领',text:'丢伞的人把半张船票放在柜台上。他说，昨晚下的雨全在这张票里。'}
]
export const knowledge={title:'虚构港区地名册',text:'南岸旧渡口，北岸月牙湾。'}
export const lead='我收到了一张明天寄来的船票。\n\n「请把昨天还给我。」'
export const chapters=['清晨五点，售票窗里亮起一盏小灯。','我把那张船票贴到玻璃上。','售票员低头找了一会儿，递来一张旧照片。','照片里，父亲正在甲板上朝我摆手。','我赶到码头时，船上的钟往回走了一格。','船长把一串钥匙递给了我。','最小的那把，刚好能开父亲的木箱。','箱底放着一摞没有寄出的家书。','我坐在甲板上，把那些信一封封读完。','汽笛响过，我把最后一封信投进了信箱。'].map((v,i)=>'第'+(i+1)+'章\n'+v)
export const cmd=id=>'fixture/'+id
export function configure(p,kb){
  for(const id of p.path){
    const c={...p.nodes[id].c,system:cmd(id),prompt:'{{input}}',model:'fixture-writer',kb:id==='front'?[kb]:[],audit:'fixture/audit\n{{output}}',auditModel:'fixture-check'}
    change(p,id,c)
  }
  return p
}
export function seed({create,asset}){
  const kb=asset({type:'kb',...knowledge})
  for(const m of material)asset({type:'material',...m})
  create(configure(project('明日船票 · 直接脑洞','idea'),kb))
  create(configure(project('灯塔来信 · 多篇叠梗','multi'),kb))
  create(configure(project('潮汐邮差 · 单篇对标','single'),kb))
}
function answer(id,input){
  if(id==='split')return '时间　星期二\n地点　旧码头\n物件　来自明天的明信片'
  if(['directions','plans','options','ideas'].includes(id))return Array.from({length:input.size},(_,i)=>({
    title:['潮汐邮差','船票背面','借来的灯塔','旧船坞','迟到一日'][i],notes:'虚构附表 '+(i+1),
    text:['我在码头替人寄信，邮费是一段昨天。',lead,'我租了一座只在夜里出现的灯塔。','退潮后，船坞里多了一扇门。','我的钟比全城慢了整整一天。'][i]}))
  if(id==='locks')return ['船票','时间','渡口','收件人','归还物'].map((title,i)=>({title,source:'虚构摘录 '+(i+1),text:['旧船票','周三','南岸','江禾','昨日的信'][i]}))
  if(id==='front')return chapters.slice(0,4)
  if(id==='back')return chapters.slice(4)
  if(id==='review')return '原句「清晨五点，售票窗里亮起一盏小灯。」\n建议「五点整，售票窗亮了。」\n原因　时间已由钟声交代。'
  if(id==='analysis')return '虚构拆解报告 · 第一章「售票窗」'
  if(id==='improve')return '虚构迭代建议 · 核对时间。'
  if(id==='audit')return '虚构自检报告 · 仅用于回传验证。'
  if(id==='wrap')return {payload:{result:'改用输出路径后的虚构文本'}}
  if(id==='bad')return '{incomplete'
  if(id==='truncated')return '残稿'
  return '本地虚构模型回传。'
}
export async function fixture(delay=65){
  const key=randomUUID(),calls=[]
  const srv=createServer(async(req,res)=>{
    if(req.url!=='/v1/chat/completions'||req.headers.authorization!=='Bearer '+key){res.writeHead(401);return res.end()}
    let raw=''
    for await(const part of req)raw+=part
    let body=JSON.parse(raw);calls.push(body)
    const id=body.messages[0].content.split('\n')[0].split('/')[1]
    if(id==='error'){res.writeHead(429);return res.end('secret '+key)}
    if(id==='disconnect'){req.socket.destroy();return}
    await wait(id==='slow'?1800:delay)
    let input={}
    try{input=JSON.parse(body.messages.at(-1).content.split('\n\n{')[0])}catch{}
    let msg=answer(id,input)
    if(typeof msg!=='string')msg=JSON.stringify(msg)
    res.setHeader('Content-Type','application/json')
    res.end(JSON.stringify({model:body.model,choices:[{finish_reason:id==='truncated'?'length':'stop',message:{content:msg}}],usage:{prompt_tokens:8,completion_tokens:12,total_tokens:20}}))
  })
  await new Promise(r=>srv.listen(0,'127.0.0.1',r))
  const env={DUGAO_BASE_URL:'http://127.0.0.1:'+srv.address().port+'/v1',DUGAO_API_KEY:key,DUGAO_MODEL:'fixture-default',DUGAO_DEMO:'isolated-fixture'}
  return {env,calls,close:()=>new Promise(r=>{srv.close(r);srv.closeAllConnections()})}
}
