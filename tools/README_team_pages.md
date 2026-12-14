# DraftDB website

Open `index.html` directly or serve the directory as a static site. The archive, team pages and help text are local. Google Fonts is optional. No API or credentials are needed.

## Rebuild and verify

The reference snapshot is [21c53e9](https://github.com/kennynakao/draftdb/tree/21c53e9ef44d64869ba50655522da57b35c5728f). A full rebuild uses that checkout's sequential replay, public input tables, model results and lab aggregates. Earlier checkouts may have a different team replay and lack the lab data. Do not regenerate against those older files.

Run at repository root. Optional Lab regeneration uses the project dependencies and local source inputs required by `tools/lab/common.py`. The generated page is included.

```sh
python3 -B tools/build_team_pages.py
python3 -B tools/build_public_stats.py .
python3 -B tools/build_home.py
python3 -B tools/lab/build_dashboard.py
python3 -B tools/web_audit.py .
node tools/home_unit.cjs
node tools/team_unit.cjs
```

The static audit uses the Python standard library. The Node tests use synthetic DOM events. The team test also uses Python and lxml to read real HTML. Check visual layout, native dialogs and transitions separately in a browser.

## Team page generation

Run the standard-library generator at the root of the DraftDB checkout. It uses the published data and shared navigation already in the checkout. Node and a browser are unnecessary for a rebuild.

```sh
python3 -B tools/build_team_pages.py
```

The generator reads `data/team_cards.json` and uses the higher-precision WAR values in the adjacent `data/team_cards_audit.csv` for annual subtotals when available. Season totals use only slots that have both a team and a replay pick. A zero from a missing player record has its own warning. Team and league totals use the published team summaries. Rounding can give small discrepancies between the displayed numbers and their totals. Each player can appear once per board, though the same person can be a team pick and a model pick.

The published dataset produces 31 pages and 413 actual selection records. The 385 comparable slots include 198 team wins, 173 model wins and 14 ties. Ten ties are identical picks. The other four are different players within 0.05 WAR. The replay ran out of players for the other 28 real selections. All 413 selections retain direct links in the form `teams/los-angeles-lakers.html#p2019-4`. To jump to a season use `#y2019`.

## Preserve navigation

The generator looks for marked HTML sections on the existing team page and the team index, then on the repository’s original team pages. Keep the paired `<!--HEADER-->`, `<!--/HEADER-->`, `<!--FOOTER-->` and `<!--/FOOTER-->` comments so a new build retains the shared navigation. A checkout with no marked shell emits insertion points for the site-wide header and footer builder. The shared shell in `css/shell.css` and `js/shell.js` supplies navigation and metric popovers. Team-specific styles and interactions are in `css/team.css` and `js/team.js`.

## Test the mock source

```sh
python3 -B tools/build_team_pages.py --data data/team_cards.mock.json --out tools/_preview --asset-prefix ../../
```

This produces three preview pages and 12 mock picks. Keep the mock output separate. The demo source exercises missing years, navigation, absent model picks and ties. The generator rejects invalid or duplicated team slugs, unbalanced tags, duplicate IDs, missing season or selection anchors, and inconsistent roster totals before writing the set.

## Interaction checks

- Filter the team directory by conference, sort by WAR, and search for LAL.
- Open the Lakers. Switch the chart between both rounds, the first round, an open pool and a zero floor. The dark card changes independently of the complete replay below.
- Search a real pick or its alternative. Filter by round, outcome and year. Check that the previous and next controls respect the filtered order.
- Open a pick with Enter. Move with the left and right arrow keys, then use Escape to return to the originating selection.
- Check the zero line on the Bucks, Jazz and Clippers pages, where one side has a negative total.
- With scripts disabled, the pick details expand inline. With reduced motion enabled, the page skips the animations.
