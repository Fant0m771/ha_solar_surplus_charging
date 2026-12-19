# Brand assets

Icon for the integration (amber sun + charge bolt), used by Home Assistant /
HACS once it is merged into the [home-assistant/brands](https://github.com/home-assistant/brands)
repository.

Files:

- `icon.svg` — source.
- `icon.png` — 256×256, transparent (required by brands).
- `icon@2x.png` — 512×512, transparent (required by brands).
- `brands-pr/` — ready-to-copy tree for the brands PR.

## Submitting to home-assistant/brands

A custom (HACS) integration's brand lives under `custom_integrations/<domain>/`.

1. Fork <https://github.com/home-assistant/brands> and clone your fork.
2. Copy this folder's `brands-pr/custom_integrations/solar_surplus_charging/`
   (both `icon.png` and `icon@2x.png`) into the fork at the same path:
   `custom_integrations/solar_surplus_charging/icon.png`
   `custom_integrations/solar_surplus_charging/icon@2x.png`
3. Commit and open a PR titled `Add solar_surplus_charging`.
4. After it is merged, drop `ignore: brands` from
   `.github/workflows/validate.yml` so the HACS check validates the brand too.

Brands requirements met: square PNGs (256 and 512), transparent background,
small file size.

## Regenerate from the SVG (macOS)

```sh
qlmanage -t -s 512 -o /tmp/ql brand/icon.svg
cp /tmp/ql/icon.svg.png brand/icon@2x.png
cp /tmp/ql/icon.svg.png brand/icon.png && sips -z 256 256 brand/icon.png
```
