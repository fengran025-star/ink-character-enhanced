# 0.2.1

- 固定相机复拍区分自动和指定对象，旧机位范围不明时提示选择。遮挡检测按拍摄对象和求值几何核对。
- 轮廓可按侧跳过，缺少约束时标出需要补图的高度。初稿校准眼口位置，收窄相邻裤片的上端。
- 局部修形增加保护邻圈、边长与面积检查。底色缺失时明确保留未知。
- 旧图可继续查阅。三维绑定和带投影的交线检查要从同一工程重新取得带范围记录的机位。原位升级前先执行 `python tools/install.py --upgrade --dry-run`。升级保留备份，恢复时先移开当前版本，再将备份中的技能目录放回原位置。
- 检查范围为源码、数学关系、接口和分发包。未重新制作角色或运行 Blender 渲染。

## English

- Matching a camera now distinguishes automatic membership from fixed selections. Visibility uses the recorded evaluated surfaces. Resolve ambiguous legacy captures with `--scope auto` or `--scope fixed` after checking the original intent.
- Trace individual visible edges. Underconstrained sections report the level that needs attention. Draft controls account for facial curvature and adjust the upper trouser clearance.
- Local edits can buffer protected groups and check stretch. Missing unlit color remains unknown.
- Older images remain available for visual review. Recapture from the same file for 3D binding and projected intersections. Preview upgrades with `python tools/install.py --upgrade --dry-run`. To restore a backup, move the replacement aside and return the saved skill directory to its previous location.
- Review covered source, math, interfaces and archives. No new character or Blender rendering runs.
