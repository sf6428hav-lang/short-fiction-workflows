// Shared, deterministic workflow primitives. No prompt catalogue or scoring model.
export const clone = structuredClone
export const fmt = x => typeof x==='string' ? x : JSON.stringify(x,null,2)
export function requireThat(ok,msg){if(!ok) throw new Error(msg)}
const need=requireThat
export function getAt(o,path){
  if(!path)return o
  for(const s of path.split('.')){
    if(o==null||!Object.hasOwn(o,s)) return undefined
    o=o[s]
  }
  return o
}
export function count(t,unit='compact'){
  if(unit==='han')return (t.match(/\p{Script=Han}/gu)||[]).length
  return Array.from(unit==='all'?t:t.replace(/\s/gu,'')).length
}
export function normalize(cfg){
  return {system:'',prompt:'',model:'',stream:false,params:{},kb:[],inputs:{},columns:{},fields:[],kind:'text',size:1,start:1,path:'',prefix:'',checks:{},audit:'',auditModel:'',...cfg}
}
const obj=x=>x&&typeof x==='object'&&!Array.isArray(x)
const str=x=>typeof x==='string'
const key=x=>str(x)&&/^[\p{L}_][\p{L}\p{N}_-]{0,59}$/u.test(x)&&!['constructor','prototype','__proto__'].includes(x)
const int=(v,min=0,max=2000000)=>Number.isInteger(v)&&v>=min&&v<=max
export function validate(c,prior){
  need(obj(c)&&str(c.name)&&c.name.trim()&&['text','json','choice','chapters','locks'].includes(c.kind),'节点名称或输出格式有误')
  need(['system','prompt','model','audit','auditModel','path','prefix'].every(k=>str(c[k])),'请检查模板与模型')
  need(typeof c.stream==='boolean','接收方式无效')
  need(Array.isArray(c.kb)&&c.kb.every(key),'知识库关联无效')
  need(obj(c.inputs)&&Array.isArray(c.fields)&&Object.values(c.inputs).every(str),'输入绑定有误')
  let names=[...Object.keys(c.inputs),...c.fields]
  need(names.every(key)&&names.length===new Set(names).size,'字段名需要唯一，请使用中英文、数字及下划线')
  for(const src of Object.values(c.inputs)){
    let [id,part]=src.split('.')
    need(prior.includes(id)&&['text','data','selected','fields'].includes(part),'只能绑定上游节点的 text / data / selected / fields，错误来源 '+src)
  }
  need(!c.prefix||Object.hasOwn(c.inputs,c.prefix),'前缀请选择绑定的输入名')
  need(int(c.size,1,100)&&int(c.start,0,9999),'数量须为 1～100，起始序号须为 0～9999')
  if(c.materials)need(Array.isArray(c.materials)&&int(c.materials[0],1,100)&&int(c.materials[1],c.materials[0],100),'素材范围有误')
  if(c.sizes)need(Array.isArray(c.sizes)&&c.sizes.includes(c.size)&&c.sizes.every(n=>int(n,1,100)),'候选数量与选项不符')
  need(obj(c.params)&&Object.keys(c.params).every(k=>['temperature','top_p','max_tokens','max_completion_tokens','response_format','seed'].includes(k)),'模型参数不在支持范围')
  for(const k of ['max_tokens','max_completion_tokens'])if(c.params[k]!=null)need(int(c.params[k],1),'输出上限须为正整数')
  for(const [k,v] of [['temperature',2],['top_p',1]])if(c.params[k]!=null)need(typeof c.params[k]==='number'&&c.params[k]>=0&&c.params[k]<=v,'采样参数不在范围内')
  need(obj(c.columns)&&Object.keys(c.columns).every(k=>['text','notes','title','source'].includes(k))&&Object.values(c.columns).every(x=>str(x)&&x.trim()),'输出字段映射有误')
  const q=c.checks
  need(obj(q)&&Object.keys(q).every(k=>['mode','unit','scope','min','max','line','required','forbidden','manual'].includes(k)),'未知自检项')
  for(const k of ['min','max','line'])if(q[k]!=null)need(int(q[k],k==='min'?0:1),'字数及行长须为整数')
  need((q.min??0)<=(q.max??Infinity),'最低字数不能高于最高字数')
  need([undefined,'block','warn'].includes(q.mode)&&[undefined,'compact','han','all'].includes(q.unit)&&[undefined,'each','total'].includes(q.scope),'自检选项有误')
  for(const k of ['required','forbidden','manual'])if(q[k]!=null)need(Array.isArray(q[k])&&q[k].every(v=>str(v)&&v.trim()),'检查词条不能为空')
  return c
}
export function blank(c){
  if(c.kind==='choice')return Array.from({length:c.size},()=>({title:'',text:'',notes:''}))
  if(c.kind==='locks')return Array.from({length:c.size},()=>({title:'',text:'',source:''}))
  if(c.kind==='chapters')return Array(c.size).fill('')
  return ''
}
export function parse(raw,c){
  if(c.kind==='text'&&!c.path)return raw
  let x
  try{x=JSON.parse(raw.trim().replace(/^```(?:json)?\s*/i,'').replace(/\s*```$/,''))}
  catch{throw Error('输出未能解析为 JSON，请查看并修复原始结果')}
  x=getAt(x,c.path)
  need(x!==undefined,'返回结果缺少路径 '+c.path)
  if(c.kind==='json')return JSON.stringify(x,null,2)
  if(c.kind==='text'){need(str(x),'需要文本字段');return x}
  need(Array.isArray(x)&&x.length===c.size,'期望 '+c.size+' 项，实际 '+(Array.isArray(x)?x.length:'非数组'))
  return x.map(item=>{
    if(Object.keys(c.columns).length){
      const mapped={}
      for(const [key,path] of Object.entries(c.columns)){
        const value=getAt(item,path)
        need(value!==undefined,'每项缺少字段 '+path)
        mapped[key]=value
      }
      item=c.kind==='chapters'?mapped.text:{...item,...mapped}
    }
    if(c.kind==='chapters'){need(str(item),'章节须是含标题的文本');return item}
    if(str(item))item={text:item}
    need(obj(item)&&str(item.text),'每项须有 text 字段')
    return {...item,title:fmt(item.title??''),notes:fmt(item.notes??''),source:fmt(item.source??'')}
  })
}
export function localText(c,bound,d){
  if(c.local==='materials')return d.material.map(x=>x.text).join('\n\n')
  if(c.local==='fields')return c.fields.map(k=>d.fields[k]).filter(Boolean).join('\n\n')
  if(c.local==='join')return Object.values(bound).map(fmt).join('\n\n')
  return ''
}
export function inspect(c,d,bound={}){
  const q=c.checks, structural=[],issues=[],add=(v,s)=>{if(!v)structural.push(s)}
  let selected=null,data=d.data,text='',parts=[]
  if(c.materials)add(d.material.length>=c.materials[0]&&d.material.length<=c.materials[1],'请选择 '+c.materials.join('～')+' 篇素材')
  if(c.optional&&d.skip){data=[]}
  else if(c.kind==='text'||c.kind==='json'){
    add(str(data)&&data.trim(),'请填写输出')
    text=str(data)?data:''
    if(c.kind==='json')try{data=JSON.parse(text)}catch{structural.push('JSON 格式错误')}
  }else if(!Array.isArray(data)||data.length!==c.size)structural.push('数量不匹配')
  else if(c.kind==='choice'){
    selected=data[d.pick]
    add(selected&&str(selected.text)&&selected.text.trim(),'请选择有正文的方案')
    text=selected?.text||''
  }else if(c.kind==='locks'){
    data.forEach((r,i)=>add(r?.text?.trim()&&d.ticks[i]===true,'第 '+(i+1)+' 项待填写并核对'))
    text=data.map(r=>[r.title,r.text].filter(Boolean).join('　')).join('\n')
  }else{
    parts=data
    parts.forEach((s,i)=>{
      const n=c.start+i
      const m=str(s)&&s.match(/^第\s*(\d+)\s*章[^\n]*\n([\s\S]+)$/u)
      add(m&&+m[1]===n&&m[2].trim(),'第 '+n+' 章需要正确章号、换行及正文')
    })
    text=parts.join('\n\n')
  }
  const prefix=c.prefix&&bound[c.prefix]
  if(prefix&&!d.skip){
    add(!text.trimStart().startsWith(String(prefix).trim()),'输出已含前缀，请删去重复部分')
    text=prefix+'\n\n'+text
  }
  if(!(d.skip&&c.optional)){
    const chunks=q.scope==='each'&&parts.length?parts.map(s=>s.slice(s.indexOf('\n')+1)):[text]
    chunks.forEach((s,i)=>{
      const tag=chunks.length>1?'第 '+(c.start+i)+' 章 · ':''
      const n=count(s,q.unit)
      if(n<q.min)issues.push(tag+n+' 字，低于 '+q.min)
      if(n>q.max)issues.push(tag+n+' 字，超过 '+q.max)
      if(q.line)s.split(/\r?\n/).forEach((l,j)=>{if(count(l,'all')>q.line&&issues.length<60)issues.push(tag+'第 '+(j+1)+' 行超过 '+q.line+' 字')})
      for(const v of q.required||[])if(!s.includes(v))issues.push(tag+'未找到「'+v+'」')
      for(const v of q.forbidden||[])if(s.includes(v))issues.push(tag+'含「'+v+'」')
    })
    ;(q.manual||[]).forEach((s,i)=>{if(!d.manual[i])issues.push('待核对 · '+s)})
  }
  return {text,data,selected,fields:d.fields,n:count(text,q.unit),structural,issues,
    blocks:[...structural,...(q.mode==='warn'?[]:issues)]}
}
export function render(tpl,vars){
  return tpl.replace(/\{\{\s*([^{}]+?)\s*\}\}/gu,(_,k)=>{
    const v=getAt(vars,k.trim())
    need(v!==undefined,'模板变量不存在 '+k)
    return fmt(v)
  })
}
