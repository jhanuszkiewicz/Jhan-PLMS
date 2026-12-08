# Learning dashboard

Static, offline page generated from the `postep.yaml` files of the study loop
(`<root>/<subject>/<topic>/postep.yaml`, format in `~/edu/analiza/README.md`).
Views: Dziś (reviews due + next tasks), Tematy (progress per level), one view per topic (task grid + attempt history).

```bash
uv run python tools/dashboard/build.py                 # ~/edu -> ~/edu/dashboard.html
uv run python tools/dashboard/build.py --root DIR --out FILE --today YYYY-MM-DD
uv run pytest tools/dashboard -q
```

- Reads the root, writes only `--out` (default `<root>/dashboard.html`). Open it with `open ~/edu/dashboard.html`.
- Status and review dates are derived from attempts, never stored (rules in `model.py`: success = `ok` without help; review ladder 1/3/7/14/30 days; failure = retry next day).
- A broken `postep.yaml` becomes an error card and a warning on stderr; exit code is 1 only when the output cannot be written, 2 when `--root` does not exist.
- Independent of `src/plms/`; only dependency is `pyyaml`.
