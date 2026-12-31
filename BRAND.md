# strayproc brand

A light kit: [brand/brand.yaml](brand/brand.yaml) holds the name, the tagline, the colour and the letters of the mark,
and [brandforge](https://github.com/evocaslab/brandforge) draws the rest into `brand/generated/`.

- Name: `strayproc`, lower case, one word. The package and the long command name are `evocaslab-strayproc`.
- Tagline: Names the processes your tests left behind.
- Colour: `#5B4B8A`. Letters of the mark: `sp`.

To change it, edit `brand/brand.yaml`, then run `brandforge build .` and `brandforge check . --strict` (0.4.0 or
newer), and commit `brand/generated/`. Do not edit the generated files.

The artwork is not covered by the licence of the code
([brand/legal/all-rights-reserved.txt](brand/legal/all-rights-reserved.txt)). Use of the name:
[TRADEMARKS.md](TRADEMARKS.md).
