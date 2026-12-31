"""Explicit experiment entry point. This module never creates a model client."""
from .probe import prepare,trial
from . import digest,VERSION
from pathlib import Path
import json,random

def write(path,x):
    with path.open('x',encoding='utf8') as f:
        json.dump(x,f,ensure_ascii=False,indent=2)

def compare(writer, directory, model_settings, seed=733, extra=False, hidden=False):
    """writer(messages) must be stateless. settings are labels only, not credentials.
    One call to compare is one frozen experiment. No hidden retries.
    """
    if not isinstance(model_settings,dict) or set(model_settings)-{'model','temperature','max_tokens','seed','version'}:
        raise ValueError("只存模型与采样设置")
    root=Path(directory)
    root.mkdir(parents=True,exist_ok=False)
    if hidden and extra:raise ValueError("两种试验需分开运行")
    arms={'other_pair','rule_only'} if extra else {'by_case','by_decision'}
    if hidden:arms={'cases','swap'}
    jobs=[j for j in prepare(seed, hidden=hidden) if j['arm'] in arms]
    write(root/'plan.json',{'version':VERSION,'settings':model_settings,'run_order':jobs,'seed':seed})
    out={}
    for n,j in enumerate(jobs,1):
        item=root/str(n)
        item.mkdir()
        def save(step,tag,x):
            write(item/(step+'_'+tag+'.json'),x)
        try:
            lead=trial(j,writer,save)
        except Exception as ex:
            write(item/'failure.json',{'type':type(ex).__name__})
            raise
        out.setdefault(j['probe'],[]).append((j['arm'],lead))
    rng=random.Random(seed+2)
    text=['# 匿名试读','各组哪一篇最想继续看？哪一篇可以直接用？可以都选或都不选。请圈出影响决定的一处。']
    mapping={}
    for i,title in enumerate(out):
        rng.shuffle(out[title])
        for idx,(cond,story) in enumerate(out[title]):
            tag='甲乙丙丁'[i]+str(idx+1)
            mapping[tag]=[title,cond,digest(story)]
            text.extend(['## '+tag,story.replace('\n','  \n')])
    write(root/'private_key.json',mapping)
    (root/'匿名试读.md').write_text('\n\n'.join(text),encoding='utf8')
    return root/'匿名试读.md'
