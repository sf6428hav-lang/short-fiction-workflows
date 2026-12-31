"""Optional FastAPI adapter. Mount in an authenticated host. No keys or URLs in HTTP input."""
from typing import Dict,Optional
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel
from . import run, digest, Invalid,SPECS,VERSION

class Payload(BaseModel):
    data: Dict[str,str]
    approved_lead_hash: Optional[str]=None
    class Config:
        extra="forbid"

def router(authorize, write_for_user):
    # authorize must perform the same session and work access checks as the host.
    if not callable(authorize) or not callable(write_for_user):raise TypeError('需要站点认证和模型回调')
    api=APIRouter(prefix='/api/lab/fiction',tags=['Fiction research'])
    @api.get('/catalog')
    def catalog(user=Depends(authorize)):
        return {'version':VERSION,'modules':SPECS}
    @api.post('/run/{stage}')
    def one(stage:str,payload:Payload,user=Depends(authorize)):
        if stage not in SPECS:raise HTTPException(404,'未知模块')
        data=payload.data
        if stage in ('plan_pre','before','bridge','after'):
            if not data.get('确认导语') or payload.approved_lead_hash!=digest(data['确认导语']):
                raise HTTPException(409,'请先核对已确认导语的版本')
        if stage=='after' and data.get('待定')!='无':
            raise HTTPException(409,'待定项尚未处理或缺失')
        try:
            return run(stage,data,lambda msgs:write_for_user(user,stage,msgs))
        except Invalid as err:
            raise HTTPException(422,str(err)) from None
        except Exception:
            raise HTTPException(502,'模型未交付完整结果，未自动重试') from None
    return api

def one_shot(client,model,messages,limit=8192,**host_settings):
    # use host's configured chat client, never use internal reasoning or tool calls as prose
    reply=client.chat.completions.create(model=model,messages=messages,stream=False,
                max_tokens=limit,**host_settings)
    choice=reply.choices[0]
    if choice.finish_reason!='stop' or not choice.message.content:
        raise RuntimeError("模型返回不完整")
    return choice.message.content

