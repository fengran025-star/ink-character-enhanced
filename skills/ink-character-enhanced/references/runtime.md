# 历史预设接入

本页只覆盖 `presets/studio/`。图纸、尺寸、动作和材质来自原项目。先验证单位、轴、UV、集合名和图纸结构。预设不含成品资产。需要从普通素材开始时，回到[独立建形](build.md)。通用脚本仍在 `scripts/`。

所有命令在技能目录执行。用工作副本，输出文件或目录起新名字。各模块按需选。下面的浏览器片段假设有 Three.js、能导入本地模块、能读取自己准备的二进制与 JSON。`head` 等变量代表已加载对象。

## 1　从图纸到头部

若只是 SVG 属性顺序、空白、分组或命令格式不同，可以用 `python scripts/curves.py drawing.svg drawing.json --studio` 替代下面第一行。归一化后须仍满足原路径 ID、闭合、锚点顺序、段数和六个轴对齐椭圆。任意新图纸见[通用曲线](face.md)。

```sh
node presets/studio/orbit.mjs drawing.svg drawing.json
blender --background --factory-startup --python-exit-code 1 --python presets/studio/author.py -- live.json head.blend --glb head.glb
blender --background --factory-startup --python-exit-code 1 --python presets/studio/author.py -- fixed.json fixed.blend --runtime-copy --glb fixed.glb
```

- `live.json` 和 `fixed.json` 各用[工具说明](tools.md)中的 `head` 和 `locks`。原坐标分支分别设 `head.basis` 为 `live` 和 `fixed`，二者各用自己的输出名。模型以米为单位。头部图纸的 X 指向右，Y 向下，Z 向前。转为 Three.js 时为 `[x,310-y,z] × 0.000565`。固定眼窝的版本不要重复施加动态形变。
- 输入是正面轮廓、沿高度排列的半圈数据和眼窝深度。`drawn` 适合自己画的自由截面，仅搭笼。它没有原坐标的肖像 UV 和原画眼位约束。不要直接套用后面的眼部常数。
- `orbit.mjs` 读专用 SVG 记法。每条路径按 `<path id="aperture" d="M… C… Z"/>` 写在一行，使用双引号、空格、绝对三次曲线，无逗号、相对命令或 transform。字段依次为 `aperture / brow / upper / lower / crease / profile-aperture / profile-upper / profile-crease`。从内眼角沿上侧到外眼角，再沿下侧返回。`lower` 两段共 14 个数，其余四段共 26 个数。内外端位于曲线参数的 0 和 0.5，末端回起点。另一种输入是按同名键直接给数组。
- 用 `<g id="iris">` 包住六个 `<ellipse cx="…" cy="…" rx="…" ry="…"/>`，保留属性顺序。用绘图坐标。第 1、2、4、6 项控制外圈、虹膜、瞳孔和下方反光的主要半径。余下项保留图纸格式，实际窗光还受转角控制。旧表以 X 为 42 至 130 做 1,025 个查询点。换眼型先重画各弧，重新检查横坐标范围、眉弧和盘心。
- 只需测试裁切时使用 `eyes.mjs` 的 `eyeSampler`。需要原运行端的眼睛与脸同步时，按下一步接入。两种方案不要重叠绘制。

## 2　实时脸与表情

```js
import { fitPortrait } from './presets/studio/form-fit.mjs'
import { mountFace } from './presets/studio/perform.mjs'
import { deskExpression } from './presets/studio/acting.mjs'

fitPortrait(head, locks)
const rig = mountFace(head, drawing, {occlusion, rect: portraitRect})
rig.set({pose:'laugh', angle:32, pitch:6, range:1.78})
// 动作时每帧重新读当地的头部相对角度
rig.set({...deskExpression(t), angle:yaw, pitch, range:distance})
// 离开展示模块再调用 rig.dispose()
```

