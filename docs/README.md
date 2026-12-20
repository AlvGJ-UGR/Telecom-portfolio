# Site source (GitHub Pages)

Static site, no build step: `index.html` + `styles.css` + `script.js` + `assets/`.

## Publish

1. Repo → **Settings → Pages → Source**: Deploy from branch → `main` → `/docs`.
2. Find-and-replace `telecom-portfolio` across `index.html` (and the two root READMEs) with this repository's actual name.
3. Site will be live at `https://alvgj-ugr.github.io/<repo-name>/`.

## Notes

- Images in `assets/img/` are real generated artifacts (NEC2 plots, OpenSCAD renders) — regenerate from the scripts in `../projects/*/sim/` and `../projects/*/antenna/*.scad` if a design changes, don't hand-edit the PNGs.
- No dependencies beyond Google Fonts (Inter, JetBrains Mono).
