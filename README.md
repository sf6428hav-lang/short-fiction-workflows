# 鬼妈妈同人游戏

网页角色与接入测试 · Rainwalk 01

![角色的正面、侧面和背面](Rainwalk-Views.png)

## 直接查看

下载文件后用支持 WebGL 2 的浏览器打开。两个 HTML 都内嵌依赖及模型，可以独立运行。

| 文件 | 用途 |
| --- | --- |
| [Rainwalk.html](Rainwalk.html) | 独立角色预览。拖动旋转，滚轮缩放，可切换视角、动作与光照 |
| [Rainwalk-Game.html](Rainwalk-Game.html) | 原网页的角色接入测试副本。按 V 或点切换按钮比较角色，第四章可直接进入卧室 |
| [Rainwalk.glb](Rainwalk.glb) | 独立骨骼模型。Y 轴向上，+Z 朝前，含 Idle、Walking 和 Running |
| [00-READ-ME.txt](00-READ-ME.txt) | 给 Gemini 的任务书和验收说明 |
| [Gemini-Source.txt](Gemini-Source.txt) | 无法读取压缩包时使用的纯文本任务书和源码 |
| [baseline/original.html](baseline/original.html) | 接入新角色之前的用户原始网页，供非破坏式对照 |

## 协作范围

- 主角单独维护，卧室和镜头的后续改造在另一份工程里进行。请按需移植角色适配层，保留对方更新的场景、剧情和交互。
- make.py 保存几何体、顶点色、绑定和动作的生成逻辑。adapter.js 处理模型加载及动画，integration.js 连接游戏主循环。
- 模型包含 18 个关节，9 个材质批次，66,154 个三角形。夜间衣服通过调色区分，独立睡衣尚未制作。其他角色和床上娃娃仍用原有模型。
- 角色预览、第四章进入与角色切换已检查。尚未逐章验收完整游戏，原网页的灯具遮挡、任务冲突和通道原路返回问题未包含在本次角色版本中。

## 开发与验证

只看角色或玩测试版无需安装任何运行环境。要重建时，请在单独的工作副本中执行。make.py 和 build.cjs 会写入同名模型和预览网页。

```sh
python -m pip install numpy
npm ci
python make.py
node validate.mjs
node feet.mjs
node build.cjs
python merge.py baseline/original.html test-copy.html
```

基于 Python 3.12、NumPy 2.3.5 和 Three.js 0.188.0 测试。merge.py 要求目标文件不存在，且原网页的插入点能唯一匹配。新工程如已替换角色系统或修改了主循环，应先检查差异。

目前是非官方同人项目的开发测试副本。Three.js 的许可文件见 [THREE-LICENSE.txt](THREE-LICENSE.txt)。
