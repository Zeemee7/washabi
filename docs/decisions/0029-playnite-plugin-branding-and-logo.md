# 0029 — Playnite plugin branding and shared project logo

## Context

The requirements explicitly define the Playnite extension's name ("Washabi
Sync"), author ("Simon Erhardt"), and logo (the same stylized wasabi root as
the project logo). Playnite displays these fields from `extension.yaml` and
expects an image file referenced by the optional `Icon` manifest property.

## Options

- **Reference the existing `assets/logo.svg` directly from the extension**
  - Pros: no duplicate file.
  - Cons: Playnite extension manifests and image handling expect a raster icon
    (PNG); the SVG file also lives outside the plugin build output and release
    archive.
- **Generate a PNG copy of the project logo inside `playnite/`**
  - Pros: works with Playnite's `Icon` manifest property, is copied to the
    build output, and is included in the release zip alongside the manifest
    and DLL; visually identical to the project logo.
  - Cons: a binary asset is committed to the repository and the PNG must be
    regenerated if the source SVG changes.

## Decision

Set `Name: Washabi Sync` and `Author: Simon Erhardt` in
`playnite/extension.yaml`, render the project logo (`assets/logo.svg`) as a
square 256×256 transparent PNG at `playnite/logo.png`, reference it with
`Icon: logo.png`, copy it to the build output, and include it in the plugin
release archive. The plugin's unique `Id` remains unchanged so Playnite keeps
the plugin's existing user data and settings association.
