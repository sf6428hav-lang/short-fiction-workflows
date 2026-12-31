# 女频短篇 · 研究候选模块 0.1

供网站开发者使用。接入前请先读同包研究说明。没有联网开关、默认模型、内置 Key、后台任务或自动改稿。所有路径均与原工坊分离。这里提供后端模块和测试页，未改线上菜单、数据库或正式路由。

## 接入方式

把 fiction_lab 整个目录复制到网站后端的 Python 导入路径，包含 manifest.json、cases.json 和 prompts。核心仅用标准库。一个作品的一个分支对应一个 Draft，禁止跨人共用。各阶段可单独调用，原始回包由宿主私下保留。分支重写前请由宿主另存旧版。

```python
from fiction_lab import make, run, Draft, assemble, digest

# 单步。writer 是网站自己提供的同步函数，接收消息数组，只返回完成后的正文。
r = run('lead', {'设定': setup, '导语任务': task, '文风': voice, '篇幅': length}, writer)
lead = r['result']['导语']

# 整链。初始材料可参照 example.json 的“背景”。
work = Draft(material)
for stage in ('learn','invent','lead'):
    work.step(stage, writer)
# 网站先显示原作批注和导语，用户确认时把最终文本传回来。
work.confirm(author_approved_text)
work.step('plan_pre', writer, 章节约定=pre_scope)
work.step('before', writer, 章节约定=pre_scope)
work.step('bridge', writer)
# 若待定不为“无”，作者先处理冲突，再按实情更新相应文字，重新交接。
work.step('after', writer, 章节约定=after_scope)
novel = work.full()
# 可选，只得阅读记录，稿件不会被改写。
work.step('read', writer, 读者范围=audience)
```

已有导语和设定时，直接 run('plan_pre', data, writer)，或在 Draft 里提供设定、后程、文风，confirm 现有导语，跳过前面环节。章节约定由网站传入，如卡前 01～04、卡后 05～11 或其他合适安排。当前 before 和 after 各交一个阶段的整段正文。长篇幅请先核对所用模型的最大输出，不会暗自截断拼接。卡前不重复发送导语给读者。全稿由 assemble 拼一次。

## 适配工坊

核过创作工坊交接包 hp/code/server.py。它有 FastAPI、原 /api/chat 入口和 _call_model_once。原函数在正文为空时可能使用其他输出，本候选调用只接纳完整的正文。新增独立路由可用下面的方式在**开发环境**挂接。

```python
from fiction_lab.web import router, one_shot
# authorize_work 由站点提供。验证登录、作品权限、配额及测试开关。
# user 应携带站点已核准的作品范围，不能直接信任请求体里的账号。
def write_for_user(user, stage, messages):
    client, model, budget = approved_model_for(user, stage)
    return one_shot(client, model, messages, limit=budget)

app.include_router(router(authorize_work, write_for_user))
```

这里的 authorize_work 与 approved_model_for 是宿主需要绑定的回调名，未指向生产站。也可直接用 make 构造消息交给原站点现有的流式客户端，等完整输出后用 parse(stage, data, raw) 分段。仅保存模型正常完成的正文，别把思考内容落入稿库。若要保留结构解析失败的正文，在宿主回调返回前归档。实验 compare 已单独保存回稿。候选端不从浏览器接收密钥或请求地址。模型上下文只取 manifest 的输入字段。模型回包作为普通文本呈现。

### HTTP

- GET /api/lab/fiction/catalog 返回版本以及八个模块的输入和交付。
- POST /api/lab/fiction/run/{stage} 接收 {"data":{"键":"文字"}}。卡前架构开始到卡后续写，另交顶层 approved_lead_hash，值是后端 digest(确认导语) 的字符串。after 还须传 data.待定 为“无”。摘要只用于对版，用户授权和导语确认由网站记录。普通 HTTP 单步不存状态，宿主需确保待定项已由作者处理、提交版本仍是当前稿。
- 成功返回 stage、version、input_hash、result 和 raw。404 表示模块不存在，409 表示版本或交接待处理，422 表示材料或分段有误，502 表示上游未交付。不会自动补发。用户变更已存结果时用 work.edit(字段, 新值) 使旧的下游结果失效。不要直接改 ready。修改章节约定时明确重跑对应阶段。作品权限、存储、并发写保护和费用控制仍在原站。
- 测试回调见 test_local.py。一个请求只跑一个模块，创作候选与现有正式版建议用不同工单和版本标识。实际消息没有 263 条全库或历史聊天。若提供特定新梗，用新题或作者约定传入。

## 比较与复核

```python
from fiction_lab.compare import compare
# writer 的模型和参数在宿主固定，下面的字典仅用于记录，不可放鉴权资料。
blind_md = compare(writer, 'trial_01', {'model': model_id, 'temperature': temp})
```

默认两题两臂，12 次调用，已有目录不覆盖。各次独立上下文，保留请求、回稿与解析结果，失败后停止。只把匿名试读.md 交给作者。private_key.json 是试读编号和试验条件的对应表，不含凭证。extra=True 另建目录才跑两个补充条件。程序不会自动选优、修稿或宣布已学会。未收费的演示运行可直接执行 python -B -X utf8 test_local.py。python -B -X utf8 -m fiction_lab.probe 只把预定输入打印出来。

本机隔离测试用 Python 3.14、FastAPI 0.111.0、配套 Starlette 0.37.2、HTTPX 0.28.1 与 Pydantic 2.13.4。默认环境的 Starlette 1.7.0 与这份旧 FastAPI 不匹配，测试依赖装在临时目录，没有改网站环境。依赖版本仅记录复现实况，部署应沿用宿主支持的组合。测试用固定文本模拟回包。接入候选包不等于已经上线或模型创作通过。

## 单独的隐性迁移检查

compare(..., hidden=True) 另有一组预设，不与 extra 同用。输入只有成对的普通版和倾向保留版，看不到四层材料里的原则、因子、差别注解或功能参照。每组内正反位置交替。两题各换一套教学例子，目标新题只在构思时出现。原作者未给新例评级，正反标签是用于教学的研究者设置。

研究者事先写下的判据与输入分离。小卖部题看一方眼中的好办法能否让另一方从相处史里读出被看轻了什么。共用直播房题看争胜者在自以为划算的情况下，能否主动替另一方解掉原有困境。其他读法若更好读请另记，不强判为差稿。新稿若仍以同样的物品、步骤和处置办法复演示范，即使通顺，也不算相应机制迁移。若学到的共同点已离题，追到 learn；若共同点贴切而故事还是原型，追到 invent；若故事换新又被写成汇报，追到 lead。这两组都只在作者看完匿名稿后再揭示对应关系。

这一轮也是 12 次预定调用。只有研究者在独立实验目录显式启动才会发生。没有自动重试和失败替换。两个留出题已进入开发资料，今后不能当真正外部盲题。新题需另留。
