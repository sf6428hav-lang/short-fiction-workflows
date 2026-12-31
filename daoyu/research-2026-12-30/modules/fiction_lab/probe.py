"""Prepare a controlled comparison. Never submit to a provider on import or when run as a script."""
from pathlib import Path
from . import make, digest, run, Invalid
import json, random
BANK=json.loads(Path(__file__).with_name('cases.json').read_text(encoding='utf8'))

def variants(probe):
    # Exact same lines, no explanatory difference in the main comparison.
    group=BANK[probe]
    pair=group['cases']
    def as_text(rows):return '\n'.join(group['guidance']+rows)
    return {
        'by_case':as_text([x for row in pair for x in row]),
        'by_decision':as_text([x for col in zip(*pair) for x in col]),
        'rule_only':'\n'.join(group['guidance']),
        'other_pair':as_text([x for col in zip(*group['swap']) for x in col])}

def prepare(seed=733, hidden=False):
    jobs=[]
    for probe, item in BANK.items():
        choices=variants(probe)
        if hidden:
            # Withhold the mechanism, the paired explanation, and any abstract plot answer.
            # Positive / negative selection is still demonstrated, with balanced order.
            choices={}
            for idx, arm in enumerate(('cases','swap')):
                lines=[]
                for j, row in enumerate(item[arm]):
                    for k in ([1,0] if j else [0,1]):
                        lines.append(('倾向保留｜' if k else '普通处理｜')+row[k].split('｜',1)[1])
                choices[arm]='\n'.join(lines)
        for name,s in choices.items():
            data={'案例':s,'参考稿':item['ref'],'作者意见':item['intent']}
            project={'新题':item['task'],'作者约定':item['terms'],'文风':item['voice'],'篇幅':item['size']}
            if hidden:
                data['参考稿']='此次只比较教学案例，无另附原稿。'
                data['作者意见']='方向标签来自研究材料，请推断转到另一种关系后仍然值得学的一点。'
                task=['女频现实。经营车站小卖部的一对老朋友，一人准备收摊。','女频轻喜。村里两个从小争第一的姑娘合用一间直播房，其中一人要照看生病的家人。'][list(BANK).index(probe)]
                project={'新题':task,'作者约定':'女性第一人称。普通人能听懂前因后果。','文风':'自然，像说自家的事。','篇幅':item['size']}
            jobs.append(dict(probe=probe,arm=name,study=data,write=project))
    random.Random(seed).shuffle(jobs)
    return jobs

def trial(job,writer,save):
    # The callback writer gets only role + allow-listed user context. save is private.
    ctx=job['study']
    for stage in ('learn','invent','lead'):
        messages=make(stage,ctx)
        save(stage,'sent',messages)
        raw=writer(messages)
        save(stage,'returned',raw)
        rec=run(stage,ctx,lambda _:raw)
        save(stage,'parsed',rec)
        if stage=='learn':
            ctx={**job['write'],'迁移':rec['result']['迁移']}
        else:ctx={**ctx,**rec['result']}
    return ctx['导语']

if __name__=='__main__':
    print(json.dumps(prepare(),ensure_ascii=False,indent=2))

