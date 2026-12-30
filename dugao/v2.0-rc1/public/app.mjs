import {clone,fmt,inspect,count,localText} from './core.mjs'
const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],main=$('#main'),modal=$('#modal')
const esc=x=>String(x??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]))
const paths={pen:"M13 6l5 5M4 20l5-1L21 7l-5-5L4 14z",paper:"M5 3h10l4 4v14H5z M14 3v6h5M9 13h6M9 17h4",book:"M12 6C9 3 5 3 2 4v15c4-1 7-1 10 1 3-2 6-2 10-1V4c-3-1-7-1-10 2v14",stack:"M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",star:"M11 3q0 8 8 9-8 1-8 9-1-8-9-9 8-1 9-9M19 2v5m-2.5-2.5h5",check:"M4 12l5 5L20 6",down:"M6 9l6 6 6-6",next:"M4 12h15m-6-6 6 6-6 6",plus:"M5 12h14M12 5v14",lock:"M5 10h14v11H5zM8 10V7a4 4 0 018 0v3M12 14v3",full:"M3 5h6M3 5v6M21 5h-6M21 5v6M3 19h6M3 19v-6M21 19h-6M21 19v-6M8 10h8M8 14h5",history:"M4 10a8.7 8.7 0 118 11 9 9 0 01-8-5M4 4v6h6m2-3v6l4 2",eye:"M2 12Q12 -2 22 12 12 26 2 12M15 12a3 3 0 11-6 0 3 3 0 116 0",settings:"M4 6h5m4 0h7M4 12h9m4 0h3M4 18h3m4 0h9M9 4v4m8 2v4M7 16v4",menu:"M3 6h18M3 12h18M3 18h18",close:"M5 5l14 14M5 19L19 5",folder:"M2 5h7l2 3h11l-2 12H3z",clock:"M21 12a9 9 0 11-18 0 9 9 0 1118 0M12 6v6l4 2",chart:"M4 20V9m6 11V4m6 16v-7m5 7H2",send:"M12 3v12l-4-4m4 4 4-4M4 15v6h16v-6"};
const ic=k=>paths[k]?`<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`:'';
const B=(a,s,cl='',ico='',off=false)=>`<button type=button class="${cl}" data-a="${esc(a)}" ${off?'disabled':''} aria-label="${esc(s||({menu:'展开导航',close:'关闭'}[ico]||a))}">${ic(ico)}${esc(s)}</button>`,P=(s,c='')=>`<span class="pill ${c}">${esc(s)}</span>`,N=(s,w=false)=>`<div class="notes ${w?'alert':''}">${esc(s)}</div>`,T=(name,label,v='',rows=0,extra='')=>`<label><span>${esc(label)}</span>${rows?`<textarea data-f="${name}" rows="${rows}" class="${extra}">${esc(v)}</textarea>`:`<input data-f="${name}" value="${esc(v)}">`}</label>`,tbl=rows=>`<table><tbody>${rows.map(([l,v])=>`<tr><th>${esc(l)}</th><td>${esc(v)}</td></tr>`).join('')}</tbody></table>`,details=(s,h,open=false)=>`<details ${open?'open':''}><summary>${esc(s)}</summary>${h}</details>`,read=(s,c='')=>`<div class="prose ${c}">${esc(s)}</div>`;
const colors=[['#dcece7','#87b7ae','#417f77','#174e50','#d9784d'],['#f9ebd6','#e0b781','#b37959','#643e3e','#c65435'],['#e5eaf6','#afbad6','#7685ac','#3a496d','#ef916b'],['#efe5e3','#cd9c9c','#a0646d','#5c384b','#d76a53'],['#e8edd9','#afc1a0','#728a68','#354d43','#e7a354']];
function art(i,big=false){
let [sky,fog,hill,ink,sun]=colors[i%5],v=big?'0 0 500 162':'270 0 126 162',str='';
for(let k=0;k<44;k++)str+=`<path d="M${184+k*79%325} ${119+k*7%44}h${3+k*37%40}" stroke="${k%2?'#fff':ink}" stroke-opacity=".34" stroke-width=".8"/>`;
return `<svg class="${big?'':'cover'}" aria-hidden="true" width="${big?'100%':43}" height="${big?'100%':56}" viewBox="${v}" preserveAspectRatio="${big?'xMaxYMid slice':'xMidYMid slice'}">
<rect width="510" height="170" fill="${sky}"/><circle cx="${big?384:346}" cy="${big?68:46}" r="23" fill="${sun}" opacity=".92"/>
<path d="M110 123Q190 90 224 92T294 69L312 72 333 65 359 80 377 72 395 74 447 38 476 48 510 32V136H100" fill="${fog}" opacity=".62"/>
<path d="M142 120L180 102 195 104 226 90 247 94 278 78 313 88 336 100 386 68 409 73 452 54 475 57 502 47V125Z" fill="${hill}" opacity=".65"/>
<path d="M7 118Q184 129 291 109Q373 100 452 65L500 52V116Z" fill="${ink}" opacity=".93"/><path d="M500 93L430 109 393 114 464 117H0V163H510" fill="${fog}"/>
${str}<path d="M289 132h68l-9 6h-51z" fill="${ink}"/><path d="M321 128V77" stroke="${ink}" stroke-width="1.6"/><path d="M319 80Q296 102 301 125L319 121ZM325 89l20 35h-20" fill="#fffdf3"/>
<g stroke="${ink}" fill="none" stroke-linecap="round"><path d="M260 44q8-2 12 5q4-9 13-9M290 27q6-1 9 4q1-6 9-7M340 56q5-1 8 3q3-6 8-5"/></g>
${big?`<defs><linearGradient id="fade"><stop offset="0" stop-color="${sky}"/><stop offset=".25" stop-color="${sky}"/><stop offset=".72" stop-color="${sky}" stop-opacity="0"/></linearGradient></defs><rect width="500" height="165" fill="url(#fade)"/>`:''}</svg>`}


