# Ink Character · 二次元角色建模

**简体中文** ｜ [English](README_EN.md)　　 [原版](https://github.com/fengran025-star/ink-character-original) ｜ **优化版 0.2.1**

给能看图、运行本地工具的 AI 使用。从参考图起稿，也能接手 Blender 和 GLB 模型，按同一动作、同一机位修脸、表情和发束。

[下载独立技能包](https://github.com/fengran025-star/ink-character-enhanced/releases/download/v0.2.1/ink-character-enhanced-skill.zip) · [下载含安装器的工具包](https://github.com/fengran025-star/ink-character-enhanced/releases/download/v0.2.1/ink-character-enhanced-repo.zip) · [SKILL.md](skills/ink-character-enhanced/SKILL.md) · [工具索引](skills/ink-character-enhanced/references/tools.md)

<!-- local-gallery:start -->
[![高木同学校服模型的全身、斜侧与闭眼笑，同机位的成图、网格和灰模](gallery/showcase.png)](gallery/showcase.png)

[背面和更多角度](gallery/views.png)　·　高木同学校服造型 R20。每行从左到右依次是成图、网格、灰模。这组图来自原项目。

> 《擅长捉弄人的高木同学》（原作山本崇一朗）的非官方建模练习，仅作效果展示。相关权利归各自权利人。项目与官方无关联，不提供该角色模型或素材下载。展示图片不在 MIT 许可范围内。

### 正面像不像，先把两张图的眼距对齐

[![双眼配准，左为动画正面参考局部，右为已有模型 R20，另看鼻尖、下巴和嘴角](gallery/landmarks.png)](gallery/landmarks.png)

左侧摘自[电视动画《擅长捉弄人的高木同学》](https://takagi3.me/1st/)的正面画面，编号 06 是旧工程的参考图号。右侧是 R20。用双眼中心等比缩放、旋正，再看**没有用来对齐的下巴**。两边的颏底几乎在同一高度。原图笑线两端翘得更高，成图的笑线较平。如果要继续修，先看嘴角和眼神，保留下颌。帽檐挡住了发际线，这一帧不能用于判断发际高度。

<details>
<summary>查看轮廓取点工具</summary>

![正面发型的左右边界采样](gallery/outline.png)

同一张图上分行取左右外缘。遇到遮挡保留空值，转到侧面再定深度。两张工具截图使用已有素材展示操作。

</details>

<!-- local-gallery:end -->
**[0.2.1 更新](CHANGELOG.md)**　复拍会核对对象范围。标注时可跳过单侧遮挡。初稿会分别记录测量值和控制网读数。精细外观仍需 AI 根据每个角色的参考继续制作。

## 怎么用

安装后，把图片或项目交给 AI。可以直接说下面这样的话。

> 用 $ink-character-enhanced 看这组参考。先告诉我还缺哪些角度。保留我喜欢的笑脸，按这个角色自己的比例起稿，再给我看同机位的全身、网格和灰模。

> 这个 GLB 正面像，转过去眼神就变了。先摆到参考图的姿势，找出远眼从哪个角度开始不对。别改我认可的正面。

你可以随时说图号、圈出问题，或一笔描出想要的走线。AI 负责找图、量点、运行命令和整理结果。需要补图时，先由你决定是否生成，再逐张确认用途。没有回复的图保持待定。

|手上有什么|AI 接下来做什么|
|---|---|
|[一张或一组参考图](skills/ink-character-enhanced/references/build.md)|按方向、表情和用途分类。把看得到的比例、指定值和未知深度分开，生成可编辑的静态初稿。|
|[已有模型](skills/ink-character-enhanced/references/studio.md)|盘点网格与表情，按多个动作统一取景。保留镜头和画幅，改后复拍并输出差异区域。|
|[画圈反馈或两幅图](skills/ink-character-enhanced/references/guide.md)|分开定位点、验收点和修形点。只有输入可比才评估修改，保护已认可的角度。|
|[明确的三维对应点](skills/ink-character-enhanced/references/edit.md)|由多个机位求出局部修形候选，保留旧网格和回退依据。|
|[发丝交叠或折线](skills/ink-character-enhanced/references/hair.md)|用原色、灰度、分色和几何交线区分遮挡、穿插与光照。|

## 安装与升级

**只安装技能**　把独立包解压到 `$CODEX_HOME/skills`，默认是 `~/.codex/skills`。确认入口为 `ink-character-enhanced/SKILL.md`。在新会话中调用 `$ink-character-enhanced`。其他 AI 可以直接读入口文件。

**从工具包或仓库安装**　解压后进入根目录。依赖按任务准备，安装器不会联网下载软件或模型。

```sh
python ink.py doctor
python tools/install.py
```

已有同名目录时先用 `python tools/install.py --upgrade --dry-run` 查版本，再执行 `python tools/install.py --upgrade`。旧版备份到技能父目录旁的 `ink-character-backups`。遇到本地改动，先检查差异。只有决定整份备份并替换时才加 `--backup-modified`。可用 `--to` 指定其他技能父目录。

## 给 AI 的命令示例

在仓库根目录或技能目录运行。把 `work` 换成独立工作目录。下面假定两份模型已在手，输出使用新路径。

```sh
python ink.py doctor --json
python ink.py inspect work/hero.glb work/summary.json
python ink.py capture work/hero.glb work/take01 --board
python ink.py capture work/revision.glb work/take02 --match work/take01/rig.json
python ink.py compare work/take01/job.json work/take02/job.json work/diff
```

从图片开始时走 `refs → points → draft → build`。[量点示例](skills/ink-character-enhanced/references/guide.md#points)可直接写入坐标。`python ink.py annotate` 打开可选的离线复核页，可续改和导出同一份标注。`review` 先检查文件、机位和点位。遇到 `hold` 先修输入。AI 只需先读 `next.md` 和选中的局部图。

|任务|依赖|
|---|---|
|基本命令、整理参考、读取 GLB、计算已有点位|Python 3.10+|
|从图片记录点位、对比、排版|`python -m pip install "Pillow>=10"`|
|建形、拍摄、网格与动作|带 Python、NumPy 和 glTF 的 Blender，按 4.5 LTS 至 5.x 接口编写。Cycles 自动选设备，可指定 `--device cpu`。|
|按需使用|分色扫描用 Node.js。取帧用 Node.js 和 FFmpeg。矢量路径用 svgpathtools。浏览器拍摄及历史预设见[工具索引](skills/ink-character-enhanced/references/tools.md)。|

静态初稿还要继续处理局部布线、动作、绑定与材质。新增 Blender 流程未另行建模、实机渲染或测速。`doctor` 只检查能否找到程序和依赖。

## 来源与许可

[原版](https://github.com/fengran025-star/ink-character-original)保留真实制作过程中的参数和失败案例。优化版将这些判断拆成可替换的步骤和本地工具。采用新角色时，使用自己的参考、姿势和比例。

自有代码、原创说明和接口示例采用 [MIT](LICENSE)。[使用范围与署名](NOTICE.md) · [研究来源](skills/ink-character-enhanced/references/sources.md) · [历史案例](skills/ink-character-enhanced/references/evidence.md)

`python tools/package.py` 生成独立技能包与带安装器的工具包。两者均不包含展示图片。
