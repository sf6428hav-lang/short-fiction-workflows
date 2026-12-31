# 渡稿 · 工作流网站（独立定稿分支）

2026-12-31 建立。本目录是逐步讨论、验证和定稿的基线。main 不改动。

## 当前已保存

- `supernova_workbench_v6.html`：作者提供的 V6 原始网页，原样保留。当前仍为离线交互预览。
- `skills/story-short-analyze/`：完整移植 zenstory-ai/oh-story 的短篇拆文 Skill v3.3.0，包括 SKILL.md、八份 references、两份可运行原版脚本及 MIT 许可证。上游固定提交 [31cd891](https://github.com/zenstory-ai/oh-story/tree/31cd89101807a036b8be303f51dc300ccdab4cbc/skills/story-short-analyze)；原始文件未经改写。
- `决策记录.md`：逐节点讨论、确认及定稿记录。

## 尚未定稿的事项

服务器必须有 Node.js 18+、能实际执行 Skill（读写任务文件、执行脚本）的 Agent 宿主以及配置好的模型；独立 HTML 不能完成这些工作。使用自有网关时须验证 Agent 宿主与其协议和模型兼容。

拆文执行方向：保留原版 Stage 2–6、度量脚本及验收脚本。网页只负责发起任务与呈现结果；报告、节点、写作手法及元数据应保留原版文件契约。此提交只建立基线和来源，不宣称已接入或部署真实运行。

后续按作者确认逐节点定稿。禁止把模拟输出标成真实模型结果，不将待定流程硬编码成正式规则。
