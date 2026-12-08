# Ball Knowledge Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build "Ball Knowledge", a Twine/SugarCube fantasy-draft quiz. You pick a season from 2010 to the current one, draft against ADP-driven computer teams, and get graded on every pick against what really happened that season.

**Architecture:**
- **Game engine:** plain JavaScript files in `src/engine/`. Each attaches to `window.BK`, and the same files load in Node for unit tests. They hold the lineup maths, grading, draft logic and high-score storage.
- **Screens:** SugarCube passages in `src/story/` call the engine. Two UI files in `src/ui/` render the draft and results screens into the page.
- **Data:** a stdlib-only Python pipeline in `pipeline/` turns nflverse weekly stats and stored preseason ADP tables into one `src/data/season-YYYY.js` file per season.
- **Build:** Tweego compiles `src/` into a single `published/ball-knowledge.html`.

**Tech Stack:**
- Twine 2 story format SugarCube 2.37, compiled with Tweego 2.1.1
- Vanilla JavaScript (ES2017, no bundler); tests use Node's built-in `node --test`
- Python 3 standard library only; tests use `unittest`
- Playwright (preinstalled globally) for one end-to-end smoke test

**Spec:** `docs/superpowers/specs/2026-12-08-ball-knowledge-design.md`

## Global Constraints

- **Title:** "Ball Knowledge".
- **Story format:** SugarCube 2. The published game is one HTML file with no server and no network access while playing.
- **Look:** keep the existing theme: background `#101820`, white text, Arial body at 22px, Impact/"Arial Black" uppercase headings, links `#4da6ff` turning white on hover.
- **League:** 12 teams, snake order, 10 rounds. Lineup is 1 QB, 2 RB, 2 WR, 1 TE, 1 FLEX (RB/WR/TE), plus 3 bench.
- **Scoring:** full PPR. Weeks 1–17 are scored every season. For the season in progress, only weeks 1..`lastWeek` count.
- **Seasons:** 2010 to the current season. Any season with no draft-based preseason ADP source is left out and listed in the README. ADP is never invented.
- **ADP sources:**
  - FantasyPros PPR overall ADP, using the latest Wayback snapshot before that season's Week 1.
  - Fallback: Fantasy Football Calculator 12-team PPR ADP, also from a preseason snapshot.
  - Never expert rankings.
- **No hindsight in what the player sees during the draft:**
  - Never show points, weekly scores or graded values.
  - Show ADP, name, position and preseason team only.
- **Computer teams:**
  - Board value = ADP × a uniform random factor in [0.85, 1.15], rolled fresh each game. Players with no ADP use 200.
  - Each computer team takes the lowest available board value.
  - No 2nd QB or 2nd TE before round 8, and at most 2 QBs and 2 TEs. No RB/WR limits.
- **Replacement level** = the season total of the QB13, RB25, WR31 and TE13 (by season total among *all* nflverse players at that position) ÷ weeks scored.
- **Pick points** = round(1000 × accuracy + speed bonus).
  - Accuracy = yourValue ÷ bestValue, clamped to [0, 1]. If bestValue ≤ 0, accuracy is 1.
  - Speed bonus = 500 × max(0, 1 − seconds/30), and **only if your pick is the best pick**. A tie with the best value counts as best.
  - Maximum score is 15,000.
- **Team weekly average:** drafted players only, empty slot = 0, over the scored weeks.
- **High scores:** stored per season, plus an overall best, via SugarCube `memorize`/`recall`. The current season's best is tagged with `lastWeek` and is ignored once the data week changes.
- **No random injuries.**

## Review Focus

1. **The season in progress:** weeks after `lastWeek` are zeros in the data. They must not count toward totals, the team average's denominator, or the week grid, and must never show as BYE. *(Tests in Task 2 and Task 3.)*
2. **The position filter hides the best player:** the best pick is chosen from everything that was available at the pick, not from what the filter showed. *(Tests in Task 4 and Task 3.)*
3. **Late-round picks where nobody adds value** (bestValue = 0), and ties: accuracy is 1, and a tied pick counts as best and gets the bonus. *(Test in Task 3.)*
4. **Browser storage unavailable** (private mode, blocked storage): the game still plays, and high scores show as "none". *(Test in Task 5.)*
5. **Draft position 1 or 12:** back-to-back picks at the turn mean no computer picks in between and an empty "Picks since your last turn" list, with no crash and no skipped turn. *(Test in Task 4.)*

---

## File structure

