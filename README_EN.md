# Ink Character · Anime character modeling

[简体中文](README.md) | **English**　 ·　 Enhanced Edition

An AI agent skill for building characters from multiple views and checking likeness, expressions, hair and movement in Blender and in the target renderer.

<!-- local-gallery:start -->
[![Takagi in school uniform. Full figure, three-quarter view and a closed-eye laugh, with matching wire and clay views.](gallery/showcase.png)](gallery/showcase.png)

[Back and additional angles](gallery/views.png) · Historical Takagi school uniform model, revision R20. Each row shows the same camera and time. These images predate the Enhanced Edition.
<!-- local-gallery:end -->

[Skill](skills/ink-character-enhanced/SKILL.md) · [Reference images](skills/ink-character-enhanced/references/build.md) · [Existing models](skills/ink-character-enhanced/references/studio.md) · [Tools](skills/ink-character-enhanced/references/tools.md) · [Case notes](skills/ink-character-enhanced/references/evidence.md)

## Start with a request

> Use my front, three-quarter and smiling references. Tell me which angles are missing. Protect the expression I like. Show the whole character in color, wire and clay from matching cameras.

> The character in this GLB loses the right expression on turns. Match the pose and find the first angle where the far eye looks wrong. Keep the approved front view.

**Point to a view ID at any time.** Circle a problem, draw the desired edge or describe what looks odd. The agent should explain this before starting, identify the relevant views and ask for missing references together. Generated reference images require your instructions and an explicit decision on each image's use.

## Install

From the unpacked repository, run the following command. It stops if a copy already exists.

```sh
python tools/install.py
```

The default parent is `$CODEX_HOME/skills` or `~/.codex/skills`. Specify `--to` for a different parent directory. With the standalone skill archive, extract the top-level `ink-character-enhanced` folder directly under your skills directory. Invoke `$ink-character-enhanced` in a new session. Other agents can read SKILL.md directly. The installer does not fetch programs or models. Technical references are primarily in Chinese.

## Choose dependencies by task

|Task|Requirements|
|---|---|
|Reference catalog, landmarks, proportions, GLB structure|Python 3.10+. Use a modern browser with local SHA-256 support for the offline marking pages.|
|Outline extraction, crops, overlays, annotation and presentation boards|`python -m pip install "Pillow>=10"` in a dedicated environment.|
|Building, capture, intersections and shape proposals|Blender with bundled NumPy and glTF support. Targets the 4.5 LTS to 5.x APIs. Compatibility has not been verified in a live run.|
|Hair edges and far-eye scans|Node.js. The original project used the 24 series.|
|Optional input|`python -m pip install svgpathtools` for SVG geometry. FFmpeg for frames. Chrome and `playwright-core` for page capture. Three.js and HairMesh are needed only for the corresponding historical workflows.|

## Quick start

Run the commands below from [skills/ink-character-enhanced](skills/ink-character-enhanced). Replace `work` with a separate project folder. Use fresh output names.

**Starting with artwork** — Put reference images in `work/refs`. Have the agent run `python scripts/refs.py --init work/refs work/refs.json` and label the intended use of each view. On a complex background use [trace.html](skills/ink-character-enhanced/scripts/trace.html) to record outline spans. An unseen depth is an estimate. Keep it editable. See the [construction guide](skills/ink-character-enhanced/references/build.md).

**Starting with a model** — Substitute a trusted .blend or a self-contained GLB for `work/hero.glb`.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/studio.py -- work/hero.glb work/take01
python scripts/guide.py work/take01/job.json work/r01
python scripts/board.py work/take01/job.json work/r01/report.json work/overview.png current-front current-right current-profile current-back
```

**Local corrections** — Load the capture manifest into [marks.html](skills/ink-character-enhanced/scripts/marks.html). Mark stable anchors and reserve independent check points. Follow [review instructions](skills/ink-character-enhanced/references/guide.md), starting with `next.md` and the selected image crops. Recapture the next version with `--match`. Keep the approved revision available for direct comparison and rollback.

## Scope

- Each new character starts with its own measurements and design. The [historical preset](skills/ink-character-enhanced/references/runtime.md) is opt-in and retains specific drawing, timing and rendering conventions.
- A generated cage still needs local topology, materials, expressions, rigging and movement. Inspect transparent surfaces and custom shaders in the actual renderer. A smaller measurement error does not establish likeness.
- This is the Enhanced Edition for public review. New tools have undergone static source, interface and packaging checks. No independent character build, live render or performance benchmark was run for this edition.

[Original review repository](https://github.com/fengran025-star/ink-character-original) · [Sources](skills/ink-character-enhanced/references/sources.md) · [Notices](NOTICE.md) · [License](LICENSE)

Run `python tools/package.py` for repository and standalone skill archives. Both omit display images by default. See LICENSE for the current review terms.
