# 渡稿 2.0 构建交接

本包为独立的 RC1，保留 1.0 作为原型。按作者最新要求先构建，验收后置。未发布公网，未连接真实模型，未将虚构结果视为服务商响应。

## 分工

- 网站处理流程、版本、草稿、知识库引用、上游交接、模型请求、任务恢复、可配置校验和导出。
- 研究线提供实际提示词、创作方法、模型自检规则及需要关联的知识内容。正式服务启动时不加载 tests/fixture.mjs，不依赖任何 1.0 提示词文件。
- workflow.json 只声明三个入口、默认节点列表、结构依赖、字段和输出形式。dependencies 决定先后与版本失效，inputs 决定实际可用的内容。移除输入字段不会取消结构依赖。更改流程文件前备份数据库，已有项目保存自己的节点配置，框架变更没有自动迁移。

## 提示词配置包

打开作品 → 接口与配置包 → 导出配置 JSON。研究线可以只交付少量节点。以下为单篇入口空配置示意，不包含任何创作提示词。

```json
{
  "format": "dugao-config/1",
  "entry": "single",
  "nodes": {
    "front": {
      "system": "",
      "prompt": "",
      "model": "",
      "params": {},
      "stream": false,
      "inputs": {
        "导语": "plans.text",
        "逻辑锁": "locks.text",
        "思路": "locks.fields.思路",
        "文风参考": "locks.fields.文风参考"
      },
      "fields": ["前文要求"],
      "kind": "chapters",
      "path": "",
      "columns": {},
      "size": 4,
      "start": 1,
      "prefix": "导语",
      "checks": {},
      "audit": "",
      "auditModel": ""
    }
  }
}
```

|入口|入口节点，之后进入公共流程|
|---|---|
|single|source → split → directions → plans|
|multi|mix → options|
|idea|idea → ideas|
|公共|locks → front → back → book → review，另有 book → analysis → improve|

- 配置按节点的顶层键合并。未列出的节点与属性不变。inputs、checks、fields、params 等对象或数组整项替换。导出的包不含知识库 ID，导入时保留目标原关联。换机器后在「节点设置」手动关联各库版本。导入不执行脚本，不自动发送请求。已有作品请先保留副本。
- `{{input}}` 为上游字段和作者输入构成的对象。按需取 `{{input.导语}}` 等子项。素材节点另有 input.materials，选案有 input.size。`{{size}}` 和 `{{start}}` 为节点数量和起始序号。变量为点路径，无表达式求值。只有系统提示词时，用户消息默认为完整输入。两项为空时不调用生成。
- `{{knowledge}}` 为选中资料的标题与内容数组。未引用时，已勾选的资料自动附到消息末尾。自检使用独立模板和 `{{output}}`，默认沿用本步参数和知识库，可指定独立模型。发送前核对完整消息。
- 绑定支持上游的 .text、.fields.字段、.data、.selected、.selected.notes 及下级路径。.text 是默认交接文本，.data 包含完整结构，.selected 是选中方案。把完整数据绑定给下游会让附表及其他候选也可被发送。
- 模型输出 kind 可为 text、json、choice、locks、chapters。path 从返回 JSON 的指定点路径取内容。choice 接受字符串数组或含 text、title、notes 的对象数组。locks 接受字符串数组或含 text、title、source 的数组。chapters 默认为章节文本数组。columns 可把对象数组的字段映射至标准字段，例如 `{"text":"正文","notes":"附表"}`。调整结构后请同步调整下游路径。
- checks 支持 unit（compact / han / all）、scope（each / total）、mode（block / warn）、min、max、line，以及字符串数组 required、forbidden、manual。空对象只做结构检查。params 支持 temperature、top_p、seed、max_tokens、max_completion_tokens、response_format。网关支持情况以实际路由为准。
- 任务由每次预览产生独立 ID。针对同一 ID 再次提交不会重新发送。显式单独重跑会按当前配置和草稿生成新预览。若要用原始配置重跑，先按原任务建副本。

## 文件分工

|文件|用途|
|---|---|
|server.mjs|静态资源白名单、同源接口、SQLite 版本记录、串行队列和恢复|
|engine.mjs / public/core.mjs|节点快照、变量渲染、上游检查、解析、字数与可配置校验|
|gateway.mjs|OpenAI 兼容 Chat Completions，普通 JSON 与 SSE|
|public/|中文编辑台、项目与版本、配置包导入导出|
|demo.mjs / tests/fixture.mjs|独立临时库、虚构素材和本机模拟响应，不能用于评价创作质量|
|live-smoke.mjs|显式授权的一次真实接口联调工具|
|build.mjs|脚本语法和资源、默认配置结构检查，不执行创作链路|

## 待验收清单

下列项目均未签收。后续证据应注明版本、时间、运行环境、真实或模拟来源，隐去密钥和私人稿件。

|项目|验收时要核对的证据|
|---|---|
|三个入口|单篇拆表与方向、多篇数量限制、直接脑洞、一案与五案的选择及修改前后记录|
|节点隔离|单节点更换提示词、模型、知识库、绑定及输出字段前后的配置版本与发送预览，旁支配置不变|
|作者确认|单独重跑，结果不会静默替换编辑内容，历史能恢复初稿与配置，副本与原作分离|
|交接|核对选定导语、前文、逻辑锁的确认版本，换稿后旧续写被拦截，最终 TXT 保留引号、空格和空行|
|校验|逐章和总量边界，手改后重算，行长和词条阻断，改成提醒模式后可确认，模型自检仅独立记录|
|任务恢复|刷新、服务重启、排队恢复、断流残稿、取消、超时、格式错误修复及重复提交次数|
|审稿|采纳前后文本与源版本，分析建议不直接写回章节|
|真实接口|自有 Gemini 兼容网关的模型 ID、HTTP 状态、结束原因、用量和实际账单。短请求与长正文分别记录|
|第三方能力|检测、去痕尚未接入或验证。服务器部署、移动端完整操作、备份恢复演练及多用户权限未验收|

当前不含自动断点续写、跨设备账号同步或 1.0 数据迁移程序。