```
src/
  story/
    00-meta.twee            StoryTitle, StoryData (SugarCube, IFID kept from the old story)
    10-init.twee            StoryInit: setup.BK = window.BK, state defaults
    20-screens.twee         Title, HowToPlay, PickSeason, DraftPosition
    30-draft.twee           Draft passage (container div only)
    40-results.twee         Grading, Results passages (container divs only)
    style.css               theme
  engine/
    10-lineup.js            BK.lineup   (weekly best lineup, season totals)
    20-grading.js           BK.grading  (added value, pick grading, team average)
    30-draft.js             BK.draft    (snake order, board, CPU rules, draft state)
    40-scores.js            BK.scores   (high scores over an injectable storage)
  ui/
    50-draft-view.js        BK.ui.renderDraft(container, game)
    60-results-view.js      BK.ui.renderResults(container, game)
  data/
    season-YYYY.js          generated: BK.seasons[YYYY] = {...}
pipeline/
  nflverse.py               download + cache + parse weekly stats, rosters, schedules
  adp.py                    Wayback CDX lookup, FantasyPros / FFC table parsers, name matching
  season.py                 replacement levels, pool (ADP top 150 + breakouts + decoys), season record
  write_js.py               season record -> src/data/season-YYYY.js
  update_data.py            CLI orchestrating the above + build
data/adp/
  YYYY.csv                  stored preseason ADP: name,pos,team,adp
  sources.json              {"YYYY": {"site","snapshot","url"}} | {"YYYY": null} (no source)
  name_overrides.csv        adp_name,pos,nflverse_player_id
tools/
  build.sh                  tweego -> published/ball-knowledge.html
  test.sh                   runs all unit tests + e2e smoke
  setup.sh                  downloads Tweego + SugarCube into tools/vendor/ (gitignored)
tests/
  engine/*.test.js
  pipeline/test_*.py
  __init__.py, pipeline/__init__.py   (so unittest can import tests.pipeline.*)
  fixtures/                 small nflverse CSV excerpts, saved ADP HTML pages, season-fixture.js (synthetic year 2099, used by e2e)
  e2e/smoke.js
```

**Season record** (the contract between pipeline and engine; every later task uses it):

```js
BK.seasons[2014] = {
  year: 2014,
  weeks: 17,            // weeks scored: always 17
  lastWeek: 17,         // < 17 only for the season in progress
  repl: { QB: 14.2, RB: 7.9, WR: 8.4, TE: 6.1 },   // weekly points
  source: { site: "FantasyPros", snapshot: "2014-09-03", url: "https://web.archive.org/..." },
  players: [
    { id: "00-0023459", name: "Aaron Rodgers", pos: "QB", team: "GB",
      adp: 18.4,          // null for breakouts and decoys
      bye: 9,             // preseason team's bye week, or null
      wk: [ /* 17 numbers, 1 decimal; 0 = no game; weeks > lastWeek are 0 */ ] }
  ]
};
```

**Engine load order:** Tweego concatenates scripts in path order, so files carry numeric prefixes. The engine still looks up `BK.lineup` etc. at call time, not load time, so order never matters for correctness. Every engine/UI file uses this wrapper:

```js
(function (root) {
  var BK = root.BK = root.BK || {};
  /* ... BK.<module> = {...}; */
})(typeof window !== 'undefined' ? window : globalThis);
```

Node tests load files with `require(path)` and then read `globalThis.BK`.

---

### Task 1: Tooling, build and skeleton story

Replaces the Harlowe files with a SugarCube skeleton that builds and shows the title screen.

**Files:**
- Create: `tools/setup.sh`, `tools/build.sh`, `tools/test.sh`, `.gitignore`
- Create: `src/story/00-meta.twee`, `src/story/10-init.twee`, `src/story/20-screens.twee` (Title only for now), `src/story/style.css`
- Create: `tests/e2e/smoke.js`
- Delete: `src/fantasy-draft.twee`, `published/fantasy-draft.html` (kept in git history)
- Modify: `README.md` (layout, setup, build and test commands)

**Interfaces:**
- Produces:
  - `tools/build.sh` writes `published/ball-knowledge.html`.
  - `tools/test.sh` runs `node --test tests/engine/`, then `python3 -m unittest discover -s tests/pipeline -t .`, then `node tests/e2e/smoke.js`, and exits non-zero on any failure.
  - `tests/e2e/smoke.js` takes an HTML path argument, opens it in Playwright Chromium, and asserts.

- [ ] **Step 1: Network.** The setup needs `github.com` and its release-asset hosts for Tweego/SugarCube, and later `web.archive.org` and nflverse on GitHub. If a download is blocked by the session's network policy, stop and ask the author to allow those hosts.
- [ ] **Step 2: Write `tools/setup.sh`.** It downloads Tweego 2.1.1 for linux-x64 from `github.com/tmedwards/tweego/releases` into `tools/vendor/tweego/`. The release ships with story formats. Then it downloads SugarCube 2.37.x from `github.com/tmedwards/sugarcube-2/releases` into `tools/vendor/tweego/storyformats/sugarcube-2/`. It must be idempotent. `tools/vendor/` is in `.gitignore`.
- [ ] **Step 3: Write `tools/build.sh`.** Run: `TWEEGO_PATH=tools/vendor/tweego/storyformats tools/vendor/tweego/tweego -o published/ball-knowledge.html src/story src/engine src/ui src/data`. Create `src/data/` if missing, so that a build with no season files still works.
- [ ] **Step 4: Write the skeleton story.**
  - `00-meta.twee`: StoryTitle "Ball Knowledge". StoryData uses format "SugarCube", format-version "2.37.3", start "Title", and the existing IFID `0B8A9D4A-0AA1-4A18-83CC-7A192CBCD90F`.
  - `style.css`: the theme from Global Constraints. Target SugarCube's `body`/`#passages`; hide `#ui-bar` (`UIBar.destroy()` in a script, or CSS).
  - `Title` passage: an `<h1>` "Ball Knowledge" and a "Play" link (target passage stubbed for now).
