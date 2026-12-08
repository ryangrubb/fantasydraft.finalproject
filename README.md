# Ball Knowledge

A fantasy-football draft quiz game built with [Twine](https://twinery.org/) / [SugarCube 2](https://www.motoslave.net/sugarcube/2/). Pick a past season, draft against computer teams using only preseason ADP, then see how your picks scored. The published game is a single HTML file that needs no server or network.

## Layout

| Path | What it is |
|------|------------|
| `src/story/` | Twee passages and `style.css` (SugarCube story). |
| `src/engine/` | Game logic in plain JavaScript (tested with `node --test`). |
| `src/ui/` | UI passages and scripts. |
| `src/data/` | Generated season data. |
| `tools/` | `setup.sh`, `build.sh`, `test.sh`. `tools/vendor/` is downloaded, not committed. |
| `tests/` | Engine, pipeline and end-to-end tests. |
| `published/ball-knowledge.html` | The playable game. Open it in a browser. |
| `docs/superpowers/` | Design spec and implementation plan. |

## Commands

- `tools/setup.sh` downloads Tweego 2.1.1 and SugarCube 2.37.3 into `tools/vendor/` (safe to re-run). It fetches the linux-x64 Tweego, so rebuilding and updating data needs Linux; playing the committed HTML works anywhere.
- `tools/build.sh` compiles the game to `published/ball-knowledge.html` (override with `BK_OUT`).
- `tools/test.sh` runs the engine tests, the pipeline tests and the browser smoke test. The e2e test needs Playwright with Chromium installed globally.

## How to play

1. Press Play, read the rules, and pick a season.
2. You are one of 12 teams in a snake draft, 10 rounds. Your lineup is 1 QB, 2 RB, 2 WR, 1 TE, 1 FLEX (RB/WR/TE) and 3 bench spots.
3. During the draft you only see each player's name, position, preseason team and ADP (average draft position). You never see how anyone actually performed.
4. The 11 computer teams draft the way real people did that preseason, with a little randomness.
5. After your tenth pick every pick is graded against the best player you could have taken at that moment, using what really happened that season (full PPR, weeks 1 to 17). You also see your lineup's week-by-week points. High scores are saved in your browser per season, plus an overall best.

## Seasons

Every ADP number comes from one source: **Fantasy Football Calculator, 12-team PPR ADP** (`https://fantasyfootballcalculator.com/adp/ppr/12-team/all/<year>`). It is real draft data from before the season, never an expert ranking, and no ADP is ever invented. FantasyPros was the first choice, but its archived year pages are not reachable and its live year pages only expose five rows, so it is not used. Weekly points are nflverse full-PPR stats.

"Drafts" is the number of mock drafts Fantasy Football Calculator averaged, over the dates shown. A season is **flagged** when its window runs past Week 1 kickoff: some of those drafts happened after the season had started.

| Season | FFC draft window | Drafts | Players | Flagged |
|--------|------------------|-------:|--------:|---------|
| 2010 | 2010-09-03 to 2010-09-08 | 898 | 246 | No |
| 2011 | 2011-09-06 to 2011-09-09 | 600 | 232 | **Yes**: some drafts in this window happened after Week 1 kicked off |
| 2013 | 2013-09-02 to 2013-09-04 | 764 | 246 | No |
| 2014 | 2014-08-31 to 2014-09-01 | 635 | 230 | No |
| 2015 | 2015-09-06 to 2015-09-09 | 844 | 250 | No |
| 2016 | 2016-09-01 to 2016-09-02 | 956 | 242 | No |
| 2017 | 2017-09-03 to 2017-09-04 | 685 | 250 | No |
| 2018 | 2018-09-01 to 2018-09-04 | 2,494 | 244 | No |
| 2019 | 2019-09-02 to 2019-09-04 | 2,167 | 238 | No |
| 2020 | 2020-08-30 to 2020-09-01 | 2,403 | 248 | No |
| 2021 | 2021-08-31 to 2021-09-01 | 1,709 | 232 | No |
| 2022 | 2022-09-03 to 2022-09-04 | 1,633 | 230 | No |
| 2023 | 2023-08-30 to 2023-09-01 | 3,146 | 234 | No |
| 2024 | 2024-08-31 to 2024-09-01 | 1,371 | 234 | No |
| 2025 | 2025-08-25 to 2025-09-01 | 8,470 | 238 | No |
| 2026 | 2026-09-08 to 2026-09-15 | 733 | 236 | **Yes**: some drafts in this window happened after Week 1 kicked off |

"Players" is the draftable pool for that season: the top of the ADP list, plus the season's biggest breakouts (players nobody drafted high) and an equal number of decoys (proven veterans from the year before), so ADP alone cannot win.

The 2026 season is in progress: it only counts weeks played so far (through Week 13 at the last update), and its high score is ignored once the data week changes.

### Seasons left out

- **2012**: Fantasy Football Calculator's 2012 page only has 92 rows of ADP and the game needs at least 100, so there is no usable preseason ADP source. The season is left out rather than filled in.

## Updating weekly

While a season is in progress, refresh its stats and rebuild:

```
python3 -m pipeline.update_data --seasons 2026 --current 2026
git add -A && git commit -m "data: update 2026 through latest week"
```

This re-downloads the current season's nflverse stats, keeps the stored ADP in `data/adp/2026.csv`, writes `src/data/season-2026.js` and rebuilds `published/ball-knowledge.html`.

## Adding a new season

1. Collect the ADP and build the data (replace 2027 with the year; `--current` is the season in progress):
   ```
   python3 -m pipeline.update_data --seasons 2027 --current 2027 --collect-adp
   ```
2. Read the summary. If it lists unmatched names, add a row for each one to `data/adp/name_overrides.csv` (`adp_name,pos,nflverse_player_id`), looking the id up in the nflverse stats or weekly roster file for that season, and rerun. nflverse sometimes lists a player at the wrong position, so use the position the ADP list gives.
3. Check `data/adp/sources.json` for the season: if `after_kickoff` is true, add the "some drafts happened after Week 1" flag to the season table above.
4. Run `tools/test.sh`, then commit `data/adp/`, `src/data/` and `published/`.

If a known season shows `null` in `data/adp/sources.json` after `--collect-adp` (a transient fetch failure), restore it with `git checkout data/adp/sources.json`.

If a season has no usable ADP source (fewer than 100 rows), the pipeline skips it; list it under "Seasons left out".

## How scoring works

Each pick is worth up to 1,000 points. A pick is judged by how much it added over a player you could have picked up for free (a waiver-level fill-in at that position), not by raw points, and it is roster-aware: what a player adds depends on your lineup, so a third QB or a second tight end is worth little while a starting RB or WR is worth a lot. Your accuracy is your pick's added value divided by the added value of the best pick available at that moment (between 0 and 1), and you get 1,000 times that. Only the best pick earns a speed bonus: up to 500 extra points. You get a 20-second look at your options with the full bonus, then it shrinks evenly to zero over the next 30 seconds, so the full bonus needs the right player within 20 seconds. Ten picks make the maximum score 15,000.

The computer teams are not perfect copies of history. Each one takes the player with the lowest "board value", which is the real ADP multiplied by a random factor between 0.85 and 1.15, rolled fresh every game. That plus or minus 15% wobble means a player can slip a few spots or get taken early, so you cannot memorise one draft and replay it. Players with no ADP are treated as ADP 200. The computers never take a second QB or TE before round 8 and never more than two of either.
