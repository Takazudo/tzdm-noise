# tzdm-noise

**Look at [tzdm-central](https://github.com/Takazudo/tzdm-central#readme) first.** It has the index of all tzdm modules, the shared parts and circuits, the common dimensions and rules, and the combined holds. This repository holds only what belongs to tzdm-noise.

Four-colour noise source for Takazudo Modular (tzdm), in two variants with the same circuit:

| Variant | Format | Function |
| --- | --- | --- |
| [`tzdm-noise-1u`](hardware/tzdm-noise-1u/README.md) | Intellijel 1U, 8HP | White, pink, blue and brown noise |
| [`tzdm-noise-3u`](hardware/tzdm-noise-3u/README.md) | Eurorack 3U, 3HP | The same |

The noise comes from the [Electric Druid NOISE2](https://electricdruid.net/product/noise2-white-pink-generator/) chip.

The digital design of both variants is complete: circuit, simulation, boards, panels and 3D models. It is on physical hold. Nothing is ordered, built or measured.

- [Documentation site with 3D viewers](https://tzdm-noise.zudolab.dev/) ([source](doc/src/content/docs/project/index.mdx), [deployment](circuit/WORKFLOW.md#deployment))
- [Shared hardware and tools](hardware/shared/README.md)
- [Workflow](circuit/WORKFLOW.md)

```sh
pnpm install
pnpm dev                       # documentation site
bash verification/validate.sh  # offline checks
bash verification/kicad.sh     # KiCad 10.0.9 checks
python3 hardware/shared/sim/run.py  # simulation: ngspice 42 and numpy, downloads the TI model
node verification/browser.mjs  # 3D viewers and page screenshots, after pnpm build; needs Playwright
```