- [ ] **Step 5: Write the failing smoke test.**

```js
// tests/e2e/smoke.js (first version)
// open file://<argv[2]>; collect pageerror events
assert((await page.locator('h1').innerText()).toUpperCase() === 'BALL KNOWLEDGE');
assert(errors.length === 0);
```

- [ ] **Step 6: Run** `node tests/e2e/smoke.js published/ball-knowledge.html`. Expected: FAIL (file missing).
- [ ] **Step 7: Run** `tools/setup.sh && tools/build.sh && NODE_PATH=$(npm root -g) node tests/e2e/smoke.js published/ball-knowledge.html`. Expected: PASS.
- [ ] **Step 8: Update the README** (what the game is, the folder layout, `tools/setup.sh`, `tools/build.sh`, `tools/test.sh`) and commit.

```bash
git add -A && git commit -m "build: SugarCube skeleton with Tweego build and smoke test"
```

---

### Task 2: Engine — weekly lineup and season totals

**Files:**
- Create: `src/engine/10-lineup.js`
- Test: `tests/engine/lineup.test.js`

**Interfaces:**
- Produces (`BK.lineup`):
  - `bestLineup(entries: Array<{id: string|null, pos: 'QB'|'RB'|'WR'|'TE', pts: number}>) -> {total: number, starters: Array<string|null>}`. Greedy: best QB, best 2 RB, best 2 WR, best TE, then FLEX = the best remaining RB/WR/TE. An empty slot adds 0. `starters` lists the ids in slot order QB, RB, RB, WR, WR, TE, FLEX.
  - `REPL_PAD = {QB: 1, RB: 3, WR: 3, TE: 2}`: how many replacement entries (id `null`, pts = `season.repl[pos]`) are added each week when replacement filling is on. The extra RB/WR/TE make an empty FLEX worth max(repl RB, WR, TE).
  - `weekEntries(roster: Player[], season, week: number, withRepl: boolean) -> entries`. `week` is 1-based and uses `player.wk[week-1]`.
  - `seasonTotal(roster: Player[], season, withRepl: boolean) -> number`: the sum of `bestLineup(...).total` over weeks 1..`season.lastWeek`.
  - `weeklyBreakdown(roster: Player[], season) -> Array<{week, total, starters: string[]}>` with no replacement, for weeks 1..`lastWeek` only.

- [ ] **Step 1: Write failing tests**

```js
test('greedy lineup fills FLEX with best leftover', () => {
  const e = [q('A',20), r('B',15), r('C',12), r('D',11), w('E',14), w('F',9), w('G',10.5), t('H',8)];
  const L = bestLineup(e);
  assert.equal(L.total, 20+15+12+14+10.5+8+11);
  assert.deepEqual(L.starters, ['A','B','C','E','G','H','D']);
});
test('empty slots score 0', () => assert.equal(bestLineup([q('A',20)]).total, 20));
test('replacement fills empty starters and FLEX', () => {
  // season.repl = {QB:14, RB:7, WR:8, TE:5}; empty roster
  assert.equal(seasonTotal([], seasonOf({lastWeek: 1}), true), 14 + 7*2 + 8*2 + 5 + 8);
});
test('player below replacement adds nothing', () => {
  const s = seasonOf({lastWeek: 1}); const weakRB = P('RB', [3]);
  assert.equal(seasonTotal([weakRB], s, true), seasonTotal([], s, true));
});
test('in-progress season ignores weeks after lastWeek', () => {
  const s = seasonOf({lastWeek: 2}); const p = P('QB', [10, 20, 0, 0 /* ...zeros */]);
  assert.equal(seasonTotal([p], s, false), 30);
  assert.equal(weeklyBreakdown([p], s).length, 2);
});
```

(`q/r/w/t/P/seasonOf` are small helpers defined at the top of the test file.)

- [ ] **Step 2: Run** `node --test tests/engine/lineup.test.js`. Expected: FAIL (`BK.lineup` undefined).
- [ ] **Step 3: Implement** `src/engine/10-lineup.js` with the wrapper and the signatures above.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit:** `git commit -m "feat(engine): weekly best lineup and season totals"`

---

### Task 3: Engine — pick grading and team average

**Files:**
- Create: `src/engine/20-grading.js`
- Test: `tests/engine/grading.test.js`

