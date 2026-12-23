# tzdm-noise

Four-colour noise source for Takazudo Modular (tzdm), in two variants with the same circuit:

| Variant | Format | Function |
| --- | --- | --- |
| [`tzdm-noise-1u`](hardware/tzdm-noise-1u/README.md) | Intellijel 1U | White, pink, blue and brown noise |
| [`tzdm-noise-3u`](hardware/tzdm-noise-3u/README.md) | Eurorack 3U | The same |

The noise comes from the [Electric Druid NOISE2](https://electricdruid.net/product/noise2-white-pink-generator/) chip. The circuit is designed and simulated. The boards are work in progress. Nothing is ordered, built or measured.

- [Documentation source](doc/src/content/docs/project/index.mdx). The site is not published yet ([deployment](circuit/WORKFLOW.md#deployment)).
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
