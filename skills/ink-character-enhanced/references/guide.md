# 标点与选图

<a id="points"></a>

## AI 直接记录点位

先打开原图和对应的模型图，确定每张图实际尺寸和方向。能读到像素时，用 `ink.py points` 直接写新文件，无需让用户在页面里逐个点选。输入只在本机处理。读取图片尺寸需 Pillow 10+。下列数值只示范参数格式。

```sh
python ink.py points work/job.json --reference refs/front.png --image take01/front.png --view front --kind provided --use shape --fit eye_L=145,186/289,374 eye_R=265,186/529,373 bridge=205,233/409,465 --check chin=205,310/410,622 --edit lip_L=184,272/370,543
python ink.py review work/job.json work/r01 --pictures
```

- 以输出 JSON 所在目录为根。每点按 `名称=参考x,y/成图x,y` 写。点名固定，坐标从左上起。只测单图时改成 `--measure 点名=x,y`，输出供 [draft](build.md#draft) 读取。不确定时略过该点，不把猜测记作验收。
- 看到的是无裁切、无留边的完整缩略图时，可给 `--ref-preview 410,450 --image-preview 820,900` 指明看到的两幅宽高，程序换回各自原图像素。若是截屏内嵌的图，先单独取原图再量。启用 `--confidence 0.8` 可给这一批点设置可信度。
- 有拍摄清单就加 `--base work/take01/job.json --view current-front`，输出指定为同目录下的 `work/take01/annotated.json`。沿用已有成图和拍摄信息，参考图用该目录内相对路径。再次增补时从上一次输出接续。替换同名点需 `--replace`，旧的三维绑定失效，要重新绑定。
- 来源和用途未指定时默认为 unknown 和 pending。用户批准的生成图必须用 `--kind generated --use shape --approved-sha256` 附上确认时原文件的摘要。文件换版后重新确认。程序校验文件一致性，授权和审美仍以真实反馈为准。
- 如果有遮挡、图像缺失或用户希望直接修正，给出图片编号和最少需要确认的点。可选的离线页面能读取同一 JSON。无法定位时先看原始截图和辅助通道。

## 用页面复核或修正

手里只有两张图时，先对齐姿势。参考图与当前图可分辨率不同。每一张的标点都用原图像素坐标，原点在左上。每个机位单独配准，不把整页拼图当成单个镜头。

1. 已由 `studio.py` 或 `capture.mjs` 拍摄时，先载入该次 `job.json`。页面按当前图片的原名、像素尺寸和摘要绑定机位，项目内留存参考文件。没有拍摄清单时可以直接选两张图片。浏览器打开 [marks.html](../scripts/marks.html)。从同一任务目录选择方向已归一的 PNG、JPEG 或 WebP。先载入标注表，再用「关联图片」一次多选原文件。文件名、尺寸与摘要对上后即可继续。页面离线运行。机位 ID 固定，版本号每轮更换。再次保存同一 ID 会更新这条机位。
2. 选一个点名，左右图各点一次。点「记点」。填错可选中原点名再点，或清除当前点。先记左右眼中心与稳定的鼻根，若眼睛就是要改的地方，换用其他稳定点。不能可靠确定的点跳过。角色左右命名不要随转角交换。正面图按画面从左到右标 `eye_L / eye_R`，可点「对齐双眼」等比缩放并旋正预览。点位保留在各自原图坐标。此预览只用两点，正式判定还要用其余定位点和独立验收点。
3. 至少另留一个不用于定位的验收点。按需要把想修的点标为 edit。眼角、下巴、唇角不可互相替代。同一点不能兼任。被挡住时保留 null，不填估算值。
4. 保存机位，按需新增。单独使用时导出 `job.json`，载入清单时导出 `annotated.json`，将下面的输入名相应替换。将它与当前图片放在同一目录。脚本也能直接读取手工 JSON。见 [job.json](../examples/job.json)。其中只有示例数值。
5. 在技能目录运行以下命令。输出目录须尚不存在。点位模式只需 Python 3.10+。图片排版和 ID 分析需要 Pillow。扫描 ID 还需要 Node.js。

```sh
python scripts/guide.py work/job.json work/r01 --pictures
```

只先读 `r01/next.md`。局部图左起按标注显示定位全图、对齐参考、当前画面及可用的辅助通道。PNG 颜色不参与几何判定。看不清再调大 `crop_px` 或打开原图。保留 `report.json` 给程序读取。

## 输入字段

|字段|如何填|
|---|---|
|intent|可选的简短交接。goal 记录本轮目的，preserve 记用户认可的图号及理由，unknown 记推断，pending 记尚未处理的反馈。每项单行，最多 300 字。新一轮省略 intent 时沿用前次，写入空对象可清空。文字只作为工作记录。|
|revision|版本标识，不重复使用。|
|views|每项必须有唯一 id 与 `size:[宽,高]`。程序按 id 配对。|
|group、pose、angle、pitch、time、frame|同姿势同表情给同一 group，水平角、俯仰角单位为度。time 为秒。frame 为工程帧。未知字段省略。|
|camera、projection、lens|相机对象名、投影方式与焦距或正交跨度。三维修正使用工程内相机或 `studio.py` 返回的 `clip_from_world` 完整矩阵。|
|image、reference、wire、clay、flat、labels、mask|任务目录内的相对文件名，分别为成图、参考、网格、灰模、无光照底色、用于观看的分色图和无抗锯齿标签图。|
|reference_size、marks|填写标点时同时给参考图尺寸。每点输入 `role, ref, shot`。坐标格式为 [x,y]。可选 confidence 取 0–1，0 为跳过。|
|mirror|仅明确需要水平反转参考坐标时启用。先按对应关系命名。页面已使用统一方向图片时留空。|
|source|有标点时必须声明 `kind` 和 `use`，只有经认可的 shape 参考可定形。生成图还需 `source.approved_sha256` 与 `sha256.reference` 同值。页面在用户确认后可写入。|
|protect|在已认可机位置 true。还要保留原图与工程。程序不能替你判定图像是否更好看。|
|scale_pair|可选。两个稳定定位点名。否则使用可用定位点间距中位数为归一化基线。|
|method、focus|可选。例 `"method":"jaw-rows","focus":{"view":"front","point":"chin"}`。仅以独立验收点追踪无效重复。|

定位点按置信度作加权平移、旋转和等比缩放。枚举所有双点候选，用符合阈值的其余点选一致集合，重新拟合。两点可对齐，但无法识别谁点偏。三个以上点需要至少三个一致且过半。强度相同却互相矛盾的集合交给人复查。`mean_check` 只用 check。改变定位基准、参考、姿势或保护点集合时不要比较新旧数值。

## 复用上轮结果

```sh
python scripts/guide.py work/job-v2.json work/r02 --previous work/r01/report.json --pictures
```

- job 改版本号，保留机位 ID、姿势和参考。原图与工作图分开存。更换图后重新取得对应画面点位。若 `sha256` 已存在，替换文件但未标点会触发失配。无哈希的图片需手动确认。
- 使用 `ink-review-2` 报告。`report_hash` 检查误改，不代表来源可信。旧格式从原先认可的 job 单独重新生成，保留旧文件。先核对文件与来源，再查镜头、点位、动作与可选报告。任一阶段 `hold` 即停止，不计失败、不评分、不生成局部图。重试可将上次的 hold 报告交给 `--previous`，从 `resume` 取最后一次有效基准。对外部检查报告可同时记录 `report_sha256`，按 `reports` 的键名校验。
- 首次 `protect:true` 的报告记录认可基准。连续使用 `--previous` 时，后续版本始终对照同一基准，不逐轮挪动。要更换基准，先取得用户确认并保存旧链，再从新认可版单独开始一条记录。比较的是保护机位逐点变化。即使中间一轮缺图，`resume` 仍保留最后一次有效记录，直到对应图号恢复。丢失机位、原点变为不可见、参考或相机记录变更时先补证据。保持已认可照片和主体外观仍需视觉确认。
- 少于三个独立验收点的保护视角会提示 `sparse_guard`。点数足够也只证明局部读数，仍需看全图、轮廓、接触与其他角度。
- 如果同一方法没改善同一焦点，改查相机、遮挡或表情。`failed` 留最近 32 个不同的失败项。判别依据为方法、验收点、可比条件和可选 `hypothesis`。若新证据改变了原因，写下新假设，避免只把方法改名重试。输入与读数不变时跳过旧动作。记录变化来自标注、镜头还是实际模型。
- 输出优先级依次为保护与来源、可见交线与远眼、机位和拓扑、轮廓与光照、点位偏差。每组相近角度的同类事件只进一次摘要。所有事件保留在 `events`。直接读取 `shortlist` 即可分配工作。

### 可改默认值

```json
{"policy":{"min_span_px":16,"inlier":0.035,"point":0.045,"regression":0.012,"cards":4,"separation_deg":14}}
```

这些是优化版建议起点。定位残差以基线比例判断，最小容差 1 px。point 是提醒值，regression 是保护点最大允许新增偏差。重复方法的最小关注改善量取 regression 的四分之一。cards 限 1–12。像素小、压缩强、镜头不匹配时先改输入，勿靠放松阈值消警。

<a id="passes"></a>

## 分色与亮度检查

使用 [scan.json](../examples/scan.json) 的结构。每个机位的 mask 是整数标签 PNG，0 为背景，正整数对应部位。采用 L、P 或整数灰度。P 模式读取调色板索引。所有通道同尺寸、同帧、同相机。没有 ID 图时省略 scan。

- 工作台的 `mask_ids` 来自当前姿势的实际求值几何。它能区分“镜头前没有露出”和“标签不存在”。槽编号覆盖了物体的全部面时，应选槽编号。来自第三方的图若无标签清单，先手工核实。
- `scan.hair` 列出所有发束标签，`figure` 列出脸和手部等标签。两组不重叠，其他正数归入校服或场景遮挡。程序转成原版四类轮廓输入，长序列只保留每侧最需看的转折。
- `iris` 指当前远眼的虹膜 ID。`sweep` 对应同一表情、同一转向、同一俯仰的角度序列。角度不重复，至少要包含显露、遮住和遮住后几帧。分辨率和图层必须固定。缺失帧不能当成 0 像素。
- `light_pair` 指定两个互斥标签集。对原色、无光照、灰模的相同像素比较 8 位 L 亮度中位数。若原色差大于 light_limit（默认 8），而无光照差不超过 2，先查补光与表面朝向。这是排查方向。灰模不能代替无光照输出。
- 工作台默认不产生 `flat`。只有能在原着色流程取得同帧、同机位、同色彩约定且保留纹理的可靠底色时，才将其相对路径写到 `flat`，摘要记入 `sha256.flat`。缺失时 `flat_missing` 提醒只描述亮度差，复杂节点和透明效果回到目标显示端核实。灰模或单色替换不能充当底色。
- `scan.channel_limit` 和 `light_limit` 以 8 位通道差计。两组各自取 RGB 中位数和灰阶中位数，保留有符号差。亮度接近也可能偏色。两处没有可见像素就保留未知。
- 可选 `reports:{"review":"review.json","mesh":"mesh.json","topology":"topology.json"}` 读取[检查工具](tools.md)和[布线检查](geometry.md)的现成产物。review 和自动 scan 二选一。mesh 连接同帧机位，`mesh_views:{"12":"turn58"}` 指定交线投影所用相机对应的机位 ID。`attachments` 仅列已确认的设计接合对，例如 `[["Lock.L","Lock.L.Lines"]]`，原始命中仍留在 mesh 文件中。另设 `second_mm` 后才筛选超过该值的肩部二阶差分。帧率变化时重新定阈值。

### 成图明暗与灰模分开看

```sh
python scripts/plates.py tone work/take01/current-front.png work/gray.png --mask work/take01/current-front-mask.png --ids 3 5 --outline
python scripts/plates.py sheet work/tone-board.png work/take01/current-front.png work/gray.png work/take01/current-front-clay.png work/take01/current-front-labels.png --columns 2
```

先按实际编号换掉 3、5。`tone` 读取原色，按 0.2126、0.7152、0.0722 加权得到显示灰阶。仅拉伸选中区域，默认取第 5 和第 95 百分位，打印上下界和中位数。下一张加 `--levels 低 高` 锁住相同范围。两图分别拉伸会掩盖真实色差。`--outline` 只标选中区域内侧边缘。灰模来自几何，原色灰阶仍含材质和光照。可用 `sheet --rect` 只看问题区域。

## 用户圈画定位

原图和圈画图须同尺寸、同裁切、同构图。先看用户说的是圈问题、标遮挡还是描目标线。画面变了、标注版是拼图、色彩变化很大或不是同一帧时，直接按图号人工定位，不能把整图差异当笔迹。

```sh
python scripts/markup.py work/job.json current-front work/marked.png work/noted.json
python scripts/guide.py work/noted.json work/r-notes --pictures
```

可加 `--ink FF3333` 筛颜色。先按各 RGB 通道最大差找变化，默认差值至少 36，按 6 像素格聚类。变化过多时要求重配准。框可以合并或拆开，先看原图、笔迹图、分色与灰模。笔迹不写回网格。得到证据后另建可编辑 job，原记录保留。不得直接在带线的图片上重新测轮廓。

## 检查表情变化

[responses.json](../examples/responses.json) 是空标注模板。把 `responses` 放到机位表顶层，`rest / active` 指向两幅不同的图号。用同一相机、头部姿态、角度、画幅和投影，填入各机位 `observations` 的真实图像像素点或取 marks.shot。看不见的位置留 null。测量值不从形态键读出。

- `edge` 取从画面左至右的两个固定点。在这条基线上旋正和归一。`blink` 和 `open` 的 `probe` 分别是上缘和下缘，沿垂直方向量闭合或张开距离。`look` 的探针是一个虹膜中心，`direction` 为沿基线 +1 或 −1。
- `min_change` 相对于各自锚点距离。由当前参考的实际动作选。起点已闭、画面完全相同、点缺失或镜头不一致都返回 unknown。只有点而无图片时，`images_available=false`，不能由读数断言已见实际动作。
- 眼尾、眉、脸颊、嘴角、口腔深浅要连看起势、变化中段、峰值和回落。单个幅度符合要求不能证明表情自然。

<a id="board"></a>

## 展示板

```sh
python scripts/board.py work/job.json work/r01/report.json work/model.png front three_quarter laugh
```

把最后几个 ID 换成实际机位。每项都需 image、wire、clay、size。支持 1–6 行，默认每列宽 560 px。可自定 `caption`，中文行名请通过 `--font` 提供本地可用字体。第一排至少一组完整入画的角色全身，余下可放正面、侧面、斜侧或闭眼笑。网格需包含头部。按输入尺寸和 SHA-256 防止排版前文件被换，人工确认同机位。仅对有展示许可的成图打包。`hold` 或报告与输入不符时禁止排版。`revert`、`change_method` 或优先级 0、1 的问题未解决时，只有 `--diagnostic` 能出带明显标识的内部诊断图。不要当成最终成图。
