# 工具索引

在含 `SKILL.md` 的目录执行。所有输出选新路径。不要在技能目录保存用户工程、私人资料或工作缓存。只读当前行关联的说明。版本要求与可选依赖见安装说明。示例仅表示接口。

|任务|入口与调用关系|打开|
|---|---|---|
|统一命令|`ink.py` 与 `VERSION`。用 `python ink.py doctor --json` 查本地环境，子命令可加 `--help`|[选路线](../SKILL.md)|
|参考盘点与选帧|`refs.py`，可选 `reference-frames.mjs`，`proportions.py` 量全身|[参考图](build.md)及下文第 1 节|
|从一张正面图起稿|`points.py` 写单图量尺，`draft.py` 输出参数依据和可编辑形状，`build.py` 构造工程|[起稿](build.md#draft)|
|轮廓和体积|`trace.html` 或 `silhouette.py` → `build.py` → Blender，`transport.py` 提供截面朝向|[建形](build.md)|
|曲线贴面|`trace.html` 或 `curves.py` → `surface.py`，仅对齐真实画幅|[表情与线条](face.md)|
|接现有模型|`glb.py` → `studio.py`，`raster.py` 输出深度可见的几何通道|[固定拍摄](studio.md)|
|接已有网页|`capture.mjs` 在本地页面调用 `inkCapture`，拍摄接口适配者返回真实角度|[网页入口](studio.md)|
|AI 取点与圈画反馈|`points.py` 或 `marks.html`、`markup.py` → `guide.py`，内部使用 `landmarks.py`、`response.py`、`cards.py`|[机位表](guide.md)|
|眼部与发缘|`passes.py` 调用 `review.mjs`，后者导入 `registration.mjs`、`contours.mjs`。`luma.mjs` 按 WebGL 通道约定读数|[图像复查](guide.md)及下文|
|求交、运动、拓扑与权重|`check.py`、`topology.py`，均在 Blender 后台运行|[几何与运动](geometry.md)|
|可逆局部修形|`project.py` → `guide.py` → `pins.py`，先有固定相机和顶点|[候选形态键](edit.md)|
|机位比较|`camera_match.py` 提供有限值、秩和数值容差检查，供拍摄、配准、动作和差异分析共用|[匹配](studio.md)|
|修改前后与展示|`changes.py`、`board.py`、`plates.py`，需 Pillow|[同尺度比对](studio.md)|
|沿用历史图纸、动作和坐标|仅按需进入 `presets/studio/`。专用输入与运行时由调用方提供|[预设接入](runtime.md)|

### 历史预设的文件边界

|类别|文件|不能自动沿用的部分|
|---|---|---|
|控制网|`author.py`、`sections.py`、`locks.py`|绘图单位、眼窝排、耳根、截面和减面量尺|
|眼与脸|`orbit.mjs`、`eyes.mjs`、`form-fit.mjs`、`linework.mjs`、`paint.mjs`、`view-fit.mjs`、`perform.mjs`|图纸槽位、脸形修正、着色、高度表和特定转头曲线|
|动作与贴图|`acting.mjs`、`acting_board.py`、`bake.mjs`|表情键、时间轴与烘焙接口|
|头发|`contact.mjs`、`dynamics.mjs`、`silk.mjs`|肩、掌、桌、头部原点和运行时材质|
|校服与动作|`blouse.py`、`blouse.mjs`、`dress.mjs`、`uniform.mjs`、`fingers.py`|原纸样、肢段长度、支点位置、布料与手势|

### 选择工具

- 直接处理不同角色的输入用 `refs / points / inspect / capture / review / compare`。输入图号和文件来自当前任务。
- `draft / build`、`silhouette.py`、`pins.py` 需要当前角色的比例、截面或绑定。模板只说明字段。
- `presets/studio` 中的控制网、眼部贴合、校服动作模块依赖特定图纸与运行时。没有配套工程时只参考其思路。历史姿势常量、布线阈值和尺寸不可直接作为新角色的验收标准。

## 1　参考图和候选图

```sh
python ink.py frames cuts.json frames-01
python scripts/proportions.py proportions.json ratios.json
```

复制 [cuts.json](../examples/cuts.json)，每项写独立 `id`、本地 `source`、秒数 `t`。路径按配置文件所在目录解析。默认输出全帧 PNG。裁切用 `crop:[x,y,w,h]`，只裁切时仍为 PNG。若再给等比例 `scale:[W,H]`，按原项目的 BT.709 输入、BT.601 输出、Lanczos、4:4:4 质量 1 生成 JPEG。其他色彩矩阵先核片源，避免套错。依次查看 `FFMPEG_BIN`、`FFMPEG`、PATH 和当前 Python 环境内的 imageio-ffmpeg。输出到新目录，`index.json` 留在工作区，勿发布含片源位置的索引。

复制 [proportions.json](../examples/proportions.json) 填 `views`。一图一项，记录唯一 `id`。图像左上为原点，Y 向下。`crown` 发顶主体、`chin` 颏底、`floor` 站立支承线上的点。`headL/R` 与 `shoulderL/R` 用于横宽，其他点算相对高度。坐姿、裁边和视角差异大的图单列。空点不参与计算。

```sh
node scripts/review.mjs examples/shots.json review.json
python scripts/plates.py overlay review.json front ref.png render.png overlay.png --marks
python scripts/plates.py sheet contact.png color.png gray.png locks.png parts.png --columns 2 --rect 120 48 510 468
```

复制 `examples/shots.json`，改成当前图的像素坐标，左上为原点。叠图需要另备与坐标对应的两张图。橙点是参考，青点是候选。并排图使用同一机位的现成图，输入顺序即输出顺序，矩形右边和下边不含。

- `shots[]` 每项给唯一字符串 `id`。配准用 `ref.eyes` 和 `raw.centres`，按画面从左到右。每点为 `[x,y]`，不可见填 `null`。`raw.yaw` 为有符号水平角。双眼不可齐见时，`ref.eyes` 只填可见的一点，`raw.centres` 仍保留两个槽。可用 `raw.near` 直接指定 0 或 1。省略时正角用索引 1，其他用 0。两图补 `nose`。
- 可选 `nose / chin / mouth / hair`，`brows` 为点数组。参考写 `iris` 和 `lids`，每个眼裂是 `[x0,y0,x1,y1]`。候选写 `irises` 和 `lifts`，后者是每眼一对上下点。明确镜像时在参考内给 `mirror:true, width:原图宽`。按像素边界坐标做 `width−x`，点位与参考图一起翻转。
- 转角扫描用同一 `sweep` 名、`angle`、`iris_px`。连续同方向、同表情、同俯仰的画面一组。`iris_px` 为该眼可见虹膜整数像素数。不可测的帧不要加进扫描组。要保留该帧的其他读数时去掉 `sweep`，不要填成 0。`returned` 是已出现、再消失、再露出的记录。
- 输出 `fit.factor`、`roll`（度）、`reading`、`loss`。定位点重合、遮挡或无独立测量项会返回 `null` 和原因，不以 0 表示成功。

- `registration.profile` 默认为 equal。需还原旧权重时写 `{"registration":{"profile":"studio"}}`。可在顶层或单项设置 `weights` 和正数 `epsilon`。例如 `{"registration":{"weights":{"chin":1.5,"eye0":0}}}`，给定的参数优先于预设，零权重保留读数。`loss` 为原平滑目标，`excess=loss−epsilon` 是去掉基线后的同量纲值。按同一权重、点集和 epsilon 比较。
- 上述 `shots` 与 `guide.py` 的 `views` 是两种格式。前者适合已有眼部数据或转面序列，后者接受任意命名的定位、验收和修形点。不要互换文件。

## 2　分色与折角

```sh
python scripts/plates.py runs parts.png parts.json
node scripts/review.mjs shots.json edges.json
```

`parts.png` 使用整数标签或调色板索引，关闭色彩变换、抗锯齿和混色。0 背景，1 全部发束，2 脸和手，3 校服与其他遮挡。输入 `shots.json` 可只写 `{"shots":[{"id":"side","mask":"parts.json"}],"paths":true}`。相对路径以配置所在目录为准。每行从 0 开始写 `[起始横坐标,标签]`，最后一段延伸到图宽。`paths` 可省略，开启后会附外缘、贴脸线和衣物边界。`contour.left/right.peak` 为最大内凹，`short` 为短弦偏离。空值表示没有连续可测区间。

`border` 可在顶层或机位行配置。`units` 默认 956，是归一化图高。`span` 默认 47，`from/to` 是从两侧可测的最上方发束行起算的范围，默认查完整高度。`minWidth=1.8` 排除过细噪点，`step=4` 阻断跨层跳点，`limit=15` 是建议复查的内凹量。单位均跟随归一化图高。左右两边分别保留有效行，单边遮挡不取消另一边。相邻行不连续时不跨空缺插值。改变裁切或图高后要重新定阈值。

## 3　仅历史预设使用的控制网

```sh
blender --background --factory-startup --python-exit-code 1 --python presets/studio/author.py -- examples/lock.json lock.blend
blender --background --python-exit-code 1 --python presets/studio/author.py -- job.json edit.blend --hairmesh edit.hairmesh
blender --background --factory-startup --python-exit-code 1 --python presets/studio/author.py -- job.json export-copy.blend --runtime-copy --glb head.glb
```

作者脚本只在新空白后台会话生成控制网。`--hairmesh` 和 `--runtime-copy` 二选一。前者需使用已启用扩展的空启动配置，不带 --factory-startup。该命令清空本次后台会话的初始场景对象，再通过已安装扩展的 Python 接口写项目，扩展未随包提供。后者保留控制网的选定环和细分修改器。附加 `--glb` 时再把生成集合的已求值网格导出，Y 向上，含 UV 与自定义属性。该 GLB 是中间文件，显示效果还要接材质。

- `job.json` 可含 `head`、`locks` 或两者，HairMesh 需要两者。`unit_mm` 每绘图单位毫米数，默认 0.565。`origin_y` 默认 310。绘图坐标 X 向右，Y 向下，Z 向前，Blender 坐标为 `(X,−Z,origin_y−Y)×unit_mm/1000`。`hm_size` 默认 0.25。
- `head` 设 `{"profile":"profile.net","basis":"drawn","sub":1}`。每行空格分隔 `Y X0 Z0 ... X21 Z21`。从额面中线绕到后中线，首尾 X 为 0，其他 X 为正，Y 递增，至少 3 排。支持 # 注释。图纸只存半边。
- 采用原坐标时可选 `basis:fixed` 或 `live`，另给 `sockets` 文件，每行 `Y Z0 ... Z11`，横坐标为 `0 7 16 29 43 60 78 96 115 130 141 152` 或自定 `rakes`。原图 Y 排如下。`ears:true` 仅适用于与该布局对齐的侧面。默认 `ear_fit:"revised"` 用后期第 8–23 排、第 15–17 列，先调第 7–24 排接缝，再只顺耳窝内层。`ear_fit:"early"` 保留早期第 9–22 排、第 15–19 列。均从 0 编号，共 34 个边界点。原坐标模式建立 Portrait 面角 UV 和局部顶点组。新角色优先按[独立截面](build.md)建形。迁移旧图纸可用 drawn，另按实际耳位布线。
```text
28 40 64 88 124 168 204 231 250 266 281 298 318 333 347 357 364 368 375 385 397 410 421 426 431 434 437 442 449 458 470 482 492 497 501
```
- `locks[]` 见 `examples/lock.json`。`rows` 每行为 `[中心X,中心Y,中心Z,半宽X,半宽Z,厚度]`，在正侧绘制。`side` 取 ±1。`normal` 用 radial 或固定 positive、negative。可选 `small:true`、`roll`（弧度）、`sub`、`step`。`reduce` 取 keep、framing、under-ear、back，默认 keep。
- `fibres` 每条 `[起点比例,终点比例,起始列,中间列,结束列,抬高,半径]`。列坐标沿截面循环。可用小数。`fine:true` 将四边细丝改成六边。编辑端封口和法线统一后，检查母束与细丝关系。

## 4　相交与运动

```sh
blender --background --disable-autoexec lock.blend --python-exit-code 1 --python scripts/check.py -- examples/check.json check.json
```

`pairs` 写对象名对，自己与自己检查单束，两个名字检查邻束。`frames` 写整数帧。`mm_per_unit` 默认按场景单位换算。采样评估后的三角形和世界变换，结束恢复帧号，不保存输入工程。只在可信工程中使用，依赖被禁用脚本的驱动器需另核动作。

- `pairs` 输出为 BVH 命中对数，`segments` 是提取的相交段数量。`bounds_mm` 给世界范围。共面、相切和拆点情况单独回看。
- 检查可见交线时再给 `"ids":{"A":1,"B":2},"passes":{"12":"locks12.json"}`。这里每个对象用独立正整数 ID，用 runs 转换。与第 2 节的四类掩码分开。可见性只接受 0.2.1 带范围和完整矩阵的同帧记录。`scope.py` 从这次实际拍摄的对象构造几何查询集合，可附 `roi:[x0,y0,x1,y1]`。`visible:null` 表示无法给出投影判断。
- 运动检查增加 `"track":["A"],"anchor":"Shoulder"`。锚点是场景中跟随肩部的对象，单位缩放。用连续帧和稳定顶点顺序。前两帧没有二阶读数。`step_mm` 为最大单帧位移，`second_mm` 为二阶差分峰值，`rms_mm` 为二阶差分均方根。比较时帧率必须相同。

`studio.py` 的 `-runs.json` 已带矩阵、对象 ID、来源文件摘要和帧号。传给 `passes` 后用同一个源文件。每帧一次检查使用一个投影。细节见[交线与深度](geometry.md)。检查直接导入的 GLB 可以用 `--model`，此时从空白后台启动，不能同时加载工程。

## 5　仅历史预设使用的运行端模块

先读[接入顺序与完整命令](runtime.md)。下列三个入口适合需要局部算法的项目。

从 `presets/studio` 导入 ESM。坐标和维度要先匹配。下列片段说明接口，变量来自调用方角色。

```js
import {eyeSampler} from './presets/studio/eyes.mjs'
import {sleevePattern, seatedPattern, pleat} from './presets/studio/uniform.mjs'
import {bakeGuides, classDesk} from './presets/studio/dynamics.mjs'

const makeEye = eyeSampler(paths)
const eye = makeEye(1, {side: .2, shut: 0, joy: .4}, faceDepth, projectEyeX)
const white = eye.patch()
const iris = eye.patch({disc: [cx, cy, rx, ry], pad: .36, tilt: 0})

const update = sleevePattern(THREE, sleeveMesh, 1)
update(elbow, wrist, shoulder, armRotation, true)
const rings = seatedPattern(THREE, seat)

const motion = bakeGuides(guides, t => ({...restAt(t), desk: true, surface: classDesk}))
const deltaCm = motion.sample(seconds)
```

- `paths.aperture` 和 `paths['profile-aperture']` 为扁平数组，起点 x,y 后跟每段两个控制点和终点 x,y。总段数偶数，末点等于起点，上下两半由内向外读取时 X 各自递增，范围 42–130。高度相对原图 203 附近的局部原点，闭眼线用整图 Y。`faceDepth(x,y)` 返回细分头面 Z，`projectEyeX(x,sign,pose)` 默认恒等，可接现有眼窝横向映射。`side` 为有符号转头量 −1 至 1，`shut` 与 `joy` 为 0 至 1。返回 positions、uv、index，单位米，Y 向上。两眼共用视线目标，各自传局部盘心和半径。高光、描线、材质由调用者提供。
- `sleevePattern` 接收 Three.js 模块、专用空网格和方向 ±1。`elbow` 与 `wrist` 是肩为原点的厘米向量，`shoulder` 为厘米空间位置，`armRotation` 把向下的上臂转向目标，使用 Three.js 四元数。输出局部米坐标，左右分支由父节点按 side 镜像 X，避免再旋转一次。原标尺肩高 109.72、上臂长 22.06。贴图上下分区，袖口靠近中界。
- `seat` 的 z、depth、top、round 单位为米，+Z 为前。`rings` 是 21 排截面，每排为前缘 Y/Z、半宽、侧面 Y/Z、后缘 Y/Z，单位厘米。第三参数可换成自有截面，第四参数为裙口后缘 Y。`pleat` 提供 16 褶、每褶 9 段的周期采样。保留自有骨架与布料绑定。
- `guides` 每项给 `centres:[[x,y,z],…]`，单位厘米、Y 向上、由根到梢。可加 `rear,freeFace,side,seed,move,radius`。历史小束 radius 大于 0 才做相邻分离。`restAt(t)` 返回 `{rest,normalY,forwardY,A,breeze}`，rest 是同顺序的扁平三维点，A 是把位移转到目标系的 3×3 列主序旋转，默认单位阵。normalY、forwardY 来自头部方向轴。`classDesk` 只匹配原桌面，用自己的 `surface(x,z)` 返回高度，无支撑时返回负无穷。`bakeGuides` 默认 16 秒，预热 250 步，walk 模式 153 步。要能为负时间提供姿势。返回的是相对位移，按 offsets 定位后插回网格截面。肩、手、衣领避让需由角色现有接触层处理。
