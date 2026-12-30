import {readFileSync} from 'node:fs'
import {randomUUID} from 'node:crypto'
import {clone,fmt,requireThat as need,parse,inspect,normalize,validate,blank,getAt,render} from './public/core.mjs'
export const flow=JSON.parse(readFileSync(new URL('workflow.json',import.meta.url),'utf8'))
export const uuid=randomUUID
export const date=()=>new Date().toISOString()
export const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
export function fresh(c){
  return {fields:Object.fromEntries(c.fields.map(k=>[k,''])),material:[],data:blank(c),pick:0,ticks:[],manual:[],skip:false,source:''}
}
export function project(name,entry){
  need(Object.hasOwn(flow.entries,entry),'未知入口')
  need(typeof name==='string'&&name.trim()&&name.length<100,'请填写作品名')
  const path=flow.entries[entry].path.concat(flow.common)
  const nodes={}
  for(const id of path){
    const c=normalize(flow.nodes[id])
    c.inputs=Object.fromEntries(Object.entries(c.inputs).map(([k,v])=>[k,v.replace('$lead',path.at(-flow.common.length-1))]))
    validate(c,path.slice(0,path.indexOf(id)))
    nodes[id]={c,v:1,d:fresh(c),ok:null,dirty:false,base:null}
  }
  return {id:uuid(),name,entry,path,nodes,rev:0,created:date()}
}
export function resolve(p){
  let states={}
  for(const id of p.path){
    const n=p.nodes[id],bound={},refs={},missing=[]
    for(const required of flow.dependencies?.[id]||[]){
      const key=required==='$lead'?p.path.at(-flow.common.length-1):required
      if(!states[key]?.ready)missing.push(key)
      else refs[key]=p.nodes[key].ok.id
    }
    for(const [key,path] of Object.entries(n.c.inputs)){
      const [parent,...parts]=path.split('.')
      const src=p.nodes[parent], value=getAt(src.ok?.out,parts.join('.'))
      if(!states[parent]?.ready||value===undefined)missing.push(parent)
      else{bound[key]=value;refs[parent]=src.ok.id}
    }
    const changed=n.base&&!same(n.base,refs)
    const stale=!!(changed&&!missing.length)
    const blocked=missing.length>0||stale
    states[id]={bound,refs,missing:[...new Set(missing)],stale,
      ready:!!(n.ok&&!blocked&&!n.dirty&&same(n.ok.refs,refs)),blocked}
  }
  return states
}
export function change(p,id,c){
  const n=p.nodes[id]
  validate(c,p.path.slice(0,p.path.indexOf(id)))
  if(same(n.c,c))return false
  const shape=['kind','size','path'].some(k=>n.c[k]!==c[k])||!same(c.columns,n.c.columns)
  const old=n.d
  n.c=c;n.v++
  n.d=shape?fresh(c):clone(old)
  n.d.fields=Object.fromEntries(c.fields.map(k=>[k,old.fields[k]||'']))
  n.d.material=old.material
  n.d.manual=[]
  n.d.ticks=[]
  if(shape)n.base=null
  if(n.ok)n.dirty=true
  return true
}
export function saveDraft(n,d,state){
  need(d&&typeof d==='object'&&Array.isArray(d.material)&&d.material.every(u=>typeof u.title==='string'&&typeof u.text==='string'&&u.text.trim())&&Array.isArray(d.ticks)&&Array.isArray(d.manual),'草稿结构错误')
  need(n.c.fields.every(k=>typeof d.fields[k]==='string'),'输入字段缺失')
  if(['chapters','choice','locks'].includes(n.c.kind)){
    need(Array.isArray(d.data)&&d.data.length===n.c.size,'输出结构与节点不符')
    need(d.data.every(x=>n.c.kind==='chapters'?typeof x==='string':typeof x?.text==='string'),'单项内容格式不符')
    if(n.c.kind==='choice')need(Number.isInteger(d.pick)&&d.pick>=0&&d.pick<d.data.length,'请选择有效方案')
  }else need(typeof d.data==='string','需要文本输出')
  if(!same(n.d,d)){
    if(!n.base&&!state.missing.length)n.base=state.refs
    if(!same(d.data,n.d.data)||!same(d.fields,n.d.fields)||!same(d.material,n.d.material)||d.pick!==n.d.pick||d.skip!==n.d.skip){
      if(same(d.manual,n.d.manual))d.manual=[]
      if(n.c.kind==='locks')d.data.forEach((item,i)=>{if(n.d.ticks[i]&&!same(item,n.d.data[i]))d.ticks[i]=false})
    }
    n.d=clone(d);n.dirty=true
  }
}
export function confirm(p,id){
  const n=p.nodes[id],state=resolve(p)[id]
  need(!state.blocked,'上游未确认或版本改变，请重新交接')
  const result=inspect(n.c,n.d,state.bound)
  need(!result.blocks.length,result.blocks.slice(0,4).join(' / '))
  const {text,data,selected,fields}=result
  n.ok={id:uuid(),v:n.v,when:date(),refs:state.refs,out:{text,data,selected,fields},report:{count:result.n,warnings:result.issues},skipped:!!(n.c.optional&&n.d.skip)}
  n.base=state.refs;n.dirty=false
  return n.ok
}
export function prepare(p,id,audit,assets,info){
  const n=p.nodes[id],c=n.c,d=n.d,state=resolve(p)[id]
  need(!state.blocked,'先核对上游稿件')
  need(info.enabled,'网关未配置。可手动填写输出并确认。')
  if(c.materials)need(d.material.length>=c.materials[0]&&d.material.length<=c.materials[1],'请核对素材数量')
  const model=(audit?c.auditModel:'').trim()||c.model.trim()||info.model
  need(model,'请填写模型 ID')
  const knowledge=c.kb.map(key=>{
    const k=assets.find(asset=>asset.id===key&&asset.type==='kb')
    need(k,'缺少指定知识库，请重新关联')
    return k
  })
  const input={...state.bound,...d.fields}
  if(c.materials)input.materials=d.material
  if(c.kind==='choice')input.size=c.size
  const vars={input,knowledge:knowledge.map(({title,text})=>({title,text})),size:c.size,start:c.start}
  if(audit){
    vars.output=inspect(c,d,state.bound).text
    need(vars.output?.trim(),'没有待检输出')
    need(c.audit.trim()&&/\{\{\s*output\s*\}\}/u.test(c.audit),'自检模板须包含 {{output}}')
  }else need(c.system.trim()||c.prompt.trim(),'当前节点没有提示词，请导入或填写')
  const messages=[]
  if(!audit&&c.system.trim())messages.push({role:'system',content:render(c.system,vars)})
  let content=render(audit?c.audit:c.prompt,vars)
  if(!audit&&!c.prompt.trim())content=fmt(input)
  if(knowledge.length&&!/\{\{\s*knowledge(?:\.|\s*\}\})/u.test(audit?c.audit:c.system+'\n'+c.prompt))
    content+='\n\n'+fmt({knowledge:vars.knowledge})
  messages.push({role:'user',content})
  const body={model,messages,...c.params,stream:c.stream}
  need(JSON.stringify(body).length<=1500000,'请求过大，请减少素材')
  return {node:id,version:n.v,config:c,refs:state.refs,draft:d,knowledge,input,body,audit,host:info.host,demo:info.demo}
}
export function unpack(snapshot,raw){
  if(snapshot.audit)return raw
  return parse(raw,snapshot.config)
}
export function matches(p,s){
  const n=p.nodes[s.node],r=resolve(p)[s.node]
  return !r.blocked&&n.v===s.version&&same(r.refs,s.refs)&&same(n.d,s.draft)
}
