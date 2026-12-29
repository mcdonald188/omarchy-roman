# Roman

**A living window into the cosmos.**

Bring the beauty of the Nancy Grace Roman Space Telescope to your Omarchy desktop with 25 hand-curated 4K deep-space wallpapers. Watch color-matched stars gently sparkle across real photographs, discover what is orbiting each display, and let nebulae and galaxies drift into view with smooth, cinematic transitions.

- **Made to explore:** 25 distinct compositions from real Roman imagery, each with its own subtle glow, title, and a link to the original scientific source.
- **Find your atmosphere:** dial Twinkle, Pace and Bloom to your taste, shuffle the controls for a new variation, or turn the animation off entirely.
- **Every display, its own view:** independent rotation, Fit/Fill framing, favorites and pinned images. Everything is bundled locally, so Roman works offline after installation.

![Roman on the Omarchy desktop](preview.png)

Roman 1.0.0 (`ewyn.roman`) is an independent Flow-State Technologies wallpaper plugin for the Omarchy shell, built on the MIT-licensed Hubble framework. It has no NASA or STScI affiliation or endorsement. The initial collection consists exclusively of real Roman Wide Field Instrument imagery. The twinkle is an artistic enhancement, not observed stellar variability. Crop titles are descriptive compositions, not claims of new astronomical identifications.

## Controls

Click the bar icon for the display panel. Right-click or press **T** in the panel to toggle the wallpaper surfaces. Turning them off unloads both buffers and reveals the theme. Choose Fill or Fit and a shared 1, 3, 5 or 10 minute cadence. Each display gets a staggered turn. The default crossfade is 3.2 seconds and follows the shell animation toggle.

- **Next** advances one display. **Shuffle all** or **S** advances eligible displays. Current and fading images stay exclusive. After leaving the screen, an image waits ten minutes before reuse. A small pool can leave displays waiting, including after toggling back on.
- **Pin** reserves the current image for that output name, even while disconnected. Unpin before advancing. **Favorite** saves an image ID; the Favorites collection limits unpinned rotations to saved images. **Captions** toggles the subtle in-wallpaper title and factual source-context line. Captions are separate from the original WebPs and fade with their image.
- **Learn more** opens the currently displayed crop’s credited official HTTPS source page in the default handler only on request. When a full-source preview exists, its outline shows the catalog crop before any extra monitor Fill cropping.

## Local review and installation

Requires Omarchy with Quickshell, Qt WebP support and Python 3 with its standard library. Review the code, catalog, media and usage terms **before installing or enabling**. Plugins run inside the shell.

To install from the reviewed GitHub repository:

```sh
omarchy plugin add https://github.com/mcdonald188/omarchy-roman.git --enable
```

Then click Roman’s icon in the bar to explore the collection. No separate model, image download or account is needed.

From the checkout, run these offline checks. Node is optional for the JavaScript tests.

```sh
omarchy-plugin-validate .
python3 -B -m unittest discover -s tests
node tests/rotation.cjs
node tests/redraw.cjs
node tests/twinkle.cjs
python3 -I bin/roman.py catalog | jq -e 'length'
```

For a reviewed installation, copy only `manifest.json`, `Service.qml`, `BarWidget.qml`, `Rotation.js`, `Redraw.js`, `Twinkle.js`, `bin/roman.py`, `i18n/`, the bundle below, `LICENSE`, `UPSTREAM.md` and `CREDITS.md` into a real directory at `~/.config/omarchy/plugins/ewyn.roman/`, preserving the layout. Validate that directory and enable with `omarchy plugin enable ewyn.roman --section right`. To stop the service, use `omarchy plugin disable ewyn.roman`. If you enabled the Advanced full-screen redraw workaround through Roman, switch it off in Advanced and verify the restored mode **before** disabling or removing Roman; it cannot restore automatically after unloading. A mode set externally remains external and Roman will not change it.

To remove Roman, run `omarchy plugin remove ewyn.roman` in an interactive terminal and review the confirmation. The Omarchy remove command backs up a manually installed non-Git directory, unlinks a symlink, or removes an installed clone as applicable. Roman does not automatically delete its separate XDG state file, so reinstalling can retain preferences, favorites and pins.

## Updating the bundle

Future verified Roman images are planned as manually curated bundle updates when suitable public imagery becomes available; there is no automatic image fetch or update service.

1. Stage a complete copy outside the installed plugin. Keep `manifest.json` for Omarchy. Name the curator's schema-v1 manifest `catalog.json`, with mission `Nancy Grace Roman Space Telescope` and an `images` array. Preserve each image's stable `id` across filename changes. Never recycle IDs.
2. Place each 3840×2160 still WebP in `wallpapers/<filename>` and optionally its uncropped preview in `previews/<source_id>.webp`. Check the credit, source title, page, original URL, usage status, notes, source dimensions, pixel crop, normalized crop and wallpaper SHA-256. Review the required fields and HTTPS host list in `bin/roman.py`. Use distinct crop IDs, filenames, source-pixel rectangles and image hashes. Multiple crops share the same source ID and original URL; the source provenance must remain consistent.
3. Run the checks above and compare the count with the reviewed inventory (initial release: 25). A missing catalog returns an empty list. Invalid data rejects the bundle. Disable Roman before replacing the bundle, then enable it again. The service reads once on startup. Keep the installed tree trusted and unchanged while running because Qt reopens validated paths for decoding.

The reader limits metadata to 1 MiB, 512 entries and 1 GiB total media, with 32 MiB per wallpaper and 8 MiB per preview (maximum edge 4096). It checks containers and dimensions. Qt handles decoding. Provenance, image content and licensing require human review. No directory discovery, remote image requests, telemetry or automatic updates occur.

