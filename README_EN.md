# Ink Character · Anime character modeling

[简体中文](README.md) ｜ **English**　　 [Original](https://github.com/fengran025-star/ink-character-original) ｜ **Enhanced 0.2.1**

An AI agent skill for building editable character drafts from references and refining Blender or GLB models. Compare faces, expressions, hair and motion from the same poses and cameras.

[Standalone skill](https://github.com/fengran025-star/ink-character-enhanced/releases/download/v0.2.1/ink-character-enhanced-skill.zip) · [Toolkit with installer](https://github.com/fengran025-star/ink-character-enhanced/releases/download/v0.2.1/ink-character-enhanced-repo.zip) · [SKILL.md](skills/ink-character-enhanced/SKILL.md) · [Tool index](skills/ink-character-enhanced/references/tools.md)

<!-- local-gallery:start -->
[![Takagi in school uniform, with matching full-length, three-quarter and laughing views in color, wireframe and clay](gallery/showcase.png)](gallery/showcase.png)

[More angles and rear views](gallery/views.png) · Historical R20 character. Each row shows one frame in color, wireframe and clay. This work predates the Enhanced Edition.

> An unofficial modeling study of *Teasing Master Takagi-san* by Soichiro Yamamoto. Images are for demonstration only and are excluded from the MIT license. Rights remain with their respective holders. This project has no official affiliation and does not distribute the character model or assets.

### How to check a likeness without changing the jaw

[![Eye alignment with an anime detail on the left and the R20 render on the right](gallery/landmarks.png)](gallery/landmarks.png)

The left panel quotes a detail from the [TV anime](https://takagi3.me/1st/). 06 is the reference ID from the study. The right panel shows R20. The preview aligns eye centers by rotation and uniform scaling. The chin, held out of that alignment, lands at nearly the same height. The reference has more lift at the corners of the mouth. Check the smile and gaze before reshaping the jaw. The cap obscures the hairline, so this view gives no evidence for its height.

<details>
<summary>See the outline tool</summary>

![Sampling the left and right hair boundaries on a front view](gallery/outline.png)

Measure both outer edges at successive heights. Leave occluded points blank and check depth from other views. Both tool screenshots use existing images.

</details>

<!-- local-gallery:end -->
**[0.2.1 changes](CHANGELOG.md)** · Check capture membership, skip occluded boundaries and compare measured proportions with draft controls. The agent still needs to refine each character from its own references.

## Give your agent a task

> Use $ink-character-enhanced with these references. Identify missing angles. Keep the smile I marked, use this character’s own proportions, and show the full character in color, wireframe and clay from matching cameras.

> The front of this GLB looks right, but the gaze changes on turns. Match the pose and find the first angle where the far eye looks wrong. Protect the front view.

Point to a view ID, circle a problem or draw the line you want. The agent handles image selection, coordinates, commands and reports. Generating missing views requires your instruction. Decide which generated images may guide shape, which are pose references and which to discard. Unanswered items stay pending.

|Input|Agent workflow|
|---|---|
|[One or more drawings](skills/ink-character-enhanced/references/build.md)|Sort by view and purpose. Separate measurements, design choices and assumed depth before building an editable static draft.|
|[Existing model](skills/ink-character-enhanced/references/studio.md)|Inspect objects and expressions. Frame multiple poses together and reuse the camera rig for subsequent comparisons.|
|[Marked images or a pair of views](skills/ink-character-enhanced/references/guide.md)|Separate alignment, independent checks and edit points. Check input validity before recording regressions.|
|[Known 3D correspondences](skills/ink-character-enhanced/references/edit.md)|Propose a local shape key from several views and keep the original geometry recoverable.|
|[A kink or an overlap](skills/ink-character-enhanced/references/hair.md)|Use color, grayscale, ID passes and mesh intersections to distinguish occlusion, penetration and lighting.|

## Install or upgrade

**Standalone skill** · Extract the top-level `ink-character-enhanced` folder under `$CODEX_HOME/skills`, normally `~/.codex/skills`. Confirm that `ink-character-enhanced/SKILL.md` exists and invoke `$ink-character-enhanced` in a new session. Other agents can read SKILL.md directly. Technical references are primarily in Chinese.

**Toolkit or repository** · Run these commands from the unpacked repository root. The installer does not download applications or models.

```sh
python ink.py doctor
python tools/install.py
```

For an existing installation, preview with `python tools/install.py --upgrade --dry-run`, then use `python tools/install.py --upgrade`. Backups go in `ink-character-backups` beside the skills directory. Review local edits before using `--backup-modified` to back up and replace the whole copy. Use `--to` for another parent directory.

## Commands for agents

Run from the repository root or installed skill directory. Use an independent work directory with new output paths. This example starts with two existing models.

```sh
python ink.py doctor --json
python ink.py inspect work/hero.glb work/summary.json
python ink.py capture work/hero.glb work/take01 --board
python ink.py capture work/revision.glb work/take02 --match work/take01/rig.json
python ink.py compare work/take01/job.json work/take02/job.json work/diff
```

For drawings, use `refs → points → draft → build`. The [points command](skills/ink-character-enhanced/references/guide.md#points) accepts observations directly. `python ink.py annotate` opens an optional offline editor that can resume the same file. Run `review` to check files, cameras and landmarks. Resolve `hold` before evaluating changes. Read `next.md` and the selected crops first.

|Task|Requirements|
|---|---|
|Catalogs, GLB structure and existing landmark data|Python 3.10+|
|Recording image coordinates, comparing renders and preparing boards|`python -m pip install "Pillow>=10"`|
|Construction, capture, geometry and motion|Blender with Python, NumPy and glTF support. Targets APIs from 4.5 LTS through 5.x. Cycles selects a device automatically. Use `--device cpu` to choose CPU.|
|Optional paths|Node.js for ID scans, Node.js and FFmpeg for video frames, svgpathtools for SVG. See the [tool index](skills/ink-character-enhanced/references/tools.md) for browser capture and historical presets.|

Drafts require further topology, rigging, animation and material work. The new Blender path has not undergone separate modeling, rendering or performance runs. `doctor` checks program and package discovery only.

## Origins and license

The [Original Edition](https://github.com/fengran025-star/ink-character-original) preserves production settings and failed approaches. Enhanced turns those decisions into reusable tools. Use the new character’s own proportions, poses and references.

Contributor-owned code, original documentation and interface examples are available under [MIT](LICENSE). [Scope and credits](NOTICE.md) · [Research notes](skills/ink-character-enhanced/references/sources.md) · [Case history](skills/ink-character-enhanced/references/evidence.md)

`python tools/package.py` creates the standalone skill and toolkit archives. Both exclude gallery images.
