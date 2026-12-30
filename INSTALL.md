# Maintaining the profile

Edit [profile.yml](profile.yml). Keep the order of projects in `featured` and `current`. Use a stable, unique `generated_name` for new Other work cards. Omit `url` for work without a public destination. Use `lang: pt-BR` for Brazilian Portuguese copy.

## Build locally

Use Python 3.12 with Cairo installed. Create a virtual environment outside the repository or use `.venv`.

```bash
python -m pip install -r requirements.txt
python scripts/test_build_profile.py -v
python scripts/build_profile.py
python scripts/validate_profile.py
```

The generator writes the README, SVGs under `assets/generated/`, four PNG previews under `docs/` and the file inventory. Each SVG filename starts with a content hash so cached assets from an earlier update cannot replace a new card. Edit the source and regenerate these files together. The [build workflow](.github/workflows/build-profile.yml) also runs the tests and rebuilds on pushes to main that change profile sources. Use **Actions → Build profile assets → Run workflow** for a manual rebuild.

## Layout

The three phone and tablet sizes use a single column. Two desktop sizes keep the featured projects in threes and Other work in pairs. The width limits in `scripts/build_profile.py` account for GitHub’s sidebar and README padding. The hero uses a Georgia-style serif. Other type comes from system UI and monospace fonts.

Each picture serves one fixed-palette SVG for the selected width and browser color preference. The browser preference can differ from a manual GitHub theme. Clients without picture support get the small light image. Keep the width queries separate from GitHub's theme-only syntax. Combining them with the spaced GitHub theme marker can cause GitHub to discard the width condition.

See [accessibility checks](ACCESSIBILITY.md) before publishing layout changes. The optional statistics workflow is separate from the profile build.
