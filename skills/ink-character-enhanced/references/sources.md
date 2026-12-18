# 资料、版本与采用范围

核对日期为 2026-12-18。优先查看 2026 年 11 月及以后更新的项目，较早项目用于追溯思路。下面的日期是所读 Git 提交日期，点击进入固定版本。这里列出的公开案例提供设计线索。未运行外部工程、复刻其模型、搬入插件或使用对方的图作展示。优化版工具是根据本项目的实际问题另行编写的，旧工具沿用本项目原做法。

## 先看原记录出现过的失败

|原问题|检查顺序|工具可以给出的证据|仍交给人判断的事|
|---|---|---|---|
|正面好，斜面眼神变了|先复现镜头，再看远眼是否重新露出，检查表情起止帧|可见像素、独立验收点、表情幅度|是否仍然神似|
|网格没报错但成图仍有断片|看原色、分束、灰度，再核遮挡和交线|轮廓折点、邻束交线、可见邻域|交叠是否自然|
|一次修整伤到旧机位|固定认可版、图纸与相机，分开定位点、验收点和修形点|同基线变化、保护项退步、输入摘要|保留哪一版|
|姿势改变后色块突兀|同帧对照无光照、灰模、原色|亮度和 RGB 中位数之差|哪些差异属正常受光|

## 项目代码与技能

