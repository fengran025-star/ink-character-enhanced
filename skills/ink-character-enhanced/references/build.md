# 从普通参考图建立可编辑角色

由 AI 整理输入和运行工具。用户只需要确认风格、补充必要参考、指出哪些地方像或不像。已有模型时转到[固定机位](studio.md)。以下命令在含 `SKILL.md` 的目录执行，`work` 可替换成工程之外的工作目录。

## 1　先确认哪些形状有依据

将已获准使用的图片放进 `work/refs`。量图前统一方向和裁切，原文件另存。视频已有代表帧就直接利用，尚未选帧见[参考工具](tools.md)。先索引，再标注用途。

```sh
python scripts/refs.py --init work/refs work/refs.json
python scripts/refs.py work/refs.json work/catalog.json
```

两条命令之间由 AI 查看图并在 `refs.json` 记录下表。参考[完整样式](../examples/references.json)。图较多时按图号和缩略图筛选，细节用原分辨率核实。只把本任务有关的文件放入输入目录。

|字段|使用规则|
|---|---|
|`id, path, sha256`|图号、相对于索引的文件名、文件摘要。改过图后重新登记，旧版保留。|
|`kind`|用户原图 provided、补图 generated、未核 unknown。未核不定形。|
|`use`|定形 shape、只借姿势 pose、待定 pending、弃用 reject。补图获得用户确认后，把确认时的摘要写入 `approved_sha256`。|
|`view, pose, expression, area, character, costume`|同一角色、同套设计用固定词表。拍摄左右与角色左右分开记录。未知留空。|
|`needs`|按任务改动。每项写 `id, purpose, match`。按字段精确匹配，姿势参考不能进入定形组。抽取帧索引可用 `frame_index` 合并，路径以各自清单为准。|

先读 `missing / pending / duplicates`。分组冲突、文件变化或用途未定时补证据。`start` 用原图优先的覆盖顺序推荐最多三张开工图。后续检查仍用足够的多角度资料，保留至少一张未参与拟合的图。程序只按已填标签与文件摘要判断。需要人工或 AI 分辨近似重复、同人不同设定、镜头透视和角色左右。

在工作记录中用四行约定本轮目标。首行填识别角色最重要的两三处关系，第二行填不能动的图号和原因，第三行填从各图量到的比例，最后一行填未知、推断和撤销条件。没有证据的数值不要补齐。

|目标外形|从参考提取|转面先看|
|---|---|---|
|短发、方下颌、低眉弓|额角到鬓角的间距、下颌转角、发顶相对耳根的位置、眉眼间留白|斜侧下颌宽度、耳前缺口、后枕短束方向|
|长脸、细长眼、长发|颧区最宽点、眼尾斜率、额面与颏部长度、发束分层|眼裂透视、鼻唇深度、转头时主束与衣领的支点|
|夸张比例或图形化设计|头与全高的比例、负形、标志性轮廓、面部符号相对眼线的位置|小尺寸剪影和反方向表情。先查图形可读性，再决定哪些细节值得做厚度。|

这几种情况只提示观察方向。年龄、性别、眼睛大小、发长和颜色均以实际图为依据。先用[量尺](aesthetic.md)标全身与头部的共同高度，再分部件处理。

<a id="draft"></a>

## 先做一版可编辑的静态初稿