1. `head` 是局部原点已对齐、有索引、顶点法线和肖像 UV 的独立三角网格。`locks` 是同坐标下的发束对象数组。使用已求值副本。`fitPortrait` 只调用一次，保留原顶点，再修下颌、后脑、耳廓和发顶。避免二次执行。如果工程已经包含这些修正，跳过它，并为发束保留 `bind` 位置属性。
2. `occlusion` 是自己的遮蔽纹理。`portraitRect` 为归一化的 `[x,y,w,h]`，整图用 `[0,0,1,1]`。先对齐 UV、采样方向和贴图边界。`perform.mjs` 从实网格在局部空间做 720 × 556 的深度表，再双线性取值。换头或改变绑定姿势后重建。眼区没有正向深度时先查坐标。
3. `view-fit.mjs` 在 0、12、23、34、44、51、60、69、78、85、90 度之间连续插值。水平与俯仰单位为度，距离为米。`linework.mjs` 画眼部颜色、眉眼控制、耳部与口型，虹膜 288 × 352，83 道径向笔触。`paint.mjs` 在同一修形下着色，按转头修嘴角回转，并衔接下颌与颈部的共同明暗。
4. 十种 `pose` 为 `calm / look / smile / aside / talk / tease / read / laugh / gasp / tender`。控制量 `s、b、sl、q、o、gx、gy、shut、joy` 分别参与笑意、眉高、睑形、左右差、开口、视线横纵、闭合和笑眼。笑开静帧 `s=.92, b=.1, sl=.39, q=.11, o=.96, joy=1, shut=1`。闭眼笑需同步眉弧和颊部，单改开口会像扁椭圆。
5. `acting.mjs` 提取原 16 秒托腮动作的表情曲线，嘴的笑意从 7.532 秒开始，笑眼从 7.64 秒开始。普通眨眼在时标前 93 ms 启动、后 132 ms 结束。动作曲线只给表情包络。头、视线目标、肩、手和支点仍由宿主动。

## 3　手势和校服

```sh
blender --background --factory-startup --python-exit-code 1 --python presets/studio/fingers.py -- palm.json gestures.json
blender --background --factory-startup --python-exit-code 1 --python presets/studio/blouse.py -- patterns summer.blend summer.glb
```

**手势。** `palm.json` 的 `positions` 是手掌局部点列，腕部为原点，指向 +Y，单位厘米。`digit` 与顶点等长，掌区为 −1，食指到小指为 0–3，拇指为 4。`chains` 是这五根手指的四点链，每根从根关节依次到末端。不要照抄旧网格的顶点号。可选 `poses` 按名称给五行角度，依次为张开和三级弯曲角，单位度，拇指另解对掌。

`gestures.json` 按原顶点序输出 11 组位置，包括放松、托住、指向、握持等。原掌指过渡范围为 1.18、0.64、0.48 cm，拇指根为 1.65 cm。使用同序顶点插值，腕骨跟随前臂。托腮先定肘的支点，再定掌面的法向，最后调每指触点。换拓扑要重新提供归属和关节链。

**衣片。** `patterns` 内放 `summer.net`、`seams.net` 和 `sleeve.net`。一排一行，每行等量的 `X Y Z` 三元组，至少两行两列，厘米，Y 向上，前方为正 Z。`#` 后是注释。主衣片从中心线画半边。`seams.net` 以 `> 名称 材质 对称编号` 另起一个矩形片。

|片|原标识|生成方式|
|---|---|---|
|前嵌片|`> Insert Canvas 0`|按原行序|
|领片|`> Yoke Navy 2`|左右分件|
|后披片|`> Flap Back 1`|镜像并接中线，检查朝向|
|领巾|`> Tie Scarf 2`|左右分件|
|束扣|`> Knot Clasp 1`|中线对称，编辑端细分 3 级|
|垂片|`> Folds Silk 4`|左右分件并保留不对称|

`blouse.py` 保留历史肩线、领口与收边的厘米修正。不要对已经修完的纸样再变形。片边加厚为 0.86 或 1.5 mm。先保存编辑笼，再按旧流程将运行细分减一级，可加 `--full` 保持。`sleeve.net` 生成袖窿过渡片，运行时从衣片集合取出，联动袖子。

```js
import * as T from 'three'
import {dress} from './presets/studio/blouse.mjs'
import {sleevePattern} from './presets/studio/uniform.mjs'
import {makeSkirt} from './presets/studio/dress.mjs'

const tie = await dress(spine, glbBytes, light)
const updateSleeve = sleevePattern(T, panel, side)
const skirt = makeSkirt(centre, {seat, castTex, personMatrix})
// 每帧用角色的骨架状态调用
updateSleeve(elbow, wrist, shoulder, armRotation)
skirt.update(legs, t, lateralShift, seated, wind, step)
```

