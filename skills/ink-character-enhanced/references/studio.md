# 已有 Blender 或 GLB 模型

在含 `SKILL.md` 的目录运行命令。所有输入只用可信本地文件，先备份。拍摄使用独立的 Blender 后台进程，打开文件和求值但不保存原工程。先关闭自动脚本。禁用脚本后若驱动器失效，改用已烘焙的可信副本。先确认外部贴图可用。

## 常用入口

使用 `ink.py` 时，AI 可以从仓库根目录或技能目录运行。先选择现有的文件类型。`doctor` 不会执行渲染或修改偏好。

```sh
python ink.py doctor --json
python ink.py inspect work/hero.glb work/summary.json
python ink.py inspect work/hero.blend work/inventory
python ink.py capture work/hero.blend work/take01 --device auto --board
python ink.py capture work/hero-v2.blend work/take02 --match work/take01/rig.json
python ink.py compare work/take01/job.json work/take02/job.json work/changed
```

`--board` 另需 Pillow，自动使用前六个或全部不足六个机位。内部检查未通过时先读拍摄目录下的 `review/next.md`。同一个输出目录只能写一次。下文的底层调用与这些命令二选一。

## 1　先看有什么

```sh
python scripts/glb.py work/hero.glb work/asset.json
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/studio.py -- work/hero.glb work/info --inventory
```

第一行只用于 GLB。它读取容器、数据范围、索引格式、图元、材质、形态目标和动画清单。`triangles` 按存储图元计数，未乘实例、未统计运行时描边。检查资源是否内嵌。外部依赖会阻止拍摄，不会自动下载。压缩数据、矩阵对齐、稀疏值和实际解码交给目标软件。第二行也可以用 `work/hero.blend`。`inventory.json` 给出当前可见性、实际对象名、材质槽、形态键、帧范围及已有动作名。先确认活动场景、视图层、动作和坐标朝向。工具不会任意切换动作。

## 2　同机位拍摄

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/studio.py -- work/hero.blend work/take01
python scripts/guide.py work/take01/job.json work/round01
python scripts/board.py work/take01/job.json work/round01/report.json work/overview.png current-front current-right current-profile current-back
```

- 无配置时拍当前帧。默认图号依次为 `current-front, current-left, current-right, current-profile, current-opposite, current-back`，水平角为 0°、−35°、35°、90°、−90°、180°。角色朝 −Y、+Z 向上，正水平角把相机移向 +X，正俯仰表示机位高于目标。角色朝向不同，让第一机位对准其真实正面，修改其余角度。
- 多姿势首拍默认 `--framing all`，先求所有姿势的目标范围，再共用中心和跨度。多一次几何求值，不重复拍摄。单姿势或显式 `--framing first` 只用第一帧范围。检查 `clipped` 的对象名，统一调整留白。`--match` 固定已有镜头，不能再指定自动取景。
- 单独拍摄时给 `--settings examples/studio.json` 或另建工作配置。示例比默认增加低机位，图号按该文件。`size` 是输出像素。`margin` 为每边预留的比例。默认用 Cycles 12 样本、独立背景和固定灯光。`engine:"eevee"` 需要对应 Blender 版本和可用图形环境。`samples` 仅控制 Cycles。拍摄目录不能已存在。
- `--device auto` 在 macOS 尝试 Metal，其余系统依次查 OptiX、CUDA、HIP、oneAPI。选一个可用设备，未找到时用 CPU。可指定 `cpu / optix / cuda / hip / metal / oneapi`。遇到可捕获的 GPU 渲染失败时用 CPU 重试，进程异常退出不能自动恢复。只改变后台进程中的偏好。看 `job.json` 的 `backend.warnings` 和每个机位的 `render`，跨设备比较原色时两次重拍要用同一后端。
- `include` 列入镜对象名。未填时选活动视图层可见且允许渲染的网格、表面、普通曲线和文字。`focus` 只控制取景范围，其余 include 对象仍参与遮挡。只想看脸时保留头发与衣领，focus 选脸。整个模型仅有一件网格时先用独立编辑副本建立局部分组或改用原摄像机拍近景，不依靠文件名猜测。
- 例子使用假设名称，先替换为 inventory 中的对象、材质槽号、帧和键名。姿势 `id` 是这次取样的唯一名，`pose` 是头颈和整体动作名。对比表情时保持相同 pose，改变 expression 所在帧或 `keys`。不要把两种不同的头部动作写成相同姿势。

```json
{
  "size": [1024,1024],
  "include": ["Face","Iris","Fringe"],
  "focus": ["Face"],
  "ids": {"Face":1,"Iris":2,"Fringe":3},
  "slots": {"Iris":{"0":10,"1":11}},
  "poses": [
    {"id":"rest","pose":"hold","frame":1},
    {"id":"smile","pose":"hold","frame":1,"keys":{"Face":{"Smile":0.8}}}
  ],
  "views": [
    {"id":"front","angle":0,"pitch":0},
    {"id":"oblique","angle":38,"pitch":0},
    {"id":"low","angle":-12,"pitch":-20}
  ]
}
```

指定键需为可调的相对形态键。共享键和驱动器可能改变实际值，工具会核对。正式比对接触、形状或投影时把动作固定到相应工程帧，使用不带临时键覆盖的图。同一帧上相同字节的起止画面不能证明表情变化。

|输出|用途|
|---|---|
|`job.json`|`姿势ID-机位ID`、镜头投影矩阵、帧、摘要与各图片路径。可直接交给 [marks.html](../scripts/marks.html) 和 [guide.py](../scripts/guide.py)。|
|`rig.json`|取景中心、跨度、视角、姿势、对象 ID、灯光设置名和矩阵。供下一版 `--match` 使用。|
|`图号.png`|把当前求值的几何和原材质放入固定照明中渲染的观察图。需要在实际显示端复查最终颜色。|
|`-wire.png / -clay.png`|同镜头正交深度光栅。线框只画求值后多边形的边。GLB 若已三角化，会看到真实三角边。灰模用插值法线和固定观察光。|
|`-mask.png / -labels.png`|前者是 16 位整数 ID。后者是伪色示意，只给人看。编号由 `ids` 指定或自动分配。`slots` 可覆盖同物体的多个材质槽，所有指定编号互异。|
|`-runs.json`|按对象编号的逐行起点与标签，另存投影和帧，用于几何交线。此处不使用槽编号。无需交线检查可填 `runs:false`。|

**限制**　快照来自视图求值结果，冻结到网格。没有完整移植场景合成、实例集合、粒子发丝、运行端着色器、透明混合和依赖原对象引用的材质。灰模、线框和标签按不透明双面几何取最前面，忽略纹理透明、材质置换和后期。贴片画出的眼睛可能需要在实际渲染端输出独立的有效像素掩码。拍摄没有生成无光照底色，不能据此声称已分离光照。工作台图片只用于观察。若目标程序有专用渲染，最终验收以该程序为准。

## 3　同尺度复查

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/studio.py -- work/hero-v2.blend work/take02 --match work/take01/rig.json
python scripts/changes.py work/take01/job.json work/take02/job.json work/changed
```