**Interfaces:**
- Consumes: `BK.lineup.seasonTotal`, `BK.lineup.weeklyBreakdown` (Task 2).
- Produces (`BK.grading`):
  - `indexSeason(season) -> season`: adds a non-enumerable `byId` map and returns the season. Safe to call twice.
  - `addedValue(roster: Player[], candidate: Player, season) -> number` = `seasonTotal(roster+[candidate], s, true) − seasonTotal(roster, s, true)`.
  - `speedBonus(seconds: number, isBest: boolean) -> number` = `isBest ? 500 * Math.max(0, 1 - seconds/30) : 0`.
  - `gradePick(snap: {round, rosterIds: string[], availableIds: string[], pickedId, seconds}, season) -> {round, pickedId, pickedValue, bestId, bestValue, isBest, accuracy, bonus, points, seconds}`. Best is the highest `addedValue` over **all** `availableIds`. Ties go to the picked player if he's tied, otherwise the lowest ADP. `isBest = pickedValue >= bestValue`.
  - `gradeDraft(snaps, season) -> {picks: GradedPick[], score: number}`.
  - `teamAverage(roster: Player[], season) -> {avg: number /* 1 decimal */, weeks: Array<{week,total,starters}>}`, from `weeklyBreakdown`, with avg = sum ÷ `lastWeek`.

- [ ] **Step 1: Write failing tests**

```js
test('speed bonus only for best pick', () => {
  assert.equal(speedBonus(0, true), 500);
  assert.equal(speedBonus(15, true), 250);
  assert.equal(speedBonus(45, true), 0);
  assert.equal(speedBonus(0, false), 0);
});
test('perfect instant = 1500, perfect slow = 1000, 85% instant = 850', ...);
test('4th RB worth less than a needed WR (roster-aware)', () => {
  // roster: 3 strong RBs; candidates: RB4 (16/wk) vs WR (12/wk), no WRs on roster
  const g = gradePick({ rosterIds: ['r1','r2','r3'], availableIds: ['r4','w1'], pickedId: 'r4', seconds: 1 }, S);
  assert.equal(g.bestId, 'w1'); assert.equal(g.bonus, 0); assert.ok(g.points < 1000);
});
test('round 1 favours RB over higher-scoring QB (positional scarcity)', ...); // QB 22/wk vs repl 14; RB 18/wk vs repl 7
test('best is chosen from all available, not a filtered subset', ...); // pickedId QB; best is a WR in availableIds
test('bestValue 0 => accuracy 1; tie counts as best and gets bonus', ...);
test('teamAverage divides by lastWeek and uses no replacement', ...); // lastWeek 2, wk [10,20,0...] => avg 15
test('accuracy clamped at 0', ...); // picked player with 0 added value while best > 0 => points 0
```

- [ ] **Step 2: Run** `node --test tests/engine/grading.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement** `src/engine/20-grading.js` to the signatures. Formula: `points = Math.round(1000 * accuracy + bonus)`.
- [ ] **Step 4: Run** it and expect PASS. Also run a quick timing check: grading 10 snapshots with 140 available players each over a 17-week synthetic season must take < 200 ms in Node. Add it as a test with a generous bound.
- [ ] **Step 5: Commit:** `git commit -m "feat(engine): roster-aware pick grading and team average"`

---

### Task 4: Engine — draft order, computer picks, draft state

**Files:**
- Create: `src/engine/30-draft.js`
- Test: `tests/engine/draft.test.js`

**Interfaces:**
- Consumes: `BK.grading.indexSeason` (Task 3).
- Produces (`BK.draft`):
  - `ordinal(n) -> string`: 1st, 2nd, 3rd, 4th…12th (11th/12th/13th use "th").
  - `snakeOrder(teams = 12, rounds = 10) -> number[]`: team index 0..11 for each overall pick, length teams×rounds.
  - `mulberry32(seed) -> () => number`: a seeded RNG for tests. The game passes `Math.random`.
  - `buildBoard(players, rng) -> {[id]: number}` = `(adp ?? 200) * (0.85 + 0.30 * rng())`.
  - `cpuChoose(availableIds, teamRoster: Player[], round, board, byId) -> id`: the lowest board value that passes the QB/TE rules (no 2nd QB/TE before round 8, and max 2 each).
  - `newGame(season, userTeam /* 0..11 */, rng) -> Game`, where Game is `{season, board, order, pickIndex, userTeam, rosters: string[][], available: string[], sinceLastTurn: Array<{pick, team, id}>, snaps: Snap[], pickOpenedAt: number|null}`.
  - `advanceToUser(game) -> void`: runs computer picks until it's the user's turn or the draft is over. It resets `sinceLastTurn` at the start of each call.
  - `userPick(game, id, seconds) -> void`: pushes the snapshot `{round, rosterIds (before the pick), availableIds (all, before the pick), pickedId, seconds}`, applies the pick, then calls `advanceToUser`.
  - `isDone(game) -> boolean`: true once the user has 10 players.
  - `availableList(game, filter /* 'ALL'|'QB'|'RB'|'WR'|'TE' */) -> Player[]`: sorted by `adp` ascending, then `adp == null` players alphabetically by name.

- [ ] **Step 1: Write failing tests**

```js
test('snake order', () => { const o = snakeOrder(12, 10);
  assert.equal(o.length, 120); assert.deepEqual(o.slice(0, 3), [0,1,2]);
  assert.deepEqual(o.slice(11, 14), [11,11,10]); });