- `spine` 与 `centre` 是使用厘米坐标的父节点。`glbBytes` 为自包含 ArrayBuffer。`light` 的 `shadowTex / sunMatrix / texel / castTex / personMatrix` 都按 Three.js 的 `{value:...}` 格式提供。分别为日光深度、日光投影、阴影像素尺寸、角色深度与角色投影。`dress.mjs` 的 `env` 提供可共用的光向和暖度。
- `tie.school` 是衣片组，`tie.sleeve` 是拿出的袖窿片。每侧复制成独立网格并接到肩部。`panel` 为单独准备的袖子网格，沿用袖口布料材质，函数会替换其几何。左右各建一次。单位与方向见[工具说明](tools.md)。
- `legs` 给两个带有 `upper.quaternion` 的大关节对象，`lateralShift` 是横向偏移，`seated` 为布尔量，`t` 为秒。座面尺寸以米传入，默认顶面 0.445，深 0.38，圆角 0.015。换椅子重新建立 `makeSkirt`。若不传深度图与投影矩阵，只查看褶皱，不作近接阴影结论。

## 4　发束、接触与明暗

1. `author.py` 和 `locks.py` 生成体积发束。每束标明 `name` 与 `side`。需要运行端材质时再给 `style`、`seed`、`ink`、`tint`、`front`。`style` 使用 `Roots / Rear / Side / Under / Temple / Fine`。根部、侧发、后发、底层和附着细丝不能共用一个遮挡判断。
2. 原坐标下以 `silk(rig.uniform)` 创建工厂，为每束传入自己的元数据。主材质设 `main.uniforms.uvFrame={value:new T.Vector4(x,y,w,h)}`。`bind` 为静止位置副本。`loose / slide / tucked` 可直接声明该束的发流属性。不要用旧角色的专有名称猜新分组。高光由 2,048 × 1,536 画布内 8 格笔触沿生长 UV 采样。
3. 先更新肩、头、掌和服装的世界矩阵。`cheekContact(face,headNode,finger,isPad)` 返回更新函数，`isPad(顶点索引)` 选择指腹和掌面。传入接触权重和头相对掌的变换。按局部距离写入 `handRoom`，再给 `rig.set` 相同的 `press`。发束需要掌影时另填 `rig.uniform.palm` 与 `pressMap`，未建立时不要开启掌影。
4. `collarField(layers,shoulders,forearms)` 接收不重复的已求值三角网格数组。调用 `field.update(worldToCm,{armsAtBack,between})`。矩阵将世界坐标转到衣领厘米空间。`depth(0或1,x,y)` 分别取后、前深度，`front/back` 为支撑包络。肩部网格 104 × 126，领口深度 228 × 257。图纸尺寸变了要先重定采样范围。
5. `collarClearance(net,select)` 按 `id` 聚合同束的主片和细丝。每项含 `id,s,rear,cache`，`cache` 是可写的三元坐标属性。显式给 `select(lock)` 选中要避让的前发。返回函数传 `field,headToCm,cmToHead`，后两者互逆。原间隙 0.283 cm，向上下 13 排渐退。每帧从当帧计算后的新坐标开始，禁止反复叠加旧偏移。更新法线与属性版本。
6. 动画先用 `bakeGuides` 生成相对位移，末段随上段转动。骨架与截面间的权重、手掌边界和不同束的前后顺序由当前角色提供。静态和接触检查通过后才用 `combineHair` 批绘。它要求同一局部空间、单位变换、独立顶点数据和已登记的材质表。检查分色时恢复原对象，隐藏批绘对象。

## 5　灰度、取景和同帧三视图

```sh
node scripts/capture.mjs viewer.html examples/cameras.json plates-01
```

仅用于可信、离线可运行的展示页。打开时带 `?capture=1`。兼容页面实现 `window.renderStudy(cfg)`，按 `study.action / t / deg / pitch / span / cx / cy / cz / distance / width / height` 写入姿势和取景，返回已画好的状态。画布为 `window.study.film.canvas` 或 `#world`。图像须可读。若素材跨域应先在项目内解决加载。只有挂接了入口才有图。程序不会凭空渲染一个角色。

