# 从多视角求局部形态键

此步骤只适用于**同一静态姿势、已知相机、确知对应顶点**的 Blender 工程。若输入是不同时间的截图、只有参考画、无法还原镜头、已有视角相关变形，停在[普通配准](guide.md)。不从单图推算深度。

## 在编辑副本中准备

1. 固定一个中性表情和一帧。准备两个以上角度有明显差异的机位。使用 0.2.1 的[工作台](studio.md)从同一份已保存工程拍摄的矩阵。`camera` 表示机位名称，`clip_from_world` 表示实际投影。经 marks.html 保存时保留矩阵和原始摘要。不要把 GLB 的截图绑定到另存的 Blender 文件。使用方形像素、完整画幅，禁用渲染边界和后期裁切。每个机位都来自同一编辑副本。工作台使用正交投影。旧图和只有相机名称的清单可做二维诊断，三维绑定要用带 `scope` 和 `capture_hash` 的新拍摄记录。
2. 目标需为本地单用户网格，去掉实时变形影响。已有相对形态键全部设 0。局部工具要求该对象没有活动修改器和约束。使用中性控制网，保留原绑定工程。核对真实单位，不能对相对比例套毫米限制。拍摄时不要临时覆盖表情键。
3. 创建局部可动顶点组，例如 `Adjust`。选一个或多个保护组，例如 `Keep`，只要权重大于零就锁住。目标顶点在可动组的权重为 1。遮挡边、眼睑开合缝、唇缝等不要跨过去。手工核对顶点号。
4. 由 AI 对照原图，用 [points](guide.md#points) 或 [marks.html](../scripts/marks.html) 取点。每个机位给 camera、frame、pose、size、image、reference、reference_size。3 个以上分散的 fit 点、至少 1 个独立 check 点、要修的 edit 点。两视图必须指向相同的真实点。不能把两个角度的轮廓最外点直接当成同一顶点。
5. 复制 [pins.json](../examples/pins.json) 并换掉示例名、组和顶点号。`landmarks` 可绑定 fit 点，删去不确定的对应。`pins` 只列 edit 点，name 与标点名一致。检查图和编辑工程一经更换，就重新绑定。

## 操作

以下用同一任务目录。各输出文件名必须未被占用。只在受信任的工程上运行。若禁用自动脚本会改变驱动器，先在编辑副本固定姿势。

```sh
blender --background --disable-autoexec work/face.blend --python-exit-code 1 --python scripts/project.py -- work/pins.json work/job.json work/bound.json
python scripts/guide.py work/bound.json work/review --pictures
blender --background --disable-autoexec work/face.blend --python-exit-code 1 --python scripts/pins.py -- work/pins.json work/bound.json work/review/report.json work/prediction.json
```

`project.py` 读取对应相机、顶点和实际画面。只对实际入镜的求值几何构造 BVH，取最近命中。另一对象在容差带内时返回 `ambiguous`。缺失范围、帧、投影或几何不一致时不写入。`outside`、`no_hit`、`occluded`、`manual_mismatch` 分别为出画、未命中、被遮挡和人工标点与投影不符。它们不参与求解。没有原始观测的点保持空值，标为 `unobserved`。check 点不吸附。bound 与 job 放在同一目录，保存原标注、可见性和工程摘要。

审核 `next.md` 和 `prediction.json` 后，确有必要才执行下面一步。它重新核对工程、报告、输入图和顶点，另存一个副本。形态键初值为 0。

```sh
blender --background --disable-autoexec work/face.blend --python-exit-code 1 --python scripts/pins.py -- work/pins.json work/bound.json work/review/report.json work/applied.json --copy work/candidate.blend
```

在副本中逐步调到 1。核对正面、斜侧、侧面、反方向以及独立 check 点。检查眼睑、唇角、耳廓、附着细线。发生退步立即回到 0。最终交付前恢复角色实际的变形与材质，再查同机位。`predicted_px` 只代表投影预测，不能写成已渲染效果。

只用相同任务的完整 `ink-review-2` 报告。换图、改标点或改动绑定后重新生成报告，不能手改决策字段。保持一份未动过的认可工程。

## 为什么会拒绝写入

|情况|动作|
|---|---|
|参考点对不上、视角标错、工程摘要变化|确认原帧和图像来源，重新绑定。|
|单相机或相机太接近平行|补不同方向的相机。不要增加无依据的深度。|
|同一顶点在两个相机需要互相矛盾的位移|改查姿势、透视和画风取舍。|
|蒙版保护、面法线大幅转动、局部面积骤降|缩小位移，检查控制环和保护组。|
|仍有保护项退步、可见交线、远眼重现或定位不稳|先解决上游记录，避免在错误输入上改形。|

## 计算边界

- 根据真实相机投影矩阵对顶点求屏幕坐标导数。按置信度与画幅加权，解带阻尼的三维最小二乘。置信度由标注提供。默认条件数上限 12，阻尼比例 0.004，单点移动上限 1.2 mm。原始需求超过上限 4 倍或任一机位变差超过 0.45 px 时停止。
- 仅沿允许移动的网格边传播，按测地距离衰减。保护组不参加传播。每点控制半径 `radius_mm` 默认 8 mm。多点共享影响区会归一化。候选作用于整套几何。
- `keep_rings` 在保护组外围再锁 0–8 圈相邻顶点，默认 0。`edge_limit` 默认 1.5，边长新旧比须在其倒数到该值之间。`area_limit` 默认 1.8。记录 `review_other_views`，还要复查拟合角度中的非目标区域和附近接触。
- 默认吸附容差 2.5 px、遮挡容差 0.4 mm、局部最大法线变化 32°、面积比例下限 0.55。只检查实际移动顶点邻域。形变后自交、邻束相交、真实受光和神似度仍需单独验收。上述值是优化版起点。