test('ordinal', () => assert.deepEqual([1,2,3,4,11,12].map(ordinal), ['1st','2nd','3rd','4th','11th','12th']));
test('board wobble stays within ±15% and nulls use 200', ...);
test('top-3 ADP player is gone by pick 5 across 200 seeds', ...);   // ADP 1.7, 4.5, 4.7 ... fixture
test('cpu skips 2nd QB before round 8 and 3rd QB ever', ...);
test('pool at user pick varies across seeds', ...);                  // compare available sets at the user's round-4 pick for 2 seeds
test('user at position 12 picks twice in a row with empty sinceLastTurn', ...);
test('user at position 1 gets the first pick immediately', ...);
test('snapshot availableIds include all positions regardless of UI filter', ...);
test('draft ends after the user\'s 10th pick', ...);
test('availableList sorts by ADP, nulls last alphabetical', ...);
```

- [ ] **Step 2: Run** `node --test tests/engine/draft.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement** `src/engine/30-draft.js`.
- [ ] **Step 4: Run** it and expect PASS.
- [ ] **Step 5: Commit:** `git commit -m "feat(engine): snake draft with ADP-wobble computer teams"`

---

### Task 5: Engine — high scores

**Files:**
- Create: `src/engine/40-scores.js`
- Test: `tests/engine/scores.test.js`

**Interfaces:**
- Produces (`BK.scores`):
  - `create(storage: {get(key): any, set(key, value): void}) -> Store`.
  - `Store.best(year, dataWeek) -> number|null`: returns null if nothing is stored, or if the stored dataWeek ≠ dataWeek.
  - `Store.submit(year, dataWeek, score) -> {isNew: boolean, previous: number|null}`.
  - `Store.all(currentWeeks: {[year]: dataWeek}) -> {[year]: number}`: only entries still valid.
  - `Store.overall(currentWeeks) -> {score, year}|null`.
  - Everything lives under the single key `'bk-scores'`.
  - **Any exception from storage is caught.** Reads then return null, and writes are dropped silently.
  - In the game: `BK.scores.create({get: k => recall(k), set: (k, v) => memorize(k, v)})`.

- [ ] **Step 1: Write failing tests:**
  - stores and returns the best per season
  - a lower score doesn't replace it
  - the current season's best is ignored after `dataWeek` changes
  - overall picks the highest valid entry
  - a storage that throws on get/set → `best` returns null, `submit` returns `{isNew: true, previous: null}`, and nothing throws
- [ ] **Step 2: Run** `node --test tests/engine/scores.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** it and expect PASS.
- [ ] **Step 5: Commit:** `git commit -m "feat(engine): per-season high scores with safe storage"`

---

### Task 6: Pipeline — nflverse weekly stats, rosters, byes, replacement

**Files:**
- Create: `pipeline/__init__.py`, `pipeline/nflverse.py`, `tests/__init__.py`, `tests/pipeline/__init__.py`
- Test: `tests/pipeline/test_nflverse.py`, plus fixtures `tests/fixtures/nflverse/` (trimmed real CSV excerpts: about 30 players, 2 seasons, with header rows exactly as downloaded)

**Interfaces:**
- Produces:
  - `download(url, cache_dir='.cache/nflverse') -> Path`: cached, and skips the download if the file exists. Pass `refresh=True` to force it for the current season. `.cache/` is gitignored.
  - `weekly_ppr(year) -> dict[player_id, {'name', 'pos', 'wk': list[float] (17), 'total': float}]`. Regular-season weeks 1–17 only, QB/RB/WR/TE only, PPR points rounded to 1 decimal. Weeks with no row are 0.
  - `last_completed_week(year) -> int`: 17 for past seasons. For the current season, the highest week ≤ 17 where every game in the schedule has a score.
  - `preseason_team(year) -> dict[player_id, team]`: from the Week 1 weekly roster.
  - `bye_weeks(year) -> dict[team, int|None]`: from the schedule, the first week in 1..17 with no game for that team.
  - `replacement(weekly, weeks) -> {'QB','RB','WR','TE'}`: the season total of rank 13/25/31/13 by total among all players at the position, ÷ `weeks`.
- **URLs (verify, and adjust in one constant if moved):**
  - weekly player stats: `https://github.com/nflverse/nflverse-data/releases/download/player_stats/player_stats_{year}.csv` (falls back to `.../stats_player/stats_player_week_{year}.csv`)
  - columns: `player_id`, `player_display_name`/`player_name`, `position`, `week`, `season_type`, `fantasy_points_ppr`
  - weekly rosters: `.../weekly_rosters/roster_weekly_{year}.csv`
  - schedule: `https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv`

- [ ] **Step 1: Write failing tests against the fixtures:**
  - 17-length weeks, with missing weeks = 0
  - week 18 and the postseason are excluded
  - non-skill positions are excluded
  - `replacement` picks the right ranks (fixture with known totals)
  - `bye_weeks` finds the bye
  - `last_completed_week` returns the last fully scored week for a fixture schedule with unplayed games