- `study.kit` 为 `uniform`。成图、网格、灰模分别传 `(wire,clay)=(false,false),(true,true),(false,true)`。运行端在灰模上叠画网格线，确保头和脸一起参与。独立 `mountFace` 只提供材料切换，线框叠画由展示端负责。七个机位是历史展示页的配置。新项目重定镜头和时间，使用相同构图复核。
- 截图使用帧时间，关闭自动旋转与随机眨眼。每组同时留取状态、构建版本和截图。`direction(head,camera)` 从相机在头部局部坐标的位置求水平角和俯仰角。页面镜头角、头部相对角应分别记录。
- 另出一张同尺寸的标签通道，R 存单束整数编号，非头发为 0，G 存部位编号。给头脸、耳、颈各自分配 1–3，手臂为 4、发束为 5、其他为 6。禁用抗锯齿、透明叠色和调色。与 `review.mjs` 的四类整图标签不要混用。
- `lightProbe(w,h,rgba,idRGBA,{bottomUp:true})` 读 WebGL 回读的两份 RGBA8 数据。Canvas 已是从上到下，省略选项。`stats` 只统计可见发束亮度，报告 5%、50%、95% 分位。`paint('stretch',54,144,true,true)` 输出 RGBA8，依次为模式、暗端、亮端、分束边界、脸颈内描边。可改用 `raw / steps / locks / parts`。亮度按 `0.2126R + 0.7152G + 0.0722B`。新旧版和多角度固定相同范围，不能各自自动拉满。灰度保留着色，灰模只看体积，ID 只说明谁在前面。

## 6　静态文件和表情板

1. `bake.mjs` 要求浏览器、Three.js 和专用渲染器，像素比为 1。原材质是可按 UV 输出的 ShaderMaterial。`bake(gpu,cam,style,objects)` 按 `Portrait / Chestnut / Uniform` 分组。肖像 3,072，发束 4,096，衣片 3,072。肖像的 `userData.anatomy='face'` 只能有一个，发束的 `Roots` 只能有一件。衣片上限 16 块，若有 `Uniform.Pleats`，排在末尾、索引 12–14。新拓扑调整图集分配。
2. `atlasMeshes` 输出独立的静态着色网格、材质、图像与贴图。`bakePoints` 给支持顶点采样的专用材质。`portableMesh` 复制和压紧索引，`silhouette` 从实际允许描边的网格造反向面。它们只用于已求值的静态副本。`outGLB(root)` 返回 ArrayBuffer，调用方存成新文件。不要直接把实时着色器交给静态导出器。重新打开验证采样方向、接缝和近远眼。
3. 需要原编辑板时，调用 `actingBoard(rig,write,takePortrait)`。`write(name,bytes)` 由宿主写入新工作目录，`takePortrait(tag)` 返回当前表情的肖像 PNG 字节。每一项先切表情再采样。函数结束恢复平静。输出 `eyes.json`、八个小端 Float32 眼区文件和八张图。省略图像回调时只得到眼区数据，不能直接导入完整表情板。
4. Blender 4.5 使用下列命令。输入是原坐标、带肖像 UV、未加表情键的独立头部副本。保留同一局部原点。素材文件名从 `Portrait.png` 到 `Portrait-tender.png`，中间名称按照 `expressions` 列表。`acting_board.py` 将眼区按 R、L 拆分。各点按 XYZ 与 RGB 共六个数读取。单独建立眼睑、眉和虹膜网格，口型用 `Part lips`。帧 1、25、49、73、97、121、145、169 对应平静、低头、好奇、忍笑、惊讶、笑开、说话、回神。用常量插值切换。网页仍用连续曲线。

```sh
blender --background --disable-autoexec head.blend --python-exit-code 1 --python presets/studio/acting_board.py -- maps expressions.blend --head Head
```

## 7　历史构建依赖

先准备头部截面、眼区图、手势和衣片，再生成编辑笼及运行副本，随后按实际排布计算 UV、遮蔽和接触。原网页需要先构建能求姿势的入口，按动作预计算发束位移，再把缓存打进最终网页。重读网页，核缓存与图纸和顶点序对应。最后烘焙和回读 GLB，再准备编辑板。

修改拓扑、姿势、接触面或贴图排布时，更新受影响的后续文件。不要把上次成功构建的同名旧图当作当前效果。这个包没有附带原演示应用、图纸和模型，不能一条命令重建原角色。