- 前一份用认可版。必须使用有限、满秩的 4×4 投影矩阵。逐项容差为 `1e-6 × (1 + max(|a|, |b|))`，仅消化浮点舍入。颜色通道另核渲染设备、引擎和样本信息。图号、姿势、角度、矩阵、帧、临时覆盖、尺寸须一致。`--match` 保留原有镜头和已分配 ID。检查 `job.json` 各机位的 `scope.delta` 和 `clipped`。
- 没指定 `include` 时按首个拍摄帧重新收集可见对象。新对象分配未用 ID，超出画幅会阻止展示。指定过 `include` 时只复拍清单内对象。`added / excluded / hidden / newly_visible / no_longer_visible` 分别记录新增入镜、范围外可见、隐藏、转为可见和不再可见的名称。视图层外的对象不在盘点范围。前后同名不能证明是同一个物件。已拍对象丢失、改名或隐藏，指定槽的布局变化，或多姿势间集合变化时停止。查清对应关系后统一重拍，必要时拆分动作。
- 旧版 rig 不记录选择意图。可见集合相同时沿用并标注 legacy。不同则根据原设置加 `--scope auto` 或 `--scope fixed`，只与 `--match` 一起用。旧版没有槽布局记录，首轮需人工核对槽号。跨版本缺少范围记录时 `compare` 返回 `unknown_scope`，补拍两份再比较。`scope_changed` 表示像素相同但新增或排除了对象。
- 先读 `changes.json`。identical 只指该通道图片字节相同，below_cutoff 只是没有超过所选像素门槛。changed 给出范围及像素数，优先给保护机位出图。missing、incompatible、different_projection 和 confirm_camera 先补证据。可选 `--channel clay`、`--channel wire` 或 `--channel flat`。`--cards 4` 控制图数，`--cutoff 12` 取 8 位最大通道差，光照噪声也会触发。
- 图中依次是定位、认可版、候选版、半透明叠图。临近角度和另一侧仍要看。缺少投影矩阵的图只能在确认两次相机完全等效后加 `--confirm-camera`。程序无法判断镜头外的比例或未提供的姿势。

## 4　接已有网页

有自己的 Three.js 或其他网页时，先在工作副本安装 `playwright-core` 并用本地 Chrome。用本地离线页面提供 `window.inkCapture(config)`，可以是异步函数。它在更新动作、相机和材质并渲染完之后返回 `{canvas,deg,pitch,t}`，读回实际机位和时间。画布须允许导出 PNG。离线依赖由页面自带。不要在陌生网页上运行。

```json
{"protocol":"generic","angle_tolerance":0.05,"shots":[
  {"key":"front","t":0,"deg":0,"pitch":0,"width":960,"height":1280,"action":"hold","camera":"A"}
]}
```

```sh
node scripts/capture.mjs work/viewer.html work/cameras.json work/web01
```

每一项按 `pass` 为 color、wire、clay 调用。时间单位秒，角度单位度。按整圈等价比较水平角，俯仰直接比较，默认允许 0.05°，通用协议时间误差上限 0.0001 秒。校验尺寸、读回值和 PNG 头，输出 `index.json` 和 `job.json`。返回值必须来自真实相机，原样回传请求参数不会验证构图。`protocol:"studio"` 专供[历史展示接口](runtime.md)，不要求新项目提供旧页面。