- [ ] **Step 2: Run** `python3 -m unittest tests.pipeline.test_nflverse -v`. Expected: FAIL.
- [ ] **Step 3: Implement** with `csv` and `urllib.request` only. The parsers take a file path so the tests never touch the network.
- [ ] **Step 4: Run** it and expect PASS.
- [ ] **Step 5: Commit:** `git commit -m "feat(pipeline): nflverse weekly PPR, rosters, byes, replacement"`

---

### Task 7: Pipeline — preseason ADP collection and name matching

**Files:**
- Create: `pipeline/adp.py`, `data/adp/sources.json`, `data/adp/name_overrides.csv` (header only)
- Test: `tests/pipeline/test_adp.py`, plus fixtures `tests/fixtures/adp/` (at least one real saved FantasyPros snapshot page and one FFC page, trimmed to about 40 rows)

**Interfaces:**
- Produces:
  - `week1_date(year) -> date`: the earliest Week 1 game day from the schedule (via `nflverse.download`).
  - `find_snapshot(url, before: date) -> (timestamp, archived_url) | None`: Wayback CDX API `https://web.archive.org/cdx/search/cdx?url=<url>&to=<YYYYMMDD>&filter=statuscode:200&output=json`, taking the latest result.
  - `parse_fantasypros(html) -> list[{'name','pos','team','adp'}]`
  - `parse_ffc(html) -> list[...]`
  - Both keep only QB/RB/WR/TE and raise `ValueError` if fewer than 100 rows parse (a page layout changed or the snapshot is bad).
  - `collect(year) -> (rows, source) | (None, None)`:
    1. Try FantasyPros (`fantasypros.com/nfl/adp/ppr-overall.php`), then FFC (`fantasyfootballcalculator.com/adp/ppr/12-team/all/{year}` and `.../adp/ppr/12-team/all`), each with `before = week1_date(year) − 1 day`.
    2. Write `data/adp/{year}.csv` and update `sources.json`.
    3. If neither works, record `null`.
  - `normalize(name) -> str`: lowercase; strip `.`, `'` and `-`; drop suffixes jr/sr/ii/iii/iv/v; collapse spaces.
  - `match(rows, weekly, overrides) -> (matched: list[row+player_id], unmatched: list[row])`. Matches on (normalized name, pos). The overrides file wins. If there are several candidates, prefer the one with the most games that season. Unmatched rows are reported, never dropped silently.
- `python3 -m pipeline.adp --year 2014` collects one season and prints source, snapshot date, row count and unmatched names.

- [ ] **Step 1: Write failing tests:**
  - the FantasyPros fixture parses to the expected first 5 rows (names, pos, team, adp as floats)
  - the FFC fixture likewise
  - fewer than 100 rows → `ValueError`
  - `normalize("D.J. Moore") == normalize("DJ Moore")`
  - `normalize("Odell Beckham Jr.") == "odell beckham"`
  - an override beats name matching
  - an unmatched row is returned in `unmatched`
  - a CDX JSON fixture → the latest timestamp before the date is chosen
- [ ] **Step 2: Run** `python3 -m unittest tests.pipeline.test_adp -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Save the real pages used for the fixtures with the archived URL in a comment at the top of the fixture file.
- [ ] **Step 4: Run** it and expect PASS.
- [ ] **Step 5: Commit:** `git commit -m "feat(pipeline): preseason ADP from Wayback snapshots with name matching"`

---

### Task 8: Pipeline — season pool, JS writer, update CLI

**Files:**
- Create: `pipeline/season.py`, `pipeline/write_js.py`, `pipeline/update_data.py`
- Test: `tests/pipeline/test_season.py`, plus `tests/fixtures/season-fixture.js` (generated by the test helper, and committed for the e2e test)

**Interfaces:**
- Consumes: Task 6 (`weekly_ppr`, `last_completed_week`, `preseason_team`, `bye_weeks`, `replacement`) and Task 7 (`match`, the stored CSVs, `sources.json`).
- Produces:
  - `build_season(year, weekly, prev_weekly, adp_matched, teams, byes, last_week, source) -> dict` (the season record shape above, keys verbatim). It builds the pool from three parts:
    1. **ADP base:** the top 150 matched players by ADP.
    2. **Breakouts:** players not in the base whose value = `total − repl[pos] × last_week` ranks in the top 150 by value among all players. They get `adp: null`.
    3. **Decoys:** as many players as there are breakouts, taken from `prev_weekly` by previous-season total. They must not already be in the pool, must have a row in this season's data, and get `adp: null`. They're chosen without looking at this season's totals.
  - `team` comes from the ADP row; for null-ADP players it comes from `preseason_team`, falling back to the nflverse team in their first game.
  - `bye` comes from `byes[team]`.
  - `to_js(record) -> str` returns `BK.seasons[YYYY] = {...};` inside the standard wrapper. It sets `BK.seasons = BK.seasons || {}` first.
  - `update_data.py`:
    - `python3 -m pipeline.update_data [--seasons 2010-2026] [--current 2026] [--collect-adp] [--no-build]`
    - For each season it loads or collects ADP, builds the record and writes `src/data/season-YYYY.js`.
    - It skips seasons whose source is `null`, and prints a summary table: season, source, snapshot, players, breakouts, unmatched.
    - Then it runs `tools/build.sh` unless `--no-build` is given.
    - The current season always re-downloads its stats.

- [ ] **Step 1: Write failing tests (synthetic inputs):**
  - the pool contains the ADP top 150
  - a high scorer outside the ADP list is included with `adp=None`
  - the decoy count equals the breakout count, and decoys don't depend on this season's totals: swapping two non-pool players' this-season totals leaves the decoy set unchanged
  - an in-progress season has `lastWeek < 17`, and its weeks after `lastWeek` are 0
  - `to_js` output, run through Node (`subprocess`, `node -e`), defines `BK.seasons[year]` with the exact keys
- [ ] **Step 2: Run** `python3 -m unittest tests.pipeline.test_season -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** it and expect PASS. Generate `tests/fixtures/season-fixture.js`: year 2099, about 160 synthetic players, `lastWeek: 17`, source site "Fixture".
- [ ] **Step 5: Commit:** `git commit -m "feat(pipeline): season pool with breakouts and decoys, JS writer, update CLI"`

