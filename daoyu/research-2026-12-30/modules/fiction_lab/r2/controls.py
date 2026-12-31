"""Independent comparisons. Always freeze inputs before dispatch. Never search for winners."""
from pathlib import Path
import json
import re
from . import check, text, brief, history
from .. import digest, parse
from .study import put, get, assets, stamp, blind, call, shuffle

def stage_context(stage, fixed, published, bridge, anchor, size=480):
    """Pre: same lead + sections 1-2, write 3-4. Post: same 1-4, write 5-9."""
    check(stage in ('before','after'),'只比较续写')
    check(bridge.get('待定')=='无' and text(bridge.get('续写依据')),'请复核共同前文')
    summary=bridge['续写依据']
    check(len(summary)<len(published),'摘要覆盖了全文')
    versions={mode:history(mode,published,bridge,size) for mode in ('full','summary','local')}
    check(len(set(versions.values()))==3,'上下文没有区分')
    out={}
    for mode,body in versions.items():
        data={**fixed,'前文':body}
        if stage=='before':data['章节约定']='仅续写第03、04节，到卡点。每节约900至1100字。'
        else:data['章节约定']='第05至09节，写到完结。每节约900至1100字。'
        out[mode]=brief(stage,data,anchor)
    return out

def style_pair(stage,data,anchor):
    check(anchor,'请选择真实样段')
    detailed=brief(stage,data,anchor)
    reduced=json.loads(detailed[-1]['content'])
    reduced.pop('语言样段')
    return {'with':detailed,'without':[detailed[0],{'role':'user','content':json.dumps(reduced,ensure_ascii=False)}]}

def freeze_set(root,stage,messages,settings,prefix=''):
    root=Path(root)
    check(stage in ('lead','before','after') and len(messages)>=2,'需要至少两组')
    check(set(settings)<={'model','temperature','max_tokens','seed','version'} and text(settings.get('model')),'仅存模型设置')
    root.mkdir(parents=True,exist_ok=False)
    put(root/'vault'/'comparison.json',dict(t=stamp(),stage=stage,order=shuffle(messages),
          inputs=messages,models=settings,prefix=prefix,assets=assets()))

def execute(root,writer):
    vault=Path(root)/'vault'
    p=get(vault/'comparison.json')
    check(p['assets']==assets(),'模块已变')
    res={}
    for k in p['order']:
        raw=call(vault,k,p['inputs'][k],writer)
        parse(p['stage'],{},raw)
        res[k]=([p['prefix']] if p['prefix'] else [])+[raw]
    return blind(root,res,('共同上文','本次续写') if p['prefix'] else ('试读',))

def cross(root,writer,settings,groups,source,anchor):
    """Two pairs teach one effect without an explanation, on one unrelated new subject."""
    root=Path(root)
    check(set(groups)=={'M','N'} and groups['M']!=groups['N'],'需要两组不同案例')
    check(set(settings)<={'model','temperature','max_tokens','seed','version'} and text(settings.get('model')),'仅存模型设置')
    v=root/'vault'
    path=v/'cross.json'
    fixed=dict(groups=groups,project=source,models=settings,anchor=anchor,assets=assets())
    if not path.exists():
        root.mkdir(parents=True,exist_ok=False)
        put(path,dict(t=stamp(),fixed=fixed,order=shuffle(groups)))
    plan=get(path)
    check(plan['fixed']==fixed,'本批条件已改变')
    pieces={}
    for g in plan['order']:
        ctx={'案例':groups[g],'参考稿':'仅有案例。','作者意见':'标注为研究者的暂定取舍。'}
        for stage in ('learn','invent','lead'):
            msg=brief(stage,ctx,anchor if stage=='lead' else None)
            raw=call(v/g,stage,msg,writer)
            if stage=='learn':ctx={**source,'迁移':parse(stage,ctx,raw)['迁移']}
            else:ctx.update(parse(stage,ctx,raw))
        pieces[g]=[ctx['导语']]
    return blind(root,pieces,('导语',))

def reference_pair(root,old,candidate,common):
    """Attach actual completed drafts from the historical workflow, not a simulation."""
    check(all(text(common.get(s)) for s in ('题面','确认方法','模型设置','旧版本','新版本','篇幅与卡点')),'缺对照约定')
    for doc in [old,candidate]:
        check(doc.get('题面')==common['题面'] and doc.get('模型设置')==common['模型设置'],'控制条件不一致')
        check(text(doc.get('来源记录')) and all(text(doc.get(k)) for k in ('确认导语','卡前正文','卡后正文')),'需真实成稿与来源')
    check(old['来源记录']!=candidate['来源记录'],'重复记录')
    rows={k:[d[t] for t in ('确认导语','卡前正文','卡后正文')] for k,d in [('工坊',old),('候选',candidate)]}
    check(rows['工坊']!=rows['候选'],'同稿')
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    put(root/'vault'/'sources.json',dict(common=common,old=old,new=candidate))
    return blind(root,rows)

def summarize(prefix_dir,lead,body,writer):
    """Same bridge only once per frozen prefix, no future outline or other versions."""
    data={'确认导语':lead,'卡前正文':body,'后程':'此次只据已写原文交接，无未来安排可比。'}
    return parse('bridge',data,call(Path(prefix_dir),'context_summary',brief('bridge',data),writer))

def prepare_context(root, stage, fixed, lead, body, anchor, settings,writer,size=480):
    """A separate directory per frozen prefix, including its summary and three message sets."""
    v=Path(root)/'vault'
    check(text(lead) and text(body) and stage in ('before','after'),'缺少实际前文')
    check(not Path(root).exists(),'请另开批次')
    check(set(settings)<={'model','temperature','max_tokens','seed','version'} and text(settings.get('model')),'仅存模型设置')
    summary=summarize(v,lead,body,writer)
    published=body if stage=='before' else lead+'\n\n'+body
    messages=stage_context(stage,{**fixed,'确认导语':lead},published,summary,anchor,size)
    check(set(settings)<={'model','temperature','max_tokens','seed','version'} and text(settings.get('model')),'仅存模型设置')
    put(v/'comparison.json',dict(t=stamp(),stage=stage,order=shuffle(messages),
        inputs=messages,models=settings,prefix=lead+'\n\n'+body,assets=assets()))
