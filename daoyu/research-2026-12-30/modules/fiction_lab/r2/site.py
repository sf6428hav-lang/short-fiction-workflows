"""Mount in the host's own authenticated area, never on a public route."""
from . import Book, MODULES, VERSION, Invalid, sample, check, WRITING

def router(authorize,store,complete,source_for_user):
    """store.locked(user,work) yields dict; host commits it on success, with exclusive lock.
    complete(user,stage,messages) returns raw visible text, no automatic retries.
    source_for_user(user,id) must check ownership and permission and return the source text."""
    from fastapi import APIRouter,Depends,HTTPException
    api=APIRouter(prefix='/api/lab/r2')
    @api.get('/catalog')
    def catalog(user=Depends(authorize)):
        return {'version':VERSION,'modules':MODULES,'samples':list(WRITING)}
    @api.post('/works/{work}/{action}')
    def change(work:str,action:str,packet:dict,user=Depends(authorize)):
        try:
            with store.locked(user,work) as state:
                if action=='start':
                    check(not state,'该作品已有分支')
                    b=Book(packet['input'])
                    result={'ready':True}
                else:
                    check(bool(state),'无作品记录')
                    b=Book.restore(state)
                    check(packet['revision']==b.revision,'分支已更新，先重新读取')
                    result={}
                    if action=='choose':b.select(packet['id'],packet.get('edit'))
                    elif action=='decline':b.decline()
                    elif action=='confirm':b.confirm(packet['lead'])
                    elif action=='sound':
                        s=packet['stage']
                        if packet.get('off') is True:b.sound(s,None)
                        else:
                            src=packet['source']
                            raw=source_for_user(user,src)
                            b.sound(s,sample(s,src,raw,packet['excerpt'],packet['focus']))
                    elif action=='feedback':b.feedback(packet['text'])
                    elif action=='run':
                        stage=packet['stage']
                        rec=b.step(stage,lambda msg:complete(user,stage,msg),
                                   chapters=packet.get('chapters'),mode=packet.get('mode','combined'),
                                   readers=packet.get('readers'))
                        result={'out':rec['result'],'id':rec.get('id')}
                    elif action=='full':result={'draft':b.full()}
                    elif action=='status':
                        result={'directions':b.directions,'chosen':b.selected,'confirmed':b.confirmed,
                                'stages':list(b.steps),'samples':{s:a and a['source_id'] for s,a in b.anchors.items()}}
                    else:raise Invalid('无此操作')
                state.clear()
                state.update(b.document())
                return {'revision':b.revision,**result}
        except HTTPException:raise
        except PermissionError:raise HTTPException(403,'无权限') from None
        except Invalid as e:raise HTTPException(409,str(e)) from None
        except (KeyError,ValueError,AttributeError,TypeError):raise HTTPException(422,'参数不完整') from None
        except Exception:raise HTTPException(502,'未完成，未自动重试') from None
    return api