---

### Task 9: Screens — title, how to play, season pick, draft position

**Files:**
- Modify: `src/story/10-init.twee`, `src/story/20-screens.twee`
- Modify: `tests/e2e/smoke.js`

**Interfaces:**
- Consumes:
  - `BK.seasons` (any loaded season files)
  - `BK.scores` (Task 5)
  - `BK.draft.ordinal`, `newGame`, `advanceToUser` (Task 4)
- Produces:
  - **StoryInit:**
    - `setup.BK = window.BK`
    - `setup.scores = BK.scores.create({...memorize/recall...})`
    - `setup.years`: sorted descending
    - `setup.currentWeeks = {year: season.lastWeek}`
  - **Story variables:**
    - `$seenHowTo` (boolean)
    - `$year`
    - `$game`: the Game object. It's kept in `setup.game` and **not** in story variables, so SugarCube doesn't serialize the board and season on every passage. Only `$year` and `$userTeam` are in story state.
  - **Passages:**
    - `Title`: h1, Play, How to Play, and the overall best (or "No high score yet")
    - `HowToPlay`
    - `PickSeason`: one link per season with its best score; picking sets `$year`
    - `DraftPosition`: rolls `$userTeam = random(0, 11)`, shows "You have the 7th pick", and its link creates `setup.game` and goes to `Draft`
  - Play goes to `HowToPlay` the first time (when `$seenHowTo` is false, also tracked in `memorize('bk-seen-howto')`), otherwise to `PickSeason`.
