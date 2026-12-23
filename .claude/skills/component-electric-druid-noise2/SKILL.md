---
name: component-electric-druid-noise2
description: "Resolve the exact Electric Druid NOISE2 white and pink noise generator: identity, order codes, pins, limits, project nets and open checks. Use whenever NOISE2, its footprint, a substitution or bring-up is relevant."
---

# NOISE2 evidence owner

Run `pnpm circuit:check`, read every local JSON record, and cite fact/source IDs with conditions and exact locators. Keep each record aligned with its inventory line and direct-routing fixture. Preserve `SOURCE UNAVAILABLE`, `UNSOURCED` and `NEEDS BENCH`; never replace exact-orderable evidence with memory, family data or same-name vendor data. A datasheet does not qualify procurement, physical fit or the circuit.

## Human component reference

- [rec-noise2](/docs/components/records/noise2/): Electric Druid NOISE2 (DIP-8, programmed chip)

See the [component catalog](/docs/components/catalog/) and [cross-component rules](/docs/components/integration/). The generated pages project only records selected in `circuit/publication/selection.json`; these JSON files remain the evidence source.

## Open review points

- The data sheet gives no supply limits, no current and no package drawing. The supply budget of 10 mA and the chip outline are project assumptions.
- The program of the chip is published under CC BY-NC-SA 4.0 (non-commercial). Do not copy it or its schematic into this repository. Programming a chip for modules that are sold needs the permission of the maker.
- The chip has no brown-out reset. A restart after a short supply dip is a bench check.