## State and provenance

The private file `$XDG_STATE_HOME/omarchy/roman-wallpapers.json` (default base `~/.local/state`) stores preferences, favorite IDs, pins, current assignments and cooldown history. On restart, current IDs resume on their outputs. Removed pins remain reserved until unpinned. Only compatible scalar preferences migrate from an unversioned Roman file. Other plugins' state is never read. Use ordinary owned directories without symlinks. Saves are asynchronous, so abrupt shutdown can lose recent changes. Timing assumes a stable system clock and one service instance. The interface ships with English fallback.

Code is MIT licensed. See [LICENSE](LICENSE) for the original Outcrop Labs notice and [UPSTREAM.md](UPSTREAM.md) for the source revision. Media have separate attribution and use terms in [CREDITS.md](CREDITS.md) and the catalog.

### Optional star twinkle

Click or drag the three sliders to adjust them in steps of 0.1. Scroll anywhere in the panel to reach all displays and controls. Reduced motion disables all three and preserves their values. You can adjust Pace and Bloom spread with the level at zero.

With wallpapers on, stars available and reduced motion off, **Defaults** saves all three sliders at 1.0 and **Shuffle twinkle** saves random values with a minimum level of 0.3, while **Shuffle all** changes only wallpapers.

- **Twinkle level** controls brightness from 0.0 (off) to 3.0. Level 1.0 matches the previous 2.0, 2.0 matches the previous 2.5 and 3.0 keeps the previous maximum. Saved numbers stay unchanged. Fresh and empty version-0 settings start at 1.0. Version-1 settings without a preference start at 0.0. The old switch maps to 0.0 for off or 1.0 for on.
- **Pace** runs from 0.5× (slow) to 1.8× (fast). At the default 1.0×, a seven-star tour takes about 21 seconds. Changes take effect on the next tick without jumping ahead or back.
- **Bloom spread** runs from 0.6× (tight) to 1.0× (the original diffuse halo, also the default). It changes the halo radius while keeping the brightness setting fixed.

Include `effects/` when installing Roman. One shared 10 Hz timer drives cached local textures. The seven primary stars bloom in route order, overlapping even on the return to the first star. Up to five smaller stars can sparkle quietly on a separate schedule. Both schedules vary with the image and display. Ambient blooms typically start about 2.4 logical seconds apart and last 2.9–3.9 seconds. A lone ambient star takes a longer rest between visits. Each layer allows at most three simultaneous blooms, six in total. Both pause during loading and crossfades and ease back in from zero on the front image. Maximum overlay opacity is 39% at level 1.0 and 58.5% at 3.0.

The halo stays centered on the same point in the photo. At 1.0× spread it varies between 94% and 100% of the verified radius, capped at 160 pixels at 3840×2160 and scaled with the painted image. Turning Twinkle off or enabling reduced motion unloads the overlays.

The first release contains 300 individually reviewed real star positions: 12 per photograph, with seven primary stars and five small ambient stars across all 25 images. In `stars.json`, keep the first seven verified stars in route order with three prominent anchors and four distributed stars. For a color-matched route, give every point a boolean `anchor`, a boolean `ambient` and a measured uppercase `#RRGGBB` color in `color`. Set `ambient` to false for the first seven. Append up to five genuine smaller stars (radius no more than 40 native pixels) with `ambient` true and `anchor` false. Smaller radii soften the effect. Legacy rows without either new field use white blooms and allow up to seven points. Seven require exactly three anchors. Shorter legacy rows may omit `anchor` throughout.

The included 20-color palette quantizes measured local halo colors to quietly tint the existing feathered bloom, including warm red/yellow and cool blue stars; no runtime image sampling. For colored rows, supply `effects/palette.json` with `schema_version` 1 and a `colors` array of up to 24 unique entries. Each entry pairs its uppercase `color` with the corresponding lowercase `filename` (`twinkle-rrggbb.png`) and lowercase `sha256` digest. Use the reviewed feathered alpha from `twinkle-bright.png` for each pre-tinted 128×128 RGBA8 texture. The reader checks filenames, digests and PNG headers and limits the palette to 16 KiB and each texture to 128 KiB. Missing colors or invalid assets disable the star overlays. The original WebPs remain unchanged. The effect is aesthetic and does not represent observed stellar variability.

Captions have a consistent feathered translucent backing, with curator-selected light/medium/strong contrast per image in `caption-profiles.json`. Nonstandard aspect ratios use a stronger safe minimum because cropping moves the background under the caption. No runtime image analysis.

### Advanced troubleshooting

For green flashes, flicker or trails when moving windows or the cursor, expand **Advanced troubleshooting** in the Roman panel. It works even with wallpapers off. Opening it reads Hyprland’s damage tracking mode every two seconds until you collapse it or close the panel. Only clicking **Full-screen redraw workaround** requests a change.

This experimental workaround affects the entire desktop and may increase GPU use and power consumption, especially relevant on NVIDIA or with fractional scaling. It uses the Hyprland 0.57.2 Lua interface through `/usr/bin/hyprctl`. There is no fallback for older interfaces. A config reload or logout resets the session setting. Roman writes no compositor configuration and never restores automatically on disable or exit.

Enabling requests mode 0. After successful verification Roman remembers the previous mode (1 or 2) in memory. Switching off restores that mode only if a fresh check still reads 0. A service restart, an unknown mode or an observed external change drops that memory. External mode 0 is read-only. Checks and changes are separate operations, so Roman cannot detect changes that return to the same value between reads or prevent a concurrent change during a command. If verification fails, only status checks retry.