const select=(k,label,items,v)=>`<label><span>${esc(label)}</span><select data-f="${k}">${items.map(([id,name])=>`<option value="${esc(id)}" ${String(id)===String(v)?'selected':''}>${esc(name)}</option>`).join('')}</select></label>`
const chk=(k,label,on=false)=>`<label class="check"><input data-f="${k}" type="checkbox" ${on?'checked':''}>${esc(label)}</label>`
const val=k=>$(`[data-f="${k}"]`)?.value||''
const pre=x=>`<pre>${esc(fmt(x))}</pre>`
const date=x=>new Date(x).toLocaleString('zh-CN',{hour12:false})
const short=id=>id.slice(0,7)
const stage={queued:'排队中',running:'运行中',cancelled:'已取消',failed:'请求失败',partial:'输出截断',invalid:'待修复',unknown:'结果未知',succeeded:'已返回'}
const types={text:'文本',json:'JSON 对象',choice:'选案列表',locks:'逐项核对',chapters:'分章正文'}
const busy=j=>['queued','running'].includes(j.status)
const names={single:'单篇对标',multi:'多篇叠梗',idea:'直接脑洞'}
const subtitle={single:'选择一篇例文，拆表后选方向与导语。',multi:'从两到五篇素材出发，比较候选方案。',idea:'写下脑洞、情绪或钩子，直接进入选稿。'}
let home,p,states,jobs=[],id='',page='home',tab='write',index=0,hist=[],activeJob,preview,assetType,dirty=0,configDirty=false,autoTimer,saving,toastTimer,working=false
const node=()=>p.nodes[id],cfg=()=>node().c,draft=()=>node().d,state=()=>states[id]
const show=(text)=>{clearTimeout(toastTimer);const t=modal.open?$('#err'):$('#toast');t.textContent=text;toastTimer=setTimeout(()=>t.textContent='',6500)}
const popup=(title,h)=>{modal.innerHTML=`<div class="stack"><div class="bar"><h2>${esc(title)}</h2>${B('close','','link','close')}</div>${h}<div id="err" role="alert"></div></div>`;if(!modal.open)modal.showModal();modal.scrollTop=0}
const api=async(a,b={})=>{
  const res=await fetch('/api/'+a,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)})
  const obj=await res.json()
  if(!res.ok)throw Error(obj.error)
  return obj
}
function apply(x){p=x.p;states=x.states;jobs=x.jobs;dirty=0}
const call=(a,b={})=>api(a,{pid:p.id,rev:p.rev,node:id,...b})
async function refresh(){home=await api('home')}
function status(s){const el=$('#saved');if(el)el.textContent=s}
function touch(){
  dirty++;status('待保存');clearTimeout(autoTimer)
  autoTimer=setTimeout(()=>flush().catch(e=>show(e.message)),800)
}
async function flush(){
  clearTimeout(autoTimer)
  if(saving)await saving
  if(!dirty)return
  const d=draft(),seq=dirty
  saving=call('draft',{draft:d}).then(x=>{
    if(seq===dirty){apply(x);status('草稿已存')}
    else{p.rev=x.p.rev;states=x.states;node().d=d}
    rail()
  }).catch(e=>{status('保存失败');throw e}).finally(()=>{saving=null})
  await saving
  if(dirty)await flush()
}
window.addEventListener('beforeunload',e=>{if(dirty||configDirty){e.preventDefault();e.returnValue=true}})
function mark(key){
  const s=states[key],n=p.nodes[key]
  if(s.ready)return '已确认'
  if(s.stale||s.missing.length&&n.ok)return '待交接'
  if(jobs.find(j=>j.node===key&&busy(j)))return '运行中'
  if(n.dirty)return '草稿'
  return ''
}
function rail(){
  const btn=(k,t,icn)=>B(k,t,page===k?'active':'',icn)
  let list=''
  if(p)for(const [i,key] of p.path.entries()){
    if(i===0||key==='locks'||key==='review')list+=`<div class="group">${i===0?'构思与选稿':key==='locks'?'正文写作':'分析与校订'}</div>`
    const label=mark(key)
    list+=`<button data-a="go:${key}" class="${page==='node'&&id===key?'active':''}"><span class="position">${String(i+1).padStart(2,'0')}</span>${esc(p.nodes[key].c.name)}<span class="flag">${label==='已确认'?ic('check'):label}</span></button>`
  }
  $('#rail').innerHTML=`<div class="logo"><svg viewBox="0 0 36 36"><rect width="36" height="36" rx="10" fill="#176b5d"/><path d="M6 24h24l-5 4H11ZM17 6v16H8Zm2 4v12h9Z" fill="#f5f8e9"/><circle cx="26" cy="9" r="3" fill="#f7bf81"/></svg>渡稿<small>2.0</small></div>
    ${btn('home','我的作品','book')}${list}<div class="group">工作区</div>
    ${p?btn('history','历史与任务','history'):''}${btn('assets','素材与知识库','stack')}${btn('settings','接口与配置包','settings')}
    <div class="footer">${P(home.info.demo?'虚构样稿联调':home.info.enabled?'已配置网关':'本机手写模式')}</div>`
}
function draw(scroll=false){
  document.body.classList.remove('open')
  rail()
  const info=home.info
  $('#top').innerHTML=`<div id="menu">${B('menu','','link','menu')}</div>${p?`<select id="project" aria-label="切换作品">${home.projects.map(x=>`<option value="${x.id}" ${x.id===p.id?'selected':''}>${esc(x.name)}</option>`).join('')}</select><span class="desktop muted">/　${names[p.entry]}</span>`:'<strong>短篇写作台</strong>'}
  <span class="push status" id="saved">${dirty?'待保存':p?'已保存':''}</span>${P(info.demo?'虚构联调':info.enabled?info.host:'未配网关',info.demo?'warm':'')}${p?B('history','任务','link','history'):''}${B('new','新建','main','plus')}`
  main.innerHTML=`<div class="stack">${({home:landing,node:workspace,history:historyPage,assets:library,settings})[page]()}</div>`
  if(scroll)window.scrollTo(0,0)
  if(page==='node'&&tab==='write')report()
}
function landing(){
  return `<div class="hero">${art(0,true)}<div class="badge">渡稿　/　短篇写作台</div><h1>从哪里开始写？</h1><p>新建作品，或接着上一次的稿子往下写。</p></div>
    <div class="trio">${Object.keys(names).map((k,i)=>`<button class="card" data-a="new:${k}">${art(i+1,true).replaceAll('fade','fade'+i)}<div><div class="bar"><h2>${names[k]}</h2>${ic('next')}</div><small>${subtitle[k]}</small></div></button>`).join('')}</div>
    <section class="panel stack"><div class="bar"><h2>最近作品　${P(home.projects.length)}</h2>${B('assets','管理资料','link','stack')}</div>
    ${home.projects.map((x,i)=>`<div class="bar item"><div class="row">${art(i)}<div><h3>${esc(x.name)}</h3><small>${names[x.entry]}　·　${date(x.updated)}</small></div></div>${B('open:'+x.id,'继续写作','','pen')}</div>`).join('')||N('还没有作品。先选择上方入口，随后可手写或导入研究线提供的节点配置。')}</section>`
}
function library(){
  return `<div class="bar"><h1>素材与知识库</h1>${B('add:kb','添加知识库','main','plus')}</div>${N('资料保存在本机。每次添加产生独立版本，修改内容请另存一份，再选择需要更新的节点。')}
  <div class="pair">${['material','kb'].map(t=>`<div class="panel stack"><div class="bar"><h2>${t==='material'?'例文素材':'知识库'}</h2>${B('add:'+t,'添加','','plus')}</div>${home.assets.filter(x=>x.type===t).map(x=>details(x.title+' · '+short(x.id),read(x.text)+B('again:'+x.id,'另存新版','link'))).join('')||N('尚无资料，可粘贴文字或导入 TXT。')}</div>`).join('')}</div>`
}
function settings(){
  const i=home.info
  return `<h1>接口与配置包</h1><div class="panel stack"><div class="bar"><h2>OpenAI 兼容接口</h2>${P(i.demo?'本机虚构接口':i.enabled?'已配置，需实测确认':'未配置')}</div>
  ${N('服务端地址　'+(i.host||'未填写')+'\n默认模型　'+(i.model||'未指定')+'\n仅在确认发送后调用。模型可在节点设置中单独改写。')}
  <p>在启动终端设置 DUGAO_BASE_URL、DUGAO_MODEL 和 DUGAO_KEY_FILE，重启后生效。Gemini 请使用自有网关提供的兼容模型 ID。密钥不在网页中填写。</p>
  ${N('第三方检测、去痕与远程部署尚未验证。当前无评分或去痕入口。',true)}</div>
  <div class="panel stack"><h2>研究线配置包</h2>${p?`<p>当前作品　${esc(p.name)} · ${names[p.entry]}</p>${N('只交换节点配置。导出包含提示词与手填的配置值，不含稿件、资料、知识库关联及密钥。导入按节点合并，改变输出结构会重置该节点工作草稿，原稿留在历史。')}
  <div class="row">${B('export','导出配置 JSON','','send')}${B('import','导入并预览','main','folder')}</div>`:N('请先打开一部作品。每个入口可独立管理配置包。')}</div>`
}
function cardJob(j){
  return `<div class="bar item"><div><div class="row">${P(stage[j.status],j.status==='succeeded'?'':'warm')}<strong>${esc(p.nodes[j.node].c.name)}${j.audit?' · 自检':''}</strong></div><small>${esc(j.model)}　·　v${j.v}　·　${date(j.ts)}</small></div><div class="row">${busy(j)?B('cancel:'+j.id,'取消','slim'):''}${B('job:'+j.id,'查看结果','slim','eye')}</div></div>`
}
function historyPage(){
  return `<div class="bar"><h1>历史与任务</h1>${B('history','刷新','link','history')}</div>
  <div class="pair"><section class="panel stack"><h2>运行记录</h2><div id="tasks">${jobs.map(cardJob).join('')||N('没有运行记录')}</div></section>
  <section class="panel stack"><h2>稿件与配置</h2>${hist.map(e=>`<div class="bar item"><div><strong>${esc(p.nodes[e.node].c.name)}</strong>　${P(e.kind)}<br><small>v${e.v}　·　${date(e.ts)}</small></div>${B('event:'+e.id,'查看','slim')}</div>`).join('')}</section></div>`
}
function workspace(){
  let n=node(),c=cfg(),i=p.path.indexOf(id)
  const menu=[['write','写作'],['config','节点设置'],['checks','阶段自检'],['versions','版本与运行']]
  return `<div class="bar"><div><div class="badge">${names[p.entry]}　/　${String(i+1).padStart(2,'0')}　·　共 ${p.path.length} 步</div><div class="row"><h1>${esc(c.name)}</h1>${P('配置 v'+n.v)}${mark(id)?P(mark(id)):''}</div></div>
    <div class="row">${i?B('go:'+p.path[i-1],'上一步','link'):''}${B('save','保存草稿','','paper',tab!=='write')}${tab==='write'?B('run',jobs.some(j=>j.node===id&&!j.audit)?'单独重跑':'运行此步','main','star',state().blocked||!home.info.enabled):B('tab:write','返回写作','main','pen')}</div></div>
    <div class="tabs">${menu.map(([k,label])=>B('tab:'+k,label,k===tab?'active':'')).join('')}</div>
    ${{write:editor,config:settingsNode,checks:checksNode,versions:versions}[tab]()}`
}
function versions(){
  return `<div class="pair"><section class="panel stack"><h2>配置与稿件版本</h2>${hist.filter(e=>e.node===id).map(e=>`<div class="bar item"><div>${P('v'+e.v+'　'+e.kind)}　<small>${date(e.ts)}</small></div>${B('event:'+e.id,'查看与恢复','slim')}</div>`).join('')}</section><section class="panel stack"><h2>本步运行记录</h2><div id="tasks">${jobs.filter(j=>j.node===id).map(cardJob).join('')||N('暂无运行记录')}</div></section></div>`
}
function bindingTools(){
  const items=[]
  for(const key of p.path.slice(0,p.path.indexOf(id))){
    const c=p.nodes[key].c
    items.push([key+'.text',c.name+' · 正文'],[key+'.data',c.name+' · 完整数据'])
    if(c.kind==='choice')items.push([key+'.selected',c.name+' · 选中方案'],[key+'.selected.notes',c.name+' · 选中附表'])
    for(const k of c.fields)items.push([key+'.fields.'+k,c.name+' · '+k])
  }
  if(!items.length)return ''
  return `<div class="station stack tight">${select('upstream','选择上游输出',items)}${T('alias','绑定到输入名 · 同名可替换')}<div class="row">${B('bind','添加或替换','slim','plus')}${B('unbind','移除此名称','slim')}</div></div>`
}
function settingsNode(){
  const c=cfg(),kbs=home.assets.filter(x=>x.type==='kb')
  return `<div class="pair" id="configuration"><section class="panel stack"><h2>提示词与模型</h2>
    ${chk('stream','请求流式返回（SSE）',c.stream)}${T('model','模型 ID · 留空使用服务器默认值',c.model)}${T('system','系统提示词',c.system,4)}${T('prompt','用户模板',c.prompt,7)}
    ${N('可用变量 {{input}}、{{input.字段名}}、{{knowledge}}、{{size}}、{{start}}。仅填系统提示词时传入全部输入。已关联的知识库未写入模板时会自动附在请求末尾。')}
    ${details('可选模型参数 · JSON',T('params','temperature / top_p / max_tokens / response_format 等',fmt(c.params),4,'code'))}
    <div class="bar"><h2>关联知识库</h2>${B('add:kb','添加','slim','plus')}</div><div id="kbList" class="stack tight">${kbs.map(x=>chk('kb_'+x.id,x.title+' · '+short(x.id),c.kb.includes(x.id))).join('')||N('未关联知识库')}</div></section>
    <section class="panel stack"><h2>输入和输出</h2>
    ${T('fields','作者输入栏 · 每行一个名称',c.fields.join('\n'),3)}
    ${bindingTools()}${T('inputs','上游输入绑定 · JSON',fmt(c.inputs),5,'code')}
    ${details('查看可绑定的上游字段',pre(p.path.slice(0,p.path.indexOf(id)).map(k=>[k,p.nodes[k].c.name,p.nodes[k].c.fields]))+N('写法为 {"别名":"节点ID.text"}。也可用 .selected.notes、.data.0、.fields.字段名。只读取确认版本。'))}
    ${select('kind','输出格式',Object.entries(types),c.kind)}${T('path','从返回的 JSON 取值 · 如 data.items，根节点留空',c.path)}
    ${details('列表内字段映射',T('columns','选案 / 核对项 / 章节 · 使用标准字段时留 {}',fmt(c.columns),3,'code')+N('如 {"text":"lead","notes":"table"} 将每个方案里的 lead 和 table 作为正文与附表。支持点路径。'))}
    <div class="pair">${T('size','输出项数',c.size)}${T('start','起始序号',c.start)}</div>${T('prefix','正文前缀 · 输入别名，留空不拼接',c.prefix)}
    ${N('选案为含 text、title、notes 的数组。逐项核对为含 text、title、source 的数组。分章正文为字符串数组，每项首行以“第1章”等阿拉伯数字章号开头。')}
    ${B('configSave','保存为新版本','main','check')}</section></div>`
}
function checksNode(){
  const c=cfg(),q=c.checks
  return `<div class="pair" id="configuration"><section class="panel stack"><h2>本地自检</h2><p class="muted">每次修改后复算，确认时由服务器复核。空项不启用。</p>
  <div class="pair">${select('scope','范围',[['total','总输出（含前缀）'],['each','逐章正文（不含章标题）']],q.scope)}${select('unit','字数口径',[['compact','去空白，含标点'],['han','仅汉字'],['all','全部字符']],q.unit)}</div>
  <div class="trio">${T('min','最少字数',q.min??'')}${T('max','最多字数',q.max??'')}${T('line','每行上限',q.line??'')}</div>
  ${T('required','须包含 · 每行一项',(q.required||[]).join('\n'),2)}${T('forbidden','不得包含 · 每行一项',(q.forbidden||[]).join('\n'),2)}
  ${T('manual','作者核对 · 每行一项',(q.manual||[]).join('\n'),3)}
  ${select('mode','发现问题时',[['block','阻止确认'],['warn','仅提醒']],q.mode)}</section>
  <section class="panel stack"><h2>可选模型自检</h2>${T('auditModel','独立模型 ID · 默认跟随本步',c.auditModel)}${T('audit','自检模板 · 留空关闭',c.audit,7)}
  ${N('需包含 {{output}}。还可使用 {{input}} 与 {{knowledge}}。单独授权运行，只保存报告，作者决定是否改稿。')}${B('checksSave','保存自检版本','main','check')}</section></div>`
}
function inputs(){
  const c=cfg(),r=state(),d=draft(),mats=home.assets.filter(x=>x.type==='material')
  return `<section class="panel stack"><div class="bar"><h2>${c.materials?'例文库':'本步输入'}</h2>${c.materials?B('add:material','添加','slim','plus'):B('tab:config','调整','link slim','settings')}</div>
  ${c.materials?`<p class="muted">已选 ${d.material.length} / ${c.materials[1]}　${c.materials[1]>1?'至少选两篇':'单选'}</p>
   ${mats.map((x,i)=>`<button data-a="material:${x.id}" class="tile ${d.material.some(z=>z.id===x.id)?'active':''}">${art(i)}<div><strong>${esc(x.title)}</strong><small>${count(x.text)} 字</small></div>${d.material.some(z=>z.id===x.id)?ic('check'):''}</button>`).join('')||N('请先添加例文。')}`:''}
  ${Object.entries(r.refs).map(([k,ref])=>`<div class="bar"><span>${esc(p.nodes[k].c.name)}　${P('#'+short(ref))}</span>${B('go:'+k,'查看','slim link')}</div>`).join('')}
  ${Object.entries(r.bound).map(([k,v])=>details(k+' · '+count(fmt(v))+' 字',read(fmt(v)),['导语','方向'].includes(k))).join('')}
  ${c.fields.map((k,i)=>T('field'+i,k,d.fields[k],c.fields.length>4?2:4)).join('')}
  ${c.kind==='choice'&&c.sizes?`<div class="row">${c.sizes.map(q=>B('size:'+q,q+' 案',c.size===q?'active':'')).join('')}</div>`:''}
  <hr><div class="stack tight"><div class="bar"><small>模型</small>${P(c.model||home.info.model||'未指定')}</div>
  <div class="bar"><small>知识库</small><small>${c.kb.length} 份</small></div>${c.kb.map(k=>details(home.assets.find(x=>x.id===k)?.title,read(home.assets.find(x=>x.id===k)?.text))).join('')}
  ${!c.prompt&&!c.system?N('本步未配置提示词，可手写或在节点设置中导入。'):''}</div></section>`
}
function output(){
  const c=cfg(),d=draft(),data=d.data
  if(d.skip&&c.optional)return N('此版本将跳过逐项核对，思路和参考仍可交接。')
  switch(c.kind){
    case 'choice':{
      const el=data[d.pick]
      return `<div class="row">${data.map((item,i)=>B('pick:'+i,(i+1)+'　'+(item.title||'方案').slice(0,12),i===d.pick?'active':'')).join('')}</div>
      ${T('title','选中方案名称',el.title)}${T('notes','本案附表 / 说明',el.notes,3)}
      ${T('text','选中稿件 · 仅正文随 text 交接',el.text,10,'prose')}
      <div class="bar">${B('move:-1','前移','slim','',!d.pick)}${B('move:1','后移','slim','',d.pick===data.length-1)}</div>`
    }
    case 'chapters':return `${c.prefix?details('随稿附带 · '+c.prefix,read(state().bound[c.prefix])):''}
      <div class="row">${data.map((s,i)=>B('chapter:'+i,'第 '+(i+c.start)+' 章',i===index?'active':'')).join('')}</div>
      ${T('chapter','首行输入第'+(index+c.start)+'章及标题，换行写正文',data[index],14,'prose')}<small id="chapcount"></small>`
    case 'locks':return data.map((s,i)=>`<div class="station stack tight"><div class="bar"><strong>第 ${i+1} 项</strong>${chk('tick'+i,'已核对',d.ticks[i])}</div>${T('lt'+i,'名称',s.title)}${T('ls'+i,'出处 / 原始摘录',s.source,2)}${T('lx'+i,'交接内容',s.text,3)}</div>`).join('')
    default:return T('data',c.kind==='json'?'JSON 内容':'可编辑稿件',data,id==='book'?20:12,c.kind==='json'?'code':'prose')
  }
}
function summaryJobs(){
  const rows=jobs.filter(j=>j.node===id)
  const r=rows.find(j=>!j.audit),a=rows.find(j=>j.audit)
  return [r,a].filter(Boolean).map(cardJob).join('')
}
function editor(){
  const r=state(),c=cfg(),d=draft(),i=p.path.indexOf(id),next=p.path[i+1]
  if(r.missing.length)return `<section class="panel stack"><h2>先确认上游稿件</h2>${N('缺少有效的上游版本或绑定字段。历史稿已保留，不会与新稿混用。',true)}<div class="row">${r.missing.map(k=>B('go:'+k,'返回'+p.nodes[k].c.name,'','next')).join('')}</div></section>`
  if(r.stale)return `<section class="panel stack"><h2>上游已经更新</h2>${N('新稿和旧草稿引用的版本不同。重新交接会清空本步工作区，旧稿仍可在版本里查阅。',true)}${pre(r.refs)}${B('rebase','按新版重新交接','main')}</section>`
  return `<div class="cols">${inputs()}<section class="panel stack"><div class="bar"><div class="row"><h2>${esc(types[c.kind])}输出</h2>${r.ready?P('定稿 #'+short(node().ok.id)):P('可编辑')}</div><div class="row">${c.local?B('local',({fields:'整理输入',join:'合并前后文',materials:'带入选材'})[c.local]||'带入','slim','next',c.kind!=='text'):''}${B('copy','复制','slim','paper')}${B('download','导出 TXT','slim','send')}</div></div>
  <div id="tasks">${summaryJobs()}</div>
  ${c.optional?chk('skip','本次跳过逻辑锁',d.skip):''}
  ${output()}
  <div class="station stack tight"><div class="bar"><h3>字数与自检</h3><div class="row">${c.audit?B('audit','运行自检','slim','star',!home.info.enabled):''}${B('tab:checks','设置','slim link','settings')}</div></div>
  <div id="report"></div>${(c.checks.manual||[]).map((s,i)=>chk('manual'+i,s,d.manual[i])).join('')}</div>
  <div class="bar actions">${B('preview','交接预览','link','eye')}<div class="row">${r.ready&&id==='review'?B('revise','对照修订','','pen'):''}
  ${B('confirm',r.ready?(next?'进入下一步':'查看历史'):'确认本稿','main','check')}</div></div></section></div>`
}
function result(){return inspect(cfg(),draft(),state().bound)}
function report(){
  if(!$('#report'))return
  const z=result(),q=cfg().checks
  $('#report').innerHTML=`<div class="stack tight"><div class="row">${P(z.n+' 字 · '+({han:'仅汉字',all:'全部字符',compact:'去空白含标点'}[q.unit||'compact']))}${P(z.blocks.length?'暂不能确认':z.issues.length?'有提醒':'可确认',z.blocks.length||z.issues.length?'warm':'')}</div>${z.structural.length+z.issues.length?N([...z.structural,...z.issues].slice(0,10).join('\n'),true):''}</div>`
  if($('#chapcount'))$('#chapcount').textContent=draft().data.map((s,i)=>'第'+(cfg().start+i)+'章正文 '+count(s.slice(s.indexOf('\n')+1),q.unit)+' 字').join('　')
  const b=$('[data-a="confirm"]')
  if(b&&(dirty||!state().ready))b.innerHTML=ic('check')+'确认本稿'
}
function update(e){
  const f=e.target.dataset.f
  if(!f||modal.open||page!=='node')return
  if(tab==='config'||tab==='checks'){configDirty=true;return}
  const d=draft(),c=cfg(),v=e.target.value
  if(f.startsWith('manual'))d.manual[+f.slice(6)]=e.target.checked
  else{
    if(f.startsWith('field'))d.fields[c.fields[+f.slice(5)]]=v
    else if(['title','text','notes'].includes(f))d.data[d.pick][f]=v
    else if(f==='data')d.data=v
    else if(f==='chapter')d.data[index]=v
    else if(f==='skip'){d.skip=e.target.checked}
    else if(f.startsWith('tick'))d.ticks[+f.slice(4)]=e.target.checked
    else if(/^l[tsx]\d+$/.test(f)){
      let i=+f.slice(2);d.data[i][{lt:'title',ls:'source',lx:'text'}[f.slice(0,2)]]=v
      d.ticks[i]=false;$(`[data-f="tick${i}"]`).checked=false
    }else return
    d.manual=[];all('[data-f^="manual"]').forEach(el=>el.checked=false)
  }
  touch()
  if(f==='skip')draw()
  report()
}
async function go(k,t='write'){
  if(!p.path.includes(k))k=p.path[0]
  id=k;tab=t;page='node';index=0
  localStorage.setItem('cursor:'+p.id,k)
  if(t==='versions')hist=await call('history')
  draw(true)
}
async function openProject(pid){
  apply(await api('open',{pid}))
  await go(localStorage.getItem('cursor:'+pid)||p.path[0])
}
function download(name,s){
  const url=URL.createObjectURL(new Blob([s],{type:'text/plain;charset=utf-8'}))
  const a=document.createElement('a');a.href=url;a.download=name;a.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
function toJSON(k){
  try{return JSON.parse(val(k))}catch{throw Error('请检查 JSON 格式 · '+k)}
}
const lines=k=>val(k).split('\n').map(x=>x.trim()).filter(Boolean)
function saveConfig(c){
  if(tab==='config'){
    for(const k of ['model','system','prompt','path','kind','prefix'])c[k]=val(k)
    c.stream=$('[data-f="stream"]').checked;c.columns=toJSON('columns')
    c.inputs=toJSON('inputs');c.params=toJSON('params');c.fields=lines('fields')
    c.start=Number(val('start'));c.size=Number(val('size'))
    if(c.sizes&&!c.sizes.includes(c.size))delete c.sizes
    c.kb=all('#kbList input:checked').map(el=>el.dataset.f.slice(3))
  }else{
    c.audit=val('audit');c.auditModel=val('auditModel')
    const q={mode:val('mode'),unit:val('unit'),scope:val('scope')}
    for(const k of ['min','max','line'])if(val(k)!=='')q[k]=Number(val(k))
    for(const k of ['required','forbidden','manual'])q[k]=lines(k)
    c.checks=q
  }
  return c
}
async function prepared(audit){
  preview=await call('prepare',{audit})
  const s=preview
  popup('确认本次'+(audit?'自检':'请求'),N((s.demo?'虚构联调，无外部请求':'会发送给你的网关，可能产生费用')+'\n'+s.host+'　·　'+s.body.model+'　·　配置 v'+s.version,true)+details('关联资料与上游版本',pre({refs:s.refs,kb:s.knowledge.map(x=>x.title)}))+details('即将发送的完整内容',pre(s.body),true)+B('send','仅发送这一次','main','send'))
}
async function jobView(key){
  const j=activeJob=await api('job',{id:key}),r=j.result,s=j.snapshot
  let can=!j.audit&&['partial','invalid','succeeded'].includes(j.status)
  popup(p.nodes[j.node].c.name+' · '+stage[j.status],
    N(s.host+'　·　'+j.model+'　·　v'+j.v+'\n任务 '+j.id+'\n'+date(j.ts))+
    (r.error?N(r.error,true):'')+details('请求与版本快照',pre(s))+details('响应信息与校验',pre({...r,raw:undefined,output:undefined}))+
    (r.raw?details(j.audit?'自检报告':'原始返回',read(r.raw),true):'')+
    (can&&j.status!=='succeeded'?T('repair','修复结果 · 保留原始返回',r.raw,8,'code'):'')+
    `<div class="row">${busy(j)?B('cancel:'+key,'取消等待')+B('job:'+key,'刷新状态'):B('go:'+j.node,'返回此步')}${can?B('adopt','载入为草稿','main','pen'):''}${!busy(j)?B('recover:'+j.id,'按运行时版本建副本'):''}${!busy(j)?B('retry:'+j.node,'重新预览本步','','star'):''}</div>`)
}
async function editEvent(key){
  const e=hist.find(x=>x.id===key),s=await call('read',{event:key})
  popup(p.nodes[e.node].c.name+' · '+e.kind+' v'+e.v,
  details('提示词与配置',pre(s.c),true)+details('作者草稿',pre(s.d))+details('已确认内容与来源',pre(s.ok))+
  N('恢复操作会保存新版本。按当时的进度另建副本可保留当前作品。')+
  `<div class="row">${B('restoreConfig:'+key,'恢复配置')}${B('restore:'+key,'恢复为草稿')}${B('fork:'+key,'从这里建副本','main','plus')}</div>`)
}
async function action(a){
  const [cmd,key]=a.split(':'),i=Number(key)
  if(cmd==='menu')return document.body.classList.toggle('open')
  if(cmd==='close')return modal.close()
  if(cmd==='bind'||cmd==='unbind'){
    const name=val('alias').trim()
    if(!name)throw Error('请填写输入名')
    const inputs=toJSON('inputs')
    if(cmd==='bind')Object.defineProperty(inputs,name,{value:val('upstream'),configurable:true,enumerable:true})
    else delete inputs[name]
    $('[data-f="inputs"]').value=fmt(inputs);configDirty=true;return
  }
  if(configDirty&&!['checksSave','configSave','add','saveAsset','close'].includes(cmd)){
    if(!confirm('节点设置尚未保存，离开会丢弃本次修改。继续吗？'))return
    configDirty=false
  }
  await flush()
  const n=p&&node(),d=n?.d,c=n?.c
  if(['home','assets','history','settings'].includes(cmd)){
    await refresh()
    if(cmd==='history'){jobs=await call('jobs');hist=await call('history')}
    page=cmd;return draw(true)
  }
  if(cmd==='new')return popup('新建作品',T('name','作品名')+select('entry','创作入口',Object.entries(names),key||'single')+B('create','进入工作台','main','next'))
  if(cmd==='create'){
    apply(await api('new',{name:val('name'),entry:val('entry')}))
    await refresh();modal.close();return go(p.path[0])
  }
  if(cmd==='open')return openProject(key)
  if(cmd==='go'||cmd==='tab'){modal.close();return go(cmd==='go'?key:id,cmd==='tab'?key:'write')}
  if(cmd==='add'||cmd==='again'){
    const item=home.assets.find(x=>x.id===key)
    assetType=item?.type||key
    return popup('添加'+(assetType==='kb'?'知识库':'例文'),T('atitle','资料名',item?.title||'')+'<input type="file" id="txtfile" accept=".txt,.md">'+T('atext','正文 · UTF-8',item?.text||'',10)+B('saveAsset','保存独立版本','main','check'))
  }
  if(cmd==='saveAsset'){
    home.assets=await api('asset',{title:val('atitle'),text:val('atext'),type:assetType});modal.close()
    if(page==='node'&&tab==='config'){
      const x=home.assets[0]
      $('#kbList .notes')?.remove()
      $('#kbList').insertAdjacentHTML('afterbegin',chk('kb_'+x.id,x.title+' · '+short(x.id),true))
      configDirty=true;return
    }
    return draw()
  }
  if(cmd==='save'){draw();return show('已保存工作草稿')}
  if(cmd==='material'){
    let v=home.assets.find(x=>x.id===key)
    if(d.material.some(z=>z.id===key))d.material=d.material.filter(z=>z.id!==key)
    else if(c.materials[1]===1)d.material=[v]
    else if(d.material.length>=c.materials[1])throw Error('已达选材上限')
    else d.material.push(v)
    if(c.kind==='text')d.data=localText(c,state().bound,d)
  }else if(cmd==='local'){
    const s=localText(c,state().bound,d)
    if(!s.trim())throw Error('请先填写输入或选择资料')
    if(d.data&&d.data!==s&&!confirm('用当前输入替换本步草稿？历史会保留。'))return
    d.data=s
  }else if(cmd==='pick')d.pick=i
  else if(cmd==='move'){
    const j=d.pick+i;[d.data[j],d.data[d.pick]]=[d.data[d.pick],d.data[j]];d.pick=j
  }else if(cmd==='chapter'){index=i;return draw()}
  else if(cmd==='configSave'||cmd==='checksSave'||cmd==='size'){
    let config=clone(c)
    if(cmd==='size')config.size=i
    else saveConfig(config)
    if((c.kind!==config.kind||c.size!==config.size||c.path!==config.path||fmt(c.columns)!==fmt(config.columns))&&!confirm('输出结构变化将重置当前工作草稿，旧版本保留在历史。继续吗？'))return
    apply(await call('config',{config}));configDirty=false;await go(id);show('当前配置 v'+node().v);return
  }else if(cmd==='rebase'){
    apply(await call('rebase'));return go(id)
  }else if(cmd==='confirm'){
    if(!state().ready){
      if(result().blocks.length)throw Error(result().blocks[0])
      apply(await call('confirm'))
      if(id==='review'){draw();return show('已确认审稿意见，可对照修订')}
    }
    const k=p.path[p.path.indexOf(id)+1]
    return k?go(k):action('history')
  }else if(cmd==='copy'){await navigator.clipboard.writeText(result().text);return show('已复制当前输出')}
  else if(cmd==='preview')return popup('交接预览',N(result().n+' 字 · 正文如下')+read(result().text)+details('绑定的上游版本',pre(state().refs)))
  else if(cmd==='download')return download(p.name+'-'+c.name+'.txt',result().text)
  else if(cmd==='run'||cmd==='audit')return prepared(cmd==='audit')
  else if(cmd==='send'){
    await api('start',{id:preview.id,consent:true});modal.close();jobs=await call('jobs');draw();return show('已提交，离开本页后可从历史找回')
  }else if(cmd==='cancel'){
    await api('cancel',{id:key});modal.close();jobs=await call('jobs');return draw()
  }else if(cmd==='job')return jobView(key)
  else if(cmd==='adopt'){
    apply(await call('adopt',{node:activeJob.node,id:activeJob.id,repaired:activeJob.status==='succeeded'?undefined:val('repair')}))
    modal.close();return go(activeJob.node)
  }else if(cmd==='recover'){
    apply(await call('recover',{id:key}));modal.close();await refresh()
    return go(activeJob.node,'versions')
  }else if(cmd==='retry'){
    const audit=!!activeJob.audit
    modal.close();await go(key);return prepared(audit)
  }else if(cmd==='revise'){
    return popup('对照修订',details('已确认的审稿意见',read(n.ok.out.text),true)+details('当前全稿',read(p.nodes.book.ok.out.text),true)+T('before','原稿中唯一出现的原句','',3)+T('after','替换为','',3)+B('diff','预览修改','main','eye'))
  }else if(cmd==='diff'){
    const before=val('before'),after=val('after'),src=p.nodes.book.d.data
    if(!before||src.split(before).length!==2)throw Error('请选中全文仅出现一次的原句')
    preview={before,after}
    return popup('确认修订',N('此操作只修改全稿草稿，原章节和历史稿保留。')+read(before)+read(after)+details('修改后全稿',read(src.replace(before,()=>after)))+B('accept','采纳为全稿草稿','main','check'))
  }else if(cmd==='accept'){
    apply(await call('revision',{target:'book',...preview}));modal.close();return go('book')
  }else if(cmd==='event')return editEvent(key)
  else if(cmd==='restore'||cmd==='restoreConfig'||cmd==='fork'){
    const target=hist.find(x=>x.id===key).node
    apply(await call(cmd==='fork'?'fork':'restore',{node:target,event:key,configOnly:cmd==='restoreConfig'}))
    modal.close();await refresh();return go(target)
  }else if(cmd==='export'){
    const nodes=Object.fromEntries(p.path.map(k=>{let {kb,...config}=p.nodes[k].c;return [k,config]}))
    return download('dugao-'+p.entry+'.json',fmt({format:'dugao-config/1',entry:p.entry,nodes}))
  }else if(cmd==='import')return popup('导入配置包','<input type="file" id="packfile" accept=".json">'+T('pack','核对完整内容后再导入','',14,'code')+B('pack','保存新版本','main','check'))
  else if(cmd==='pack'){
    apply(await call('pack',{pack:toJSON('pack')}));modal.close();return go(id)
  }else return
  d.manual=[];touch();await flush();draw()
}
document.addEventListener('input',update)
document.addEventListener('change',async e=>{
  try{
    if(e.target.id==='project'){await handle('open:'+e.target.value);e.target.value=p.id}
    if(['txtfile','packfile'].includes(e.target.id)&&e.target.files[0]){
      const input=e.target.id==='txtfile',file=e.target.files[0]
      $(input?'[data-f="atext"]':'[data-f="pack"]').value=await file.text()
      if(input&&!val('atitle'))$('[data-f="atitle"]').value=file.name
    }
  }catch(err){show(err.message)}
})
async function handle(a){
  if(working)return
  working=true
  try{await action(a)}catch(e){show(e.message)}finally{working=false}
}
document.addEventListener('click',e=>{
  const btn=e.target.closest('[data-a]')
  if(btn)handle(btn.dataset.a)
})
setInterval(async()=>{
  if(!p||working||!jobs.some(busy))return
  const pid=p.id
  try{
    const updated=await call('jobs')
    if(pid!==p.id||working)return
    jobs=updated;rail()
    if($('#tasks'))$('#tasks').innerHTML=page==='history'?jobs.map(cardJob).join(''):tab==='versions'?jobs.filter(j=>j.node===id).map(cardJob).join(''):summaryJobs()
  }catch{status('连接中断，正在恢复')}
},1200)
try{await refresh();draw()}catch{main.textContent='无法连接工作台，请检查本机服务后刷新。'}
