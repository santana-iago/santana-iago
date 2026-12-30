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

Each card has two picture elements and one accessible name. The first source of each picture selects a zero-size SVG when the other theme is active. GitHub can replace that theme query when a user picks a theme manually. The remaining sources select the width independently. Keep the space after the colon in each theme query so GitHub recognizes it. Each SVG has a fixed palette, including its background and any theme-specific logos.

Clients without picture support get one small light card. Test both themes with the opposite system setting as well as automatic mode. Check that exactly one image per card has a nonzero width and that the page has one link per configured destination.

See [accessibility checks](ACCESSIBILITY.md) before publishing layout changes. The optional statistics workflow is separate from the profile build.
