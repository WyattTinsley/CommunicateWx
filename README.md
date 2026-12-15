# Weather desk: setup (about 10 minutes)

1. Create a free GitHub account, then a **new public repository** (e.g. `weather`).
2. Upload everything in this folder (keep the `.github` folder and `site`, `scripts`).
3. Repo **Settings → Pages → Source: GitHub Actions**.
4. **Actions tab → "Update weather site" → Run workflow.** First run takes ~15–25 min.
5. Your site is at `https://YOURNAME.github.io/weather/`. It rebuilds itself every ~6 hours.

Custom domain: Settings → Pages → Custom domain.

## Adding things
- New NOAA/CPC image: add a line to `images` in `config.json`.
- New index chart: add to `indices`.
- New model map: copy a block in `gfs_maps()` in `scripts/build.py`.
- Link-out cards (Tropical Tidbits, Polar WX): `links` in `config.json`.

## If a panel is missing
The page lists failed sources at the bottom. Usually a CPC image URL moved: open the CPC page (the "source" link in config), right-click the image, copy its address, and paste it into `config.json`.
