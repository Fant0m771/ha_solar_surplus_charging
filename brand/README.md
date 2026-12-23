# Brand assets

Source for the integration icon (amber sun + charge bolt). This folder holds the
editable source only; the icons Home Assistant actually serves are bundled inside
the integration (see below).

Files:

- `icon.svg` — editable source.

The rendered PNGs live with the integration, at
`custom_components/solar_surplus_charging/brand/`:

- `icon.png` — 256×256, transparent.
- `icon@2x.png` — 512×512, transparent.

## How the icon reaches Home Assistant / HACS

Since Home Assistant **2026.3** a custom integration ships its own brand icons in
a `brand/` directory inside the integration folder, and HA serves them locally at
`/api/brands/integration/solar_surplus_charging/icon.png` (local files take
priority over the brands CDN). HACS installs that directory with the rest of the
integration, so nothing extra is needed. On HA older than 2026.3 (our minimum is
2025.1) no icon shows — a harmless, graceful fallback.

The `home-assistant/brands` repository **no longer accepts** brand icons for
custom integrations, so there is no brands PR and `ignore: brands` stays in
`.github/workflows/validate.yml` permanently (the HACS brands check looks for the
domain on the CDN, where custom integrations are not listed).
See <https://contributors.home-assistant.io/blog/2026/02/24/brands-proxy-api/>.

## Regenerate from the SVG (macOS)

```sh
DEST=custom_components/solar_surplus_charging/brand
qlmanage -t -s 512 -o /tmp/ql brand/icon.svg
cp /tmp/ql/icon.svg.png "$DEST/icon@2x.png"
cp /tmp/ql/icon.svg.png "$DEST/icon.png" && sips -z 256 256 "$DEST/icon.png"
```
