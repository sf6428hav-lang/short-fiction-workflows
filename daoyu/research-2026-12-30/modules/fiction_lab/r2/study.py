"""Local private orchestration. Calls happen only with a supplied, stateless writer."""
from pathlib import Path
import json, random, secrets, re, datetime as dt
from .. import make, parse, assemble, digest, Invalid, ROOT
from . import Book, HERE, check, text, brief, history, example, WRITING

DESIGN=['设定','导语任务','后程']
CH={'pre':'第01至04节，到卡点。每节约900至1100字。',
    'post':'第05至09节，写到完结。每节约900至1100字。'}
def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()
def put(file,obj):
    file=Path(file)
    file.parent.mkdir(exist_ok=True,parents=True)
    with file.open('x',encoding='utf8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
def get(file):return json.loads(Path(file).read_text(encoding='utf8'))
def assets():
    return {str(x.relative_to(ROOT)):digest(x.read_text(encoding='utf8'))
            for x in sorted(ROOT.rglob('*')) if x.suffix in ('.json','.md','.py')}
def shuffle(seq):
    result=list(seq)
    secrets.SystemRandom().shuffle(result)
    return result

def freeze(directory,source,settings,arm_order=None,voice='近身'):
    """Two anonymous groups per subject. Do not export vault/ to the reader."""
    root=Path(directory)
    check(set(settings)<={'model','temperature','max_tokens','seed','version'} and text(settings.get('model')),'只存模型设置')
    check(all(text(v) for v in Book(source).source.values()) and source['新题'].strip(),'请核对本题材料')
    arms=arm_order or shuffle(['old','new'])
    check(sorted(arms)==['new','old'],'分组错误')
    plan=dict(t=stamp(),source=Book(source).source,models=settings,chapters=CH,assets=assets(),
              anchors={s:example(s,voice) for s in WRITING},arms=arms,
              directions={g:shuffle(['1','2']) for g in ['X','Y']},lead_order=shuffle(['X','Y']),
              post_order=shuffle(['X','Y']))
    root.mkdir(parents=True,exist_ok=False)
    put(root/'vault'/'plan.json',plan)
    put(root/'vault'/'plan_digest.json',digest(plan))
    return digest(plan)

def private(directory):
    vault=Path(directory)/'vault'
    p=get(vault/'plan.json')
    check(digest(p)==get(vault/'plan_digest.json'),'计划发生变化，请另开批次')
    check(p['assets']==assets(),'模块发生变化，不能接跑')
    return vault,p

def call(folder,tag,messages,writer):
    """Keep both requests and responses, never silently retry an error or resample."""
    file=Path(folder)/(tag+'.json')
    if file.exists():
        rec=get(file)
        check(rec['request']==messages and text(rec.get('raw')),'已执行的请求不符或失败，停止')
        return rec['raw']
    lock=file.with_suffix('.sent')
    put(lock,{'t':stamp(),'request':messages})
    try:
        raw=writer(messages)
        check(text(raw),'空回复')
    except Exception as e:
        put(file,dict(t=stamp(),request=messages,failure=type(e).__name__))
        raise
    put(file,dict(t=stamp(),request=messages,raw=raw))
    return raw

def run_phase(directory,phase,writer):
    """Explicit phases 1 directions, 2 leads, 3 full books. No automatic vote."""
    vault,p=private(directory)
    check(phase in (1,2,3),'无此阶段')
    check(not (vault/'abstain.json').exists() and not (vault/'stopped_at_lead.json').exists(),'本批已停')
    if phase>=2:check((vault/'selection.json').exists(),'等作者选方向')
    if phase==3:check((vault/'accepted.json').exists(),'等作者确认导语')
    public=Path(directory)/'author'
    packet={}
    order=[['X','Y'],p['lead_order'],p['post_order']][phase-1]
    for g in order:
        arm=p['arms']['XY'.index(g)]
        data=dict(p['source'])
        f=vault/g
        def op(stage,tag=None):
            if arm=='old':msg=make(stage,data)
            else:msg=brief(stage,data,p['anchors'].get(stage))
            response=call(f,tag or stage,msg,writer)
            return parse(stage,data,response)
        data['迁移']=op('learn')['迁移']
        ideas={k:op('invent','invent'+k) for k in ('1','2')}
        if phase==1:
            packet[g]={str(i+1):ideas[k] for i,k in enumerate(p['directions'][g])}
            continue
        sel=get(vault/'selection.json')[g]
        data.update(ideas[p['directions'][g][int(sel['id'])-1]])
        data.update(sel['edit'])
        lead=op('lead')['导语']
        if phase==2:
            packet[g]=lead
            continue
        data['确认导语']=get(vault/'accepted.json')[g]
        data['章节约定']=p['chapters']['pre']
        data.update(op('plan_pre'))
        data.update(op('before'))
        handoff=op('bridge')
        if handoff['待定']!='无':
            issue=f/'issue.json'
            if not issue.exists():put(issue,handoff)
            raise Invalid('实稿与计划冲突，保留两组现状，不补造结果。另开作者修订批次')
        data.update(handoff)
        data['前文']=history('combined',data['卡前正文'],handoff)
        data['章节约定']=p['chapters']['post']
        data.update(op('after'))
        packet[g]=[data[k] for k in ('确认导语','卡前正文','卡后正文')]
        assemble(*packet[g])
    if phase==3:return blind(directory,packet)
    save=public/('方向.json' if phase==1 else '导语.json')
    if not save.exists():put(save,packet)
    check(packet==get(save),'原输出已变')
    from .author import render
    offline=save.with_suffix('.html')
    if not offline.exists():offline.write_text(render(packet,phase),encoding='utf8')
    return save

def choose(directory,decisions):
    vault,_=private(directory)
    check(not (vault/'selection.json').exists() and not (vault/'abstain.json').exists(),'已选择或停止')
    directions=get(Path(directory)/'author'/'方向.json')
    check(set(decisions)=={'X','Y'},'请分别选择')
    if any(d is None for d in decisions.values()):
        put(vault/'abstain.json',decisions)
        return '该题停止，两边都不补抽'
    check(not (vault/'abstain.json').exists(),'本题已停')
    for g,d in decisions.items():
        check(d.get('id') in directions[g] and isinstance(d.get('edit'),dict)
              and set(d['edit'])<=set(DESIGN) and all(text(x) for x in d['edit'].values()),'方向或改稿字段有误')
    put(vault/'selection.json',decisions)

def accept(directory,confirmed):
    vault,_=private(directory)
    check(not (vault/'accepted.json').exists() and not (vault/'stopped_at_lead.json').exists(),'已确认或停止')
    get(Path(directory)/'author'/'导语.json')
    check(set(confirmed)=={'X','Y'},'两边分别确认')
    if not all(text(v) for v in confirmed.values()):
        put(vault/'stopped_at_lead.json',confirmed)
        return '导语未获确认，停止'
    check(not (vault/'stopped_at_lead.json').exists(),'已停止')
    put(vault/'accepted.json',confirmed)

def blind(directory,works,labels=('导语','卡点前','卡点后')):
    """Only the actual prose and a neutral response form appear on the reader side."""
    from .reader import render
    root=Path(directory)
    check(len(works)>1 and all(len(v)==len(labels) and all(text(x) for x in v) for v in works.values()),'稿件不全')
    key=root/'vault'/'key.json'
    if not key.exists():
        codes=secrets.SystemRandom().sample(range(101,999),len(works))
        put(key,{'rows':{str(code):[k,digest(works[k])] for code,k in zip(codes,shuffle(works))}})
    rows=get(key)['rows']
    check(len(rows)==len(works) and all(digest(works[k])==h for k,h in rows.values()),'揭组表与稿件不符')
    books={c:works[t[0]] for c,t in rows.items()}
    name=root/'read'/'请试读.html'
    name.parent.mkdir(exist_ok=True,parents=True)
    html=render(books,labels)
    if not name.exists():name.write_text(html,encoding='utf8')
    return name

def release(directory,response):
    vault=Path(directory)/'vault'
    rows=get(vault/'key.json')['rows']
    check(response.get('batch')==digest(rows_for_reader(rows)) and set(response.get('notes',{}))==set(rows),'意见与本批不匹配')
    for k,record in response['notes'].items():
        check(record.get('use') in ('可用','需改','放弃','未读完') and text(record.get('why')),'请保留每份试读意见')
    check(text(response.get('choice')),'请记录总体取舍，允许全不选')
    put(vault/'vote.json',dict(t=stamp(),original=response))
    return {label:{'分支':k,'稿件摘要值':h,'作者原话':response['notes'][label]} for label,(k,h) in rows.items()}
def rows_for_reader(rows):return {code:v[1] for code,v in rows.items()}

def trace(directory):
    """Reveal handoffs, not automated attribution. Call only after author's vote."""
    vault,p=private(directory)
    check((vault/'vote.json').exists(),'请先录入本批匿名试读意见')
    rows=get(vault/'key.json')['rows']
    return {code:{'组':p['arms']['XY'.index(g)],'选择':get(vault/'selection.json')[g],
                  '确认导语':get(vault/'accepted.json')[g],
                  '交接':{f.stem:get(f) for f in sorted((vault/g).glob('*.json'))}}
            for code,(g,_) in rows.items()}
