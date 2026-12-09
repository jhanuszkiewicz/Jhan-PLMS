# Learning dashboard

Static, offline page generated from the `postep.yaml` files of the study loop
(`<root>/<subject>/<topic>/postep.yaml`, format in `~/edu/analiza/README.md`).
Views: Dziś (reviews due + next tasks), Tematy (progress per level), one view per topic (task grid + attempt history).

```bash
uv run python tools/dashboard/build.py                 # ~/edu -> ~/edu/dashboard.html
uv run python tools/dashboard/build.py --root DIR --out FILE --today YYYY-MM-DD
uv run pytest tools/dashboard -q
uv run python tools/dashboard/publish.py            # see "Publishing" below
```

- Reads the root, writes only `--out` (default `<root>/dashboard.html`). Open it with `open ~/edu/dashboard.html`.
- Status and review dates are derived from attempts, never stored (rules in `model.py`: success = `ok` without help; review ladder 1/3/7/14/30 days; failure = retry next day).
- A broken `postep.yaml` becomes an error card and a warning on stderr; exit code is 1 only when the output cannot be written, 2 when `--root` does not exist.
- Independent of `src/plms/`; only dependency is `pyyaml` (plus Node.js `npx` for publishing).

## Publishing to Cloudflare Pages (private, behind Cloudflare Access)

`publish.py` builds a site folder (default `~/.cache/plms-dashboard/site`) with `index.html` and only the files the page links to (lecture/exercise PDFs, solution photos), then deploys it with `npx wrangler pages deploy`. Nothing else from `~/edu` is uploaded; `postep.yaml` files stay local.

```bash
uv run python tools/dashboard/publish.py --dry-run   # build the folder only, check it
uv run python tools/dashboard/publish.py             # build and deploy to project plms-dashboard
```

Needs Node.js (`npx`). Files over 25 MiB and files outside `--root` are skipped with a warning.

### One-time setup

1. Create a free Cloudflare account, then on the Mac: `npx wrangler@4 login` and `npx wrangler@4 pages project create plms-dashboard --production-branch main`.
2. **Before the first deploy**, lock the site. Previews: Workers & Pages → `plms-dashboard` → Settings → General → *Preview access* (on by default in the current dashboard; older dashboards call it *Enable access policy*). This covers only `*.plms-dashboard.pages.dev`.
3. Production URL: in Zero Trust (one.dash.cloudflare.com) → Access → Applications → *Add an application* → *Self-hosted*, public hostname `plms-dashboard.pages.dev` (no wildcard). Reuse the "Cloudflare Pages Preview URLs" policy (it already allows your e-mail). Use a separate application: adding this hostname as a second destination of the preview app did not protect it.
4. You should now have two Access applications: `plms-dashboard.pages.dev` and `*.plms-dashboard.pages.dev`.
5. In each application's policy allow only your own e-mail (login method: one-time PIN). Free Zero Trust plan covers up to 50 users.
6. Test with an empty page first (`publish.py --root $(mktemp -d)`), then check in a private browser window that `https://plms-dashboard.pages.dev` asks for the e-mail code before showing anything.

Background: Cloudflare's [known issues: Enable Access on your pages.dev domain](https://developers.cloudflare.com/pages/platform/known-issues/). With a custom domain, add a separate self-hosted Access application for it.

`_headers` adds `X-Robots-Tag: noindex` and `Cache-Control: private, no-cache`; Access is what keeps the page private.