- **How to Play content (wording is the builder's, but it must cover all of this):**
  - what a draft is
  - the lineup (1 QB, 2 RB, 2 WR, 1 TE, 1 FLEX, 3 bench)
  - each pick is graded against the best pick you could have made, judged by what really happened that season
  - position needs matter: a 4th RB helps less than a WR you're missing
  - the speed bonus: up to +500, gone after 30 seconds, and **only if you took the best player**
  - the two results figures: Ball Knowledge score (max 15,000) and team weekly average
  - computer teams draft like real people did that preseason

- [ ] **Step 1: Extend the smoke test** (build with `tests/fixtures/season-fixture.js` copied into a temp `src/data`, via `tools/build.sh` with an env var `BK_EXTRA_DATA=tests/fixtures`):
  - Play shows How to Play on a first visit and PickSeason on a second
  - the How to Play text contains "+500", "30 seconds" and "15,000"
  - PickSeason lists 2099
  - DraftPosition shows a string matching `/You have the (1st|2nd|3rd|[4-9]th|1[0-2]th) pick/`
- [ ] **Step 2: Run** `tools/build.sh && node tests/e2e/smoke.js published/ball-knowledge.html`. Expected: FAIL.
- [ ] **Step 3: Implement the passages** and add `BK_EXTRA_DATA` support to `build.sh` (an extra source directory appended to the tweego call).
- [ ] **Step 4: Run** it and expect PASS.
- [ ] **Step 5: Commit:** `git commit -m "feat(story): title, how to play, season pick, draft position"`

---

### Task 10: Screens — draft

**Files:**
- Create: `src/ui/50-draft-view.js`
- Modify: `src/story/30-draft.twee`, `tests/e2e/smoke.js`

**Interfaces:**
- Consumes: `BK.draft.availableList`, `userPick`, `isDone`, `ordinal` (Task 4).
- Produces: `BK.ui.renderDraft(container: HTMLElement, game, onDone: () => void) -> void`. It renders:
  - **Header:** round, overall pick number, and the user's roster by slot (QB, RB, RB, WR, WR, TE, FLEX, BN×3, filled greedily by ADP order of picks)
  - **"Picks since your last turn":** `pick# — Name (POS)`, from `game.sinceLastTurn`
  - **Filter buttons:** All/QB/RB/WR/TE
  - **The available list:** rows of `ADP (1 decimal, or "—") · Name · POS · TEAM · [Draft]`
  - **Bonus bar:** labelled "Speed bonus: +N (best pick only)"
- **Timer:** `game.pickOpenedAt = performance.now()` when a pick screen renders. On Draft, `seconds = (performance.now() − pickOpenedAt)/1000`. Filtering re-renders only the list and does not reset the timer. The bar updates every 100 ms with `requestAnimationFrame` or `setInterval`, cleared on each pick.
- After `userPick`, if `isDone(game)`, call `onDone()`. The passage's onDone does `Engine.play('Grading')`. Otherwise it re-renders.
- `30-draft.twee` holds a `<div id="bk-draft"></div>` and `<<done>><<run setup.BK.ui.renderDraft(document.getElementById('bk-draft'), setup.game, function(){ Engine.play('Grading') })>><</done>>`.

- [ ] **Step 1: Extend the smoke test.** Draft all 10 picks by clicking the first row each time; for one pick, click the "WR" filter first. Then assert:
  - the URL/passage reaches Grading/Results
  - during the draft, the page text never matches the regex `/\bpts\b|points/i` inside `#bk-draft` (**the no-leak check**)
  - the ADP column is non-decreasing for numeric rows, and "—" rows come last
  - the filter shows only WR rows
  - the bonus label reads +500 at open and less after 1 second (use `page.clock` or wait 1100 ms)
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** and expect PASS.
- [ ] **Step 5: Commit:** `git commit -m "feat(ui): draft screen with ADP list, filter, bonus bar"`

---

### Task 11: Screens — grading and results

**Files:**
- Create: `src/ui/60-results-view.js`
- Modify: `src/story/40-results.twee`, `tests/e2e/smoke.js`

**Interfaces:**
- Consumes:
  - `BK.grading.gradeDraft` and `teamAverage` (Task 3)
  - `setup.scores` (Task 9)
  - `game.snaps` and `game.rosters[game.userTeam]` (Task 4)
- Produces: `BK.ui.renderResults(container, game, scores) -> {score, avg, isNew}`. It renders:
  - **Headline:** "BALL KNOWLEDGE SCORE" with the score formatted with commas, plus "NEW HIGH SCORE" when `submit(...).isNew` and the score > 0. "TEAM WEEKLY AVG" in points to 1 decimal. For an in-progress season, add "(through Week N)".
  - **Pick by pick:** one row per pick: `Rd · You: Name (+value) · Best: Name (+value) ✓ if isBest · Ns · points`. Values are rounded to whole points.
  - **Week by week:** a table with players as rows and weeks 1..`lastWeek` as columns. Starters are highlighted (`class="starter"`). A cell is "BYE" when `wk == 0` and the week == `player.bye`. A team total row runs along the bottom.
  - **Buttons:** Play Again (same `$year` → `DraftPosition`) and Pick Another Season (→ `PickSeason`).
- The `Grading` passage shows "Grading your picks…" and moves on to `Results` with `<<timed 50ms>><<goto "Results">><</timed>>`. Grading runs on Results render.

- [ ] **Step 1: Extend the smoke test** after the draft:
  - both headline labels are present
  - there are exactly 10 pick rows
  - the score equals the sum of the pick points
  - the week grid has 17 week columns for the fixture season
  - time from the Draft click to the Results render is < 3000 ms
  - Play Again leads to DraftPosition
  - a second run's title screen shows a high score
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `tools/test.sh`. Expected: everything passes.
- [ ] **Step 5: Commit:** `git commit -m "feat(ui): grading and results with pick-by-pick and week grid"`

---

### Task 12: Real data, full-season check and docs

**Files:**
- Create: `data/adp/YYYY.csv` for each season that has a source, `src/data/season-YYYY.js`
- Modify: `data/adp/sources.json`, `data/adp/name_overrides.csv`, `README.md`

- [ ] **Step 1: Collect ADP for 2010 through the current season:** `python3 -m pipeline.update_data --seasons 2010-2026 --current 2026 --collect-adp --no-build`.
  - Read the summary.
  - For every season with unmatched names, add rows to `name_overrides.csv` until unmatched is 0 or only covers players outside the top 150 ADP. Rerun.
- [ ] **Step 2: Hindsight spot-check** (record the results in the commit message):
  - 2026: Isaiah Likely's ADP must be his preseason value, not about 47.
  - 2022: McCaffrey's team is CAR.
  - One early season (2010 or the earliest available): the top 5 ADP look like that year's real drafts (e.g. 2010 Chris Johnson / Adrian Peterson near the top).
- [ ] **Step 3: Build** with `tools/build.sh`. Play one real season end to end in the smoke test by running it once with `BK_SMOKE_YEAR=2014`. Grading must still render in < 3000 ms.
- [ ] **Step 4: Finish the README:**
  - how to play
  - the season list, with source and snapshot per season, and any seasons left out and why
  - "Updating weekly": `python3 -m pipeline.update_data --seasons 2026 --current 2026`, then commit
  - "Adding a new season"
  - how scoring works, in two paragraphs the author can reuse in the presentation
- [ ] **Step 5: Run** `tools/test.sh` (all green), then commit:

```bash
git add -A && git commit -m "data: seasons 2010-2026 with preseason ADP and nflverse weekly PPR"
```
