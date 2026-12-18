# Ink Character · 二次元角色建模

**简体中文** ｜ [English](README_EN.md)　 ·　 Enhanced Edition

让 AI 从多角度参考建立角色，在 Blender 和实际展示端检查脸、表情、头发与动作。

<!-- local-gallery:start -->
[![高木同学校服模型的全身、斜侧与闭眼笑，按成图、网格和灰模排列](gallery/showcase.png)](gallery/showcase.png)

[查看背面和更多角度](gallery/views.png)　·　图为历史项目的高木同学校服模型 R20。成图、网格、灰模取自同一时刻和机位。优化版尚未用它重新建模。
<!-- local-gallery:end -->

[技能入口](skills/ink-character-enhanced/SKILL.md) · [从图片开始](skills/ink-character-enhanced/references/build.md) · [已有模型](skills/ink-character-enhanced/references/studio.md) · [工具索引](skills/ink-character-enhanced/references/tools.md) · [历史案例](skills/ink-character-enhanced/references/evidence.md)

## 你可以这样用

> 我有正面、斜侧和一张笑脸参考。先告诉我缺哪些角度，把这张笑脸作为保护项。按自己的轮廓建立角色，给我看同机位的成图、网格和灰模。

> 这是已有的 GLB。正面像，转过去眼神变了。先固定镜头，找出远眼从哪一个角度开始异常，别先改脸。

**看图时随时说图号。** 可以只说“右边这一撮扭了”，也可以圈出范围、描期望的边线。AI 应先说明这种反馈方法，核对你喜欢的画面，再从同一姿势判断问题。缺少参考时先列出可用资料。按你的指令生成的补图须逐张确认用途。

## 安装

仓库版解压后，在根目录执行。只安装这个技能，遇到同名目录就停止。

```sh
python tools/install.py
```

默认写入 `$CODEX_HOME/skills`，未设置时用 `~/.codex/skills`。可用 `--to` 选择其他技能父目录。单技能压缩包直接解压到技能父目录，保留 `ink-character-enhanced/SKILL.md`。新会话中调用 `$ink-character-enhanced`。其他代理可以直接读取入口文件。安装不会自动安装宿主软件或下载模型。

## 按任务准备环境

|任务|需要什么|
|---|---|
|整理参考、标点、计算比例、读取 GLB 结构|Python 3.10+。离线标注页使用支持本地 SHA-256 的现代浏览器。|
|截面提取、局部图、叠图、圈画和展示板|`python -m pip install "Pillow>=10"`，建议使用独立环境。|
|建形、拍摄、交线和形态键|带 Python、NumPy 和 glTF 功能的 Blender。目标接口为 4.5 LTS 至 5.x，实际兼容性待验证。|
|分色中的发缘和远眼扫描|Node.js。按原项目使用 24 系列即可。|
|可选输入|矢量路径用 `python -m pip install svgpathtools`。选帧用 FFmpeg。网页拍摄用 Chrome 与 `playwright-core`。旧工程的 Three.js 和 HairMesh 仅在相应预设中需要。|

## 快速开始

以下命令在 [skills/ink-character-enhanced](skills/ink-character-enhanced) 内执行。`work` 替换为单独的工作目录，输出文件和拍摄目录用新名字。

**只有设定图**　把原图放入 `work/refs`。AI 先用 `refs.py --init` 建索引，按角度与用途补标记。复杂背景可以在 [trace.html](skills/ink-character-enhanced/scripts/trace.html) 点轮廓。单图只能推断深度，缺失方向单独保留。见[普通图片到编辑网格](skills/ink-character-enhanced/references/build.md)。

**已有模型**　把 `work/hero.glb` 换成可信的 .blend 或资源齐全的 GLB。

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/studio.py -- work/hero.glb work/take01
python scripts/guide.py work/take01/job.json work/r01
python scripts/board.py work/take01/job.json work/r01/report.json work/overview.png current-front current-right current-profile current-back
```

**局部返修**　用 [marks.html](skills/ink-character-enhanced/scripts/marks.html) 读机位表，给稳定点和独立验收点分别命名。按[反馈与检查](skills/ink-character-enhanced/references/guide.md)读取 `next.md` 与当前最需要的图。修改后用 `--match` 与原机位复拍。恢复依据是被认可的版本。数值下降仍要看神情和轮廓。

## 适用范围

- 新角色从自己的比例、造型与姿势出发。[历史预设](skills/ink-character-enhanced/references/runtime.md)保留原图纸算法与运行端细节，只有明确选择时使用。
- 编辑网格需要继续完成局部布线、材质、表情、绑定和动作。几何分色无法完整呈现透明和自定义着色器，最终效果请在目标显示端复核。
- 这是优化版的公开评阅版本。新增功能经过源码、接口和包结构检查，未开展独立建模复现、实机渲染或性能测试。历史成果和新工具的能力范围分别记录。

[旧版公开评阅仓库](https://github.com/fengran025-star/ink-character-original) · [来源和采用范围](skills/ink-character-enhanced/references/sources.md) · [许可说明](NOTICE.md) · [LICENSE](LICENSE)

运行 `python tools/package.py` 生成仓库包和独立技能包，默认不带展示图片。本次开放独立评阅，许可范围见上方说明。