|所读文件|提交日期|许可线索|采用的判断|本包落点|
|---|---|---|---|---|
|[icesixgod/awesome-astra-blender-characters](https://github.com/icesixgod/awesome-astra-blender-characters/blob/2b54222f8d39db7ba7ae7444d6fec985be7ad5b1/skills/blender-character-workflow/SKILL.md)、[validate.py](https://github.com/icesixgod/awesome-astra-blender-characters/blob/2b54222f8d39db7ba7ae7444d6fec985be7ad5b1/scripts/validate.py)|2026-09-10|MIT|先按目标列出转面和交付证据。保留广角度检查，但初看只取少量代表图。补图由用户指定用途。|refs.py、标点页|
|[EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-asset-qa/scripts/qa_check.py)、[review_shots.py](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-asset-qa/scripts/review_shots.py)、[shapekeys.py](https://github.com/EL4CTEO/blender-skills/blob/164b01d081a3a45920402b527c0dddb4b02a3b14/skills/blender-facial-shapekeys/scripts/shapekeys.py)|2026-12-16|MIT|检查求值后几何与交付画面。读形态键的结构和范围只能证明控制存在，表情仍要在图上复核。|topology.py、response.py|
|[arjun988/blender-skills](https://github.com/arjun988/blender-skills/blob/7b6c2b12b00c9774d4e504f785db32ce9761f250/.claude/skills/character-artist/references/facial-topology.md)、[groom-flow-regions.md](https://github.com/arjun988/blender-skills/blob/7b6c2b12b00c9774d4e504f785db32ce9761f250/.claude/skills/hair-groom/references/groom-flow-regions.md)、[qa-verdict-template.md](https://github.com/arjun988/blender-skills/blob/7b6c2b12b00c9774d4e504f785db32ce9761f250/.claude/skills/qa-review/references/qa-verdict-template.md)|2026-12-10|MIT|眼口变形区域与发流分区需要明确的控制边。拆出环线、分区、未确认项。|topology.py、geometry.md|
|[GrinningStudios/blender-character-workflow](https://github.com/GrinningStudios/blender-character-workflow/blob/cae9df0577109fee5a5d1abf97bb9e5bee97df5e/docs/Study.md)、[eye_response.py](https://github.com/GrinningStudios/blender-character-workflow/blob/cae9df0577109fee5a5d1abf97bb9e5bee97df5e/blender-character-workflow/scripts/eye_response.py)、[multiview.py](https://github.com/GrinningStudios/blender-character-workflow/blob/cae9df0577109fee5a5d1abf97bb9e5bee97df5e/blender-character-workflow/scripts/multiview.py)、[quad_quality.py](https://github.com/GrinningStudios/blender-character-workflow/blob/cae9df0577109fee5a5d1abf97bb9e5bee97df5e/blender-character-workflow/scripts/quad_quality.py)、[LICENSE](https://github.com/GrinningStudios/blender-character-workflow/blob/cae9df0577109fee5a5d1abf97bb9e5bee97df5e/blender-character-workflow/LICENSE)|2026-12-17|技能目录 MIT|研究记录显示，结构清单通过后，脸颊、瞳孔和隐藏面仍可能出错。保留异议，不给美感打总分。|guide.py、response.py、pins.py|
|[sean-sunagaku/ai-girl-3d-benchmark](https://github.com/sean-sunagaku/ai-girl-3d-benchmark/blob/6f80251a779dba5baf2b0a6cd7c69208dc17dea6/runs/2026-11-18/procedural/gpt-6.2-astra/face.py)、[groom.py](https://github.com/sean-sunagaku/ai-girl-3d-benchmark/blob/6f80251a779dba5baf2b0a6cd7c69208dc17dea6/runs/2026-11-18/procedural/gpt-6.2-astra/groom.py)、[report.py](https://github.com/sean-sunagaku/ai-girl-3d-benchmark/blob/6f80251a779dba5baf2b0a6cd7c69208dc17dea6/runs/2026-11-18/procedural/gpt-6.2-astra/report.py)、[ASSET-LICENSE.md](https://github.com/sean-sunagaku/ai-girl-3d-benchmark/blob/6f80251a779dba5baf2b0a6cd7c69208dc17dea6/runs/2026-11-18/procedural/gpt-6.2-astra/input/ASSET-LICENSE.md)|2026-11-19|代码 MIT，示例输入另列|对照眼窝拟合、分层发束与脚本里的正交机位投影。正式成图与诊断图职责不同，不能用景深掩盖转面。|相机登记、投影、成图与诊断图分开|
|[banipest/deepseek-chan-3d](https://github.com/banipest/deepseek-chan-3d/blob/37f99bf16377a1a25cc6bcf35662be366e030a56/README.zh-CN.md)、[lens.py](https://github.com/banipest/deepseek-chan-3d/blob/37f99bf16377a1a25cc6bcf35662be366e030a56/scripts/lens.py)、[emotions.py](https://github.com/banipest/deepseek-chan-3d/blob/37f99bf16377a1a25cc6bcf35662be366e030a56/scripts/emotions.py)|2026-12-13|MIT|查看眼面查询、睫毛与独立的表情调度。保留自己的眼区拓扑，在同机位检查每只眼的可见变化。|response.py、guide.md|
|[CharlieDreemur/Anyone3D](https://github.com/CharlieDreemur/Anyone3D/blob/3cb891e30a002d7b62c56559859a10bafbe1e032/README.zh-CN.md)、[fit.py](https://github.com/CharlieDreemur/Anyone3D/blob/3cb891e30a002d7b62c56559859a10bafbe1e032/scripts/fit.py)、[marks.py](https://github.com/CharlieDreemur/Anyone3D/blob/3cb891e30a002d7b62c56559859a10bafbe1e032/scripts/marks.py)、[fitting.md](https://github.com/CharlieDreemur/Anyone3D/blob/3cb891e30a002d7b62c56559859a10bafbe1e032/references/fitting.md)|2026-12-16|MIT|参考标点到局部形变的接口。案例使用平滑场。本包按多相机共同约束和连通面传播，避免拉动空间相近的另一层。|project.py、pins.py|
|[Mistral-Yu/llm-assisted-3d-reconstruction-in-blender](https://github.com/Mistral-Yu/llm-assisted-3d-reconstruction-in-blender/blob/cce104b35423f290e0ad9501aa2d43356cb5158b/skills/llm-assisted-3d-reconstruction/scripts/audit_evidence.py)、[check_camera.py](https://github.com/Mistral-Yu/llm-assisted-3d-reconstruction-in-blender/blob/cce104b35423f290e0ad9501aa2d43356cb5158b/skills/llm-assisted-3d-reconstruction/scripts/contours/check_camera.py)、[repair_review.py](https://github.com/Mistral-Yu/llm-assisted-3d-reconstruction-in-blender/blob/cce104b35423f290e0ad9501aa2d43356cb5158b/skills/llm-assisted-3d-reconstruction/scripts/inspection/repair_review.py)|2026-12-18|MIT|相机先过稳定点，修补前后必须还能追到同一参考、配准和画面。按区域归并最值得看的证据。|guide.py、cards.py|
|[riel-gab/hairmesh](https://github.com/riel-gab/hairmesh/blob/f7187ded5911e88e58cceef23958bd1a70fa4d74/hairmesh/core/sections.py)、[guides.py](https://github.com/riel-gab/hairmesh/blob/f7187ded5911e88e58cceef23958bd1a70fa4d74/hairmesh/core/guides.py)、[blender_manifest.toml](https://github.com/riel-gab/hairmesh/blob/f7187ded5911e88e58cceef23958bd1a70fa4d74/hairmesh/blender_manifest.toml)|2026-12-05|GPL-3.0-or-later，资源另列|核对 1.2.0 的体积引导、截面和扩展接口。只与另装的扩展交换数据。独立写转向计算。|locks.py、transport.py|
|[YILING0013/quad-retopology](https://github.com/YILING0013/quad-retopology/blob/6a7879a50fd4dc2db596f2fd77a06c402ceba71f/scripts/retopo_loops.py)、[retopo_metrics.py](https://github.com/YILING0013/quad-retopology/blob/6a7879a50fd4dc2db596f2fd77a06c402ceba71f/scripts/retopo_metrics.py)|2026-12-11|MIT|同一条边经过不同顶点时可能改变方向。异常极点或分支单列，检查所选区域的实际网格。|topology.py|
|[EmuCS/FlowTopo](https://github.com/EmuCS/FlowTopo/blob/3ae57517591e1bcfb285fa6a573b9b152e589921/flowtopo/loops.py)、[metrics.py](https://github.com/EmuCS/FlowTopo/blob/3ae57517591e1bcfb285fa6a573b9b152e589921/flowtopo/metrics.py)|2026-11-26|GPL-3.0 文本|边环的连通性与表面质量需分开看。查看算法目的，未移入插件实现。|拓扑报告与手工检查|
|[Nerolithos/anime-character-modeling-skill](https://github.com/Nerolithos/anime-character-modeling-skill/blob/b8d188acff263fd18b11291812c5d571c13b4a07/references/fringe.md)、[glb_report.py](https://github.com/Nerolithos/anime-character-modeling-skill/blob/b8d188acff263fd18b11291812c5d571c13b4a07/scripts/glb_report.py)、[LICENSE](https://github.com/Nerolithos/anime-character-modeling-skill/blob/b8d188acff263fd18b11291812c5d571c13b4a07/LICENSE)|2026-12-13|MIT 范围见项目说明|结合额角、主束和发际空间检查。导出文件单独读结构。|发束约束、glb.py|
|[YiShan8787/anime-3d-modeling](https://github.com/YiShan8787/anime-3d-modeling/blob/84deda0ec60a9d97b6d7088765a69443ae564fed/skills/anime-3d-modeling/scripts/check_glb.py)、[failures.md](https://github.com/YiShan8787/anime-3d-modeling/blob/84deda0ec60a9d97b6d7088765a69443ae564fed/skills/anime-3d-modeling/references/failures.md)|2026-12-18|MIT|把二进制结构、组件计数和查看器回读分开。|glb.py、delivery.md|

[作者的讨论帖](https://www.reddit.com/r/TopologyAI/comments/1ylfejn/i_am_creating_a_codex_skill_for_modeling_faces/)对应 GrinningStudios 的工作流。其技能与 icesixgod 的早期项目存在继承关系。对照时按一条演进线理解，不能当作两组独立实测。研究记录、示例图和模型的使用范围分别看各自声明。

## 其他查阅项目

以下项目在所查快照中未确认可直接分发的统一许可。只记录观察，不含原代码、示例文件或资源。

- [GF007/character-modeling-skill](https://github.com/GF007/character-modeling-skill/blob/0f80f2ced1094f9b9344bffc465467c73be9f68e/skills/character-modeling/scripts/glb_summary.py)、[iterations.md](https://github.com/GF007/character-modeling-skill/blob/0f80f2ced1094f9b9344bffc465467c73be9f68e/skills/character-modeling/references/iterations.md)。检查导出清单和迭代回退条件。
- [ycwdjb599-hub/anime-character-studio](https://github.com/ycwdjb599-hub/anime-character-studio/blob/5a357feaf2b9271c8cddc4421896bba1c6751240/skills/anime-character-studio/references/quality.md)、[review.py](https://github.com/ycwdjb599-hub/anime-character-studio/blob/5a357feaf2b9271c8cddc4421896bba1c6751240/skills/anime-character-studio/scripts/review.py)。区分成图与局部证据，保留同一个角色的交接信息。
- [lan23333/blender-anime-skills](https://github.com/lan23333/blender-anime-skills/blob/8651f73e593901da3094e6ec67e1e5db54968775/plugins/blender-anime/skills/review/references/overlay.md)、[compare_views.py](https://github.com/lan23333/blender-anime-skills/blob/8651f73e593901da3094e6ec67e1e5db54968775/plugins/blender-anime/skills/review/scripts/compare_views.py)、[build_strands.py](https://github.com/lan23333/blender-anime-skills/blob/8651f73e593901da3094e6ec67e1e5db54968775/plugins/blender-anime/skills/hair/scripts/build_strands.py)。对照机位叠图和发束构造。对齐点和验收点分开。
- [TypeDreamMoon/DreamBlenderAnime](https://github.com/TypeDreamMoon/DreamBlenderAnime/blob/14c0036bfb11e2494672bb581d2197821693a805/skills/dream-blender-anime-character/tools/audit_flow.py)、[audit_hair.py](https://github.com/TypeDreamMoon/DreamBlenderAnime/blob/14c0036bfb11e2494672bb581d2197821693a805/skills/dream-blender-anime-character/tools/audit_hair.py)、[loop.py](https://github.com/TypeDreamMoon/DreamBlenderAnime/blob/14c0036bfb11e2494672bb581d2197821693a805/skills/dream-blender-anime-review-loop/scripts/loop.py)。阅读发流检查和迭代记录。保留最小证据摘要，检测输入未变和同一手法停滞。
- [STAR-FALL-00/multiview-character-studio](https://github.com/STAR-FALL-00/multiview-character-studio/blob/ccb9ab0ee05681a861b4a0136f3c62b45af316a5/scripts/fit_views.py)、[check_surfaces.py](https://github.com/STAR-FALL-00/multiview-character-studio/blob/ccb9ab0ee05681a861b4a0136f3c62b45af316a5/scripts/check_surfaces.py)。参考多视图和表面检查的职责拆分。明确哪些角度有证据。
- [pharrowboy/BlenderHarness](https://github.com/pharrowboy/BlenderHarness/blob/00ad24573870e0592ef1e0940a46875ec5da590a/harness/blender/worker/hh_render.py)、[hh_spatial.py](https://github.com/pharrowboy/BlenderHarness/blob/00ad24573870e0592ef1e0940a46875ec5da590a/harness/blender/worker/hh_spatial.py)。对照透明诊断图和距离查询。优先取可见、能解释用户意见的局部。

## 模型版本如何核对

- **GPT‑6.3 Astra**　[banipest/deepseek-chan-3d](https://github.com/banipest/deepseek-chan-3d/blob/37f99bf16377a1a25cc6bcf35662be366e030a56/README.zh-CN.md) 和 [CharlieDreemur/Anyone3D](https://github.com/CharlieDreemur/Anyone3D/blob/3cb891e30a002d7b62c56559859a10bafbe1e032/README.zh-CN.md) 的作者明确写出版本，另有代码可查看。可核对的是作者声明与实现，无法由代码断言每个文件由哪一个模型生成。
- **GPT‑6.2 Astra**　[sean-sunagaku/ai-girl-3d-benchmark](https://github.com/sean-sunagaku/ai-girl-3d-benchmark/blob/6f80251a779dba5baf2b0a6cd7c69208dc17dea6/runs/2026-11-18/procedural/gpt-6.2-astra/README.md)、[report.py](https://github.com/sean-sunagaku/ai-girl-3d-benchmark/blob/6f80251a779dba5baf2b0a6cd7c69208dc17dea6/runs/2026-11-18/procedural/gpt-6.2-astra/report.py) 在路径和说明中区分这次运行。[另一组建模比较](https://karasukami.com/en/news/pawel-blender-rigged-character-astra-sol-fable-comparison/)涉及不同的输入与人工处理条件。只取检查方式，不用时间或成本作性能结论。
- **GPT‑6 与 6.1**　[分模型案例页](https://carpentry-liu.github.io/awesome-astra-3d/cases/congle-ogre-comparison/)把 GPT‑6 Astra 和 GPT‑6.1 Sol 分开标注。所查资料不足以把它改称 6.1 Astra，也不能把未写小版本的 GPT‑6 自动改写成 6.0。没有为这两个精确版本找到可同等核验的角色源码与执行记录。
- 不把作者的效果、排行榜或本仓库旧展示图当作这套新工具的运行结果。跨模型的一致性来自共用坐标、参数、证据和停止条件。改善幅度尚未测量。

## 算法与接口

- [旋转最小标架论文](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/12/Computation-of-rotation-minimizing-frames.pdf) 给出双反射传播。`transport.py` 用它稳定发束横截面的局部朝向，设计旋转另行控制。不会自动消除束间碰撞。
- [一致性估计](https://scikit-image.org/docs/stable/api/skimage.measure.html#skimage.measure.ransac) 用于理解离群标记。`landmarks.py` 在少量定位点上穷举点对做确定性筛选，不需要 scikit-image。
- [Blender Object API](https://docs.blender.org/api/current/bpy.types.Object.html)、[依赖图](https://docs.blender.org/api/current/bpy.types.Depsgraph.html)用于核对 evaluated_get、to_mesh 与释放临时网格。先检查中立控制网，修改器后的结果只作观察。
- [glTF 2.0 规范](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)用于容器、访问器、图元和资源引用。`glb.py` 是只读检查，完整合规性另用正式验证器。
- [CGWORLD 的角色制作访谈](https://cgworld.jp/special-feature/202611-lasengle.html)和[动画造型案例](https://cgworld.jp/article/202302-hs-mugenup.html)用于区分几何、演出与最终镜头。原项目在人物阶段的查阅记录另见[制作流程](process.md)。

代码许可与作品授权分开处理。对方项目即使标注 MIT，也不据此打包角色设定、示例渲染、训练数据或第三方资产。使用外部项目时先看固定版本的 LICENSE、子目录许可和资源声明。

## 输入、变形与投影的实现依据

|问题|查阅内容|在这里怎样用|
|---|---|---|
|外轮廓能知道什么|[Laurentini 的多视角外轮廓研究](https://www.sciencedirect.com/science/article/pii/S1077314296905081)|按水平截面将轮廓约束相交。单图、圆度和无法看到的凹陷留作推断。工具是限定正交条件的简化建形法。|
|如何读常见 SVG|[svgpathtools](https://pypi.org/project/svgpathtools/) 的路径接口与 MIT 声明|通过可选依赖解析曲线。单独处理属性、仿射变换和历史布局条件，不加载外部内容。|
|如何取得实际网格和机位|[网格快照](https://docs.blender.org/api/master/bpy.types.BlendDataMeshes.html)、[相机矩阵](https://docs.blender.org/api/current/bpy.types.Object.html)、[渲染调用](https://docs.blender.org/api/main/bpy.ops.render.html)|从求值几何建立独立观察场景，投影矩阵和取景设置写到任务目录。|
|如何检查可见性|[Scene.ray_cast](https://docs.blender.org/api/current/bpy.types.Scene.html?highlight=ray_cast)、[BVH 查询](https://docs.blender.org/api/main/mathutils.bvhtree.html)|先判断候选交线，再看深度。细丝母束吸附显式设置最大距离。|
|为什么分表情、权重、形变|[相对形态键工作流](https://docs.blender.org/manual/en/5.3/animation/shape_keys/workflow.html)、[骨架变形选项](https://docs.blender.org/manual/en/5.0/modeling/modifiers/deform/armature.html)、[权重编辑](https://docs.blender.org/manual/en/latest/sculpt_paint/weight_paint/editing.html?highlight=vertex+weight+tool)|独立看参数、起止帧和真实几何。检查骨骼组时排除装饰性顶点组，复杂权重模式单列。|
|导出前后还要看什么|[Blender glTF 手册](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html)、[导入](https://docs.blender.org/api/main/bpy.ops.import_scene.html)、[导出](https://docs.blender.org/api/main/bpy.ops.export_scene.html)|记录导出目的和目标环境。材质、变形和动画仍依赖实际播放程序。|

API 文档可能来自不同版本。本地执行前按当前 Blender 和所用插件核对参数。此处的引用说明实现思路，不代表兼容性实测。