当参考图接近正视、人物直立、镜头畸变很小时，先用 [points](guide.md#points) 记下能看清的点。下面的像素仅演示接口，换成当前图实际读数。工作目录下已有 `refs/front.png`。不要把给用户看的拼图当量尺。

```sh
python ink.py points work/measurements.json --view front --reference refs/front.png --kind provided --use shape --measure crown=492,52 chin=492,252 floor=492,1452 headL=414,164 headR=570,164 eye_L=460,170 eye_R=524,170
python ink.py draft work/measurements.json work/draft01 --view front
```

先读 `work/draft01/assumptions.json`。`measurements` 逐项给出来源图、点名和文件摘要。`design` 是明确指定值，`overrides` 列出它取代的实测字段。`assumed` 是未观测的暂定值。只有两眼时不够定形，至少需要一组完整量尺和相关点。无图但已有设计说明时，可先 `python ink.py draft --init work/design.json`，按 [design.json](../examples/design.json) 填入有依据的参数，再执行 `python ink.py draft work/design.json work/draft02`。要合并实测和设计，把 `landmarks` 设为 `{"job":"measurements.json","view":"front"}`。配置、点表置于同目录。不要把整份示例照抄成实测。

|要控制的形状|测量和判断|
|---|---|
|全高与腰线|`crown` 到 `chin` 为一头高，颅顶不含蓬松发顶。用 `floor` 求 `heads`，加 `waist` 求腰线距支承面的全高占比。弯腰或透视缩短时不用这组推断。|
|脸宽、眼睛与嘴角|`headL/headR` 取颅面两侧。`width` 相对头高。`eye_spacing / eye_width / mouth_width` 相对颅面宽，分别用双眼、同一只眼的 `inner/outer`、两嘴角。`eye_level / mouth_level` 从下巴向上量，按头高归一。|
|肩线|`shoulderL/shoulderR` 取肩点。`shoulders` 是肩宽除以颅面宽，`shoulder_drop` 是肩线比下巴低多少头高。明显垫肩或遮挡时不取。|
|深度、下颌、发型|`depth / jaw / part / hair_length` 用斜侧、正侧、背面与设计说明决定。正视图不能量出深度。超出可用范围时改用下节的独立截面，不把实测值硬压进范围。|

`lid_top / lid_bottom` 是同一只眼垂直中线的上下眼缘，开口高度相对头高。以眼裂中心量眼距，不用会随视线移动的瞳孔。`measurements.pixels` 保存原图坐标。`control_measurements` 从起稿顶点量取正面眼口控制环、颅面宽、头高和腰线，`minus_design` 为读数减设计值。眼口宽度按设计颅宽归一，嘴高取两嘴角均值。实际颅宽受截面采样影响。肩宽、肩降是结构定位，`shoulder_guides` 与 `sleeve_start_centres` 分开看。该记录不含发型、衣袖外缘、镜头透视与材质。转面和成图仍需另查。

确认比例后才构造工作文件。

```sh
python ink.py build work/draft01/forms.json work/hero.blend
python ink.py capture work/hero.blend work/take01 --board
```

- 构造器从共用顶点的控制网生成面部、眼周、嘴部和耳根，另建眼部、发束、制服与动作占位形状。可在 Blender 按组继续改线。查看鼻唇侧深、颅顶、耳根、肩线与头发支点。局部错误从对应组修，别重置整个脸。
- `height_mm` 未知时保留相对单位。真实尺寸查明后，写入设计文件并生成新版，再给 `build` 加 `--glb work/hero.glb`。导出只是静态检查。动作、手势、完整口腔、闭眼、发束接触与绑定仍要制作和复核。
- 这一分支是新工具的静态初稿路径。下列截面路径可以单独使用，也能用于替换个别造型。不同造型先换设计依据，非人形或超出初稿参数范围时直接设计截面和控制网。

## 2　取得截面

统一为 +Z 向上，角色正面朝 −Y。相机在 −Y 为 0°，沿 +X 到 90°。水平投影为 `u=X cos θ + Y sin θ`，图像 y 朝下。以下只接受近似正交、无明显俯仰、同姿势的部件。左右斜视可补体积，近距离透视截图先校正视角。发型外轮廓不能直接拿去定颅形。

### 普通不透明图片

打开本地 [trace.html](../scripts/trace.html)，选择“同部件多视图”。同一批只量一件连续形状，例如颅面、衣袖或一束头发。依次点选上缘、下缘、固定中心轴，然后沿高亮横线点左边和右边。逐个保存同一部件的不同角度。实际图号和用途必须对应，导出 `outline.json` 放在图片旁边。

- 头尾取靠近极点、仍可分清左右的两行。相对高度和中心轴在各图取同一结构。鼻尖不宜作为整张侧脸的中心。边界完全重合或左右端点颠倒时，换一行或换图。遮挡时点「此侧不可见」，整行看不到就连点两次，可逐次撤销。
- 工具有明确坐标的场合，由 AI 直接填下列工作表。使用原图像素的左右边缘。眼尾、发际转折、下颌等位置可加密 `levels`。手工 `spans` 需要和每个高度一一对应。用户无需重画所有点。
- 单图需为该部件估计深宽比 `assume_depth_ratio`。记录为何这样选，标明侧深是推断，补图后替换。没有合理依据时保留前视草图，向用户说明缺失角度。不生成伪侧面测量值。

### 透明图、分区图或纯色背景

```sh
python scripts/silhouette.py init work/refs/outline.json work/refs/front.png work/refs/profile.png --angles 0 90
```

按实际情况改输出工作表。初始来源为 provided、用途为 pending。先写真实的来源和授权用途。透明图按 Alpha 128 划分。`mask` 可指定同尺寸标记图，`ids:[1,4]` 选择整数标签。平背景可明确给出 `background:[r,g,b]` 和 `tolerance`，逐像素按 RGB 最大通道差划分，先检查阴影是否被纳入。`roi:[x0,y0,x1,y1]` 是右下端不含的矩形。改变 ROI 或 mask 后重新定轴，原有 `top_px,bottom_px,axis_px` 写 null 可按选区重算。复杂背景优先用手工边界。

```json
{
  "id":"side",
  "image":"profile.png",
  "sha256":"替换为图片摘要",
  "size":[800,1000],
  "source":{"kind":"provided","use":"shape"},
  "angle":90,
  "top_px":120,"bottom_px":760,"axis_px":388,
  "spans":[[360,null],[null,571],[null,null]]
}
```

这是**补充机位**的字段示意，配三行 `levels:[0,0.5,1]`。只有左界、只有右界、整行缺失分别如上。完整行可用 `[219,571]`。整行也可填 `null`。每个机位都要保留相同数量的行。只有显式人工边界表支持这些空值。

单侧观测只限制一个方向。余下半平面必须能封闭且有足够角度差。某层只有一个完整方向且无其他边时，仅在明确提供 `assume_depth_ratio` 后推断深度。缺边方向过多或没有可用边时，按报错的部件与高度补图，或同时移除所有机位的该层与对应 levels 项并注明缺口。至少保留两层。`missing_edges` 按层计数，未测边的残差保持 null，`fitted` 只是拟合值。

多段前景会中止，先拆开分离物。普通单色掩码用 `ids:[255]`。多张图的轴和姿态对不齐时，以更可信的一组重算，不靠放宽误差去硬拼。

```sh
python scripts/silhouette.py fit work/refs/outline.json work/fit01
```

查看 `evidence.json`。每层按已观测方向的左右界求交，取最独立的两个方向控制圆度，并把曲面限制在全部投影视带内。方向行列式绝对值低于 0.15 时不给出多视图深度。`rounding` 从 0 的外包多边形到 1 的圆润截面。`left_px/right_px` 是拟合边减测量边的带符号偏差，`inferred_depth` 标记该层是否借用了指定深宽比。外界无法解释眼窝、唇缝、衣褶或发束凹槽，后续需要单独建形。

## 3　生成独立控制网

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/build.py -- work/fit01/forms.json work/edit01.blend
```

打开新文件，按[拍摄流程](studio.md)检查正、侧、斜、背面。`unit_mm:null` 保留相对尺度，不导出带真实标尺的 GLB。已知每输入单位对应的毫米值时设 `unit_mm`，内部换算到米。仅在已知比例时加 `--glb work/edit01.glb` 用于检查静态求值结果。组合多部件时统一单位，把 `parts` 数组放进同一份 forms，各项独立命名。不要把多个独立拟合的单位高度直接当成同一把标尺。

|构造输入|操作|
|---|---|
|`rings`|每排是同数目的 XYZ 点，同索引沿纵向连接，闭合边不重复首点。拟合结果从上往下。部件底面局部 Z 为 0，`origin` 是额外平移。|
|`path`|根到梢的三维路径。`radii` 每排两项为半宽和半厚。`initial` 为横向向量。沿路径传播截面，再用 `roll_deg` 逐排控制设计旋转。见[抽象截面示意](../examples/forms.json)。|
|`rows`|每排 `[x,y,z,wx,wy,wz,halfDepth]`。宽轴向量先投影到切平面，长度即半宽。只在给出 `flow` 时应用平滑，见[发束转向](geometry.md)。|
|路径或 rows 的截面|`sides` 控制环采样，`power=2` 为椭圆，更大时偏方圆。`profile` 可换成按逆时针排列的无自交二维点列，以半宽和半厚为单位。|
|外观|`caps` 取 both、first、last、none。`flip` 只在法线检查后使用。`subdiv` 0–3。`color` 是预览色。`ring.0000` 等顶点组用于选环。侧面 UV 沿同列贯通，封口另排。|

细丝按 `fibres:[{"id":"LineA","range":[0.12,0.86],"u":[0.2,0.24,0.22],"radius":0.002,"lift":0.001,"snap":0.02}]` 这样的格式填写，数字仅演示相对单位。`range` 是沿排号的起止比例，`u` 是绕截面一周的二次贝塞尔控制值。沿正方向跨缝可写大于 1 的连续数。最后三项为半径、沿法向抬高量、允许吸附的最大距离，和当前部件同单位。按母束求值曲面找落点。转向翻面或吸附失败时先检查采样和正反面。细丝是生成时的快照，改变母束后重新生成，绑定时给相同的变形来源。

## 4　从初形继续做精细角色

1. 用灰模确定眉弓到眼窝、鼻唇颏和耳根深度。拆分与合并控制面时按实际表情建立[眼口环线](face.md)和变形余量。独立体块相接还需要人工或 AI 在编辑网中处理接缝、布线和权重。
2. 从大束覆盖到细丝，先确认反方向，再增加高光。短发优先检查耳根、发尾露出和后枕折面，长发加肩部和动作支点。参见[发束](hair.md)。
3. 对齐骨架、裁片与姿势，按[动作](pose.md)检查受力和变形。手势先有接触点。换姿势后检查整体人物的重心和剪影。
4. 在真实目标渲染器检查材质与脸部可读性。工具生成的是可改的起点。完成身份设计、精修、实时表情、绑定及最终材质仍需执行对应步骤。
