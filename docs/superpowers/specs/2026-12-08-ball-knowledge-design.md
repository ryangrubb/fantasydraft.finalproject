# Ball Knowledge — Design

**Date:** 2026-12-08 (supersedes the 2026-11-17 "Fantasy Draft Game" design)
**Status:** Approved by the author, 2026-12-08
**Repo:** `ryangrubb/fantasydraft.finalproject`
**Current source:** `src/fantasy-draft.twee` (3 Harlowe passages, to be rewritten in SugarCube)

## Intent

**Ball Knowledge** is a Twine game that tests how well you remember how NFL players actually performed in a given season.

- You pick a season from 2010 to the current one.
- You draft a fantasy team against 11 computer teams, who draft the way real people did that preseason.
- **Every pick is graded, like a quiz.** The game asks whether you took the player who would have helped your team most that season, given who you already had and what really happened week by week: breakouts, busts, injuries and byes.
- **Fast, correct picks earn a bonus,** like Kahoot. Fast wrong picks earn almost nothing.

You replay to beat your high score and to try other seasons. Knowing who got hurt in which week of 2014 is "ball knowledge", and the game rewards it.

This is the author's final project, and they will present it. Everything should be easy to explain.

## Goals

- **Skill decides the score:** knowledge of real player performance, by season.
- **Every pick feels like a question with a right answer.** The results show what the right answer was.
- **Variety:** 17 seasons (2010 to the current one), and computer teams that draft a little differently every game.
- **Updatable:** a script pulls the latest NFL data into the game, so the current season stays current.
- **Beginner friendly:** a first-time player can learn the game from the instructions screen.
- **Fast to play:** a full draft and its results take a few minutes.

## Non-goals

- Head-to-head matchups, standings or playoffs.
- Kickers and team defenses.
- Trades, waivers, or setting your own weekly lineup.
- The game downloading data by itself while someone plays.
- Random or simulated injuries. Only real ones count.
- Seasons before 2010.

## Anti-goals (would make it a failure even if it works)

- **Leaking the answers during the draft:** showing season points, weekly scores, or the grading values before the results screen. Real ADP is fine to show, because it's public and is what drafters actually saw.
- **Rewarding speed over knowledge:** a fast wrong pick must never beat a slow right one.
- **Hindsight in the computer drafters:** they must draft from **preseason** ADP from **real drafts**, not from rankings published after games were played, and not from expert rankings.
- **A slog:** long waits during the draft, or a grading screen that takes more than a few seconds.
- **Unexplainable scoring:** if the author can't explain a number in a presentation, it's too complicated.

## Constraints

- **Twine with SugarCube 2** (the author's decision). The project starts over from the existing story, keeping its look: a dark background, an Impact-style title font and blue links.
- **Speed:** grading must take no more than a few seconds. A test showed Harlowe could not grade in under 25 minutes, while the same grading in JavaScript took 0.02 seconds. That test is why the project moved to SugarCube.
- **Format:** the game is one HTML file that opens in any browser, with no server and no network access while playing.
- **Scoring:** full PPR, 12-team league.

## Approaches considered

1. **SugarCube (chosen).** Still Twine, but with real JavaScript inside the story. Grading, the computer picks and the timers are fast and simple, and SugarCube has built-in storage for high scores. The cost is rewriting the 3 existing Harlowe passages.
2. **Harlowe screens plus a separate JavaScript engine.** It keeps Harlowe, but Harlowe hides its variables from JavaScript, so data would have to pass through the page. That's two systems taped together, and hard to fix or explain.
3. **Everything in Harlowe with simplified grading.** Values would be worked out in advance, without looking at your roster. It loses the roster-aware grading the author wants most ("a 4th RB is worth less than a WR you need").
4. **Plain web app (no Twine):** not considered, because the project is a Twine game.

The original Harlowe-only plan was dropped after a speed test. Grading in Harlowe did not finish in 25 minutes.

## Decided by the author

- **Title:** Ball Knowledge.
- **Concept:** it tests knowledge of real player performance by season.
- **Seasons:** selectable from 2010 to the current season.
- **Update feature:** the latest NFL data can be brought into the game.
- **Story format:** SugarCube.
- **Draft:** 12 teams, snake order, a random draft position, and a starting lineup of 1 QB, 2 RB, 2 WR, 1 TE and 1 FLEX, plus a bench.
- **Computer teams:**
  - They draft by real preseason ADP, built from real drafts, not experts.
  - The ADP is wobbled ±15% each game, so the pool at your pick varies.
  - No 2nd QB or 2nd TE before round 8.
- **ADP source:** FantasyPros PPR ADP, using the snapshot from just before Week 1 (via the Wayback Machine).
- **During the draft:** available players are listed by real ADP.
- **No random injuries in any year.** Real weekly results include real injuries and byes.
- **Scoring:**
  - Points per pick, based on how close your pick was to the best possible pick.
  - "Best" is **roster-aware** (C): a 4th RB is worth less than a WR you need.
  - It also reflects **positional scarcity** (B): the drop from a top RB to a fill-in is bigger than for QBs.
- **Speed bonus:**
  - There's no time limit on picking.
  - The full bonus holds for a 20-second look period, then runs out over the next 30 seconds (50 seconds in all).
  - It must never reward a fast wrong pick.
  - **The bonus applies only to the best pick (✓).** Any other pick earns its accuracy points and no bonus.
- **Results screen:**
  - Two headline figures: the Ball Knowledge score (pick points) and the team weekly average.
  - A pick-by-pick breakdown that shows the best pick you could have made.
  - A week-by-week grid of your players' scores.
- **Instructions:** a how-to-play screen for first-time players.

## Calls made in the conversation (proposed by Claude, not objected to)

- **Draft length:** 10 rounds, so 7 starters + 3 bench.
- **Pool:** about 150 players per season (more on this below).
- **ADP display:** the ADP number is shown, and a position filter (All/QB/RB/WR/TE) sits above the list.
- **Breakout players** are in the pool with no ADP. They're listed at the bottom with "—", and computer teams rarely take them early.
- **Pick formula:** 1,000 × accuracy. The best pick also gets a speed bonus of up to +500, which holds for 20 seconds, then shrinks to 0 over 30 more (see Grading).
- **The update feature is a script in the repository,** not something the game does while you play.
- **A bonus bar** on screen stays full for the 20-second look period (with a countdown), then drains over 30 seconds.

## How it works

### Data

**One data file per season,** generated by the update script and included in the story's JavaScript. For each season the game needs:

- **Season facts:**
  - the year
  - the number of fantasy weeks scored (weeks 1–17, see below)
  - for the current season, the last week with data
  - replacement-level weekly scores for QB, RB, WR and TE
- **Players** (about 150):
  - `name`, `pos` (QB/RB/WR/TE)
  - `team`: his team **at the start of that season**, from the ADP snapshot, or from nflverse Week 1 rosters for players with no ADP. Showing his later team would be hindsight (e.g. 2022 McCaffrey shows CAR, not SF). *(Claude's call, from the no-hindsight anti-goal.)*
  - `adp`: preseason, or none for breakouts
  - `wk`: weekly PPR points for weeks 1–17. A week with no game (bye, injury, inactive) counts as 0.

**Weeks scored** *(Claude's call)*: weeks 1–17 every season.
- Through 2020, that's the whole regular season.
- From 2021, week 18 is skipped, as most fantasy leagues do.
- For the season in progress, only completed weeks count, and the results screen says so ("through Week 14").

**Weekly stats source:** **nflverse** public data (free files on GitHub). It has weekly player stats with PPR fantasy points back to 1999, and team schedules for byes. Using it means one source and one method for every season.

**Preseason ADP:**
- **Primary source:** FantasyPros PPR overall ADP, using the latest Wayback Machine snapshot before each season's Week 1. It's built from real drafts across ESPN, Sleeper, CBS, NFL.com and others.
- **Risk:** FantasyPros ADP or its archived snapshots may not reach back to 2010. For any season where it doesn't, the fallback is **Fantasy Football Calculator** 12-team PPR ADP from preseason mock drafts by regular users (also via the Wayback Machine, or its year archive). That's still draft-based and not expert rankings, which keeps to the author's rule.
- If neither source exists for a season, that season is left out, and the README says so. No ADP is ever invented.
- Each season's source, snapshot date and URL are recorded in its data file.
- ADP for a past season never changes, so it's collected once and stored in the repo as a small table per season. The update script reuses it.
- **Name matching:** ADP names and nflverse names don't always match (e.g. "DJ Moore" vs "D.J. Moore"). The script matches them using nflverse's ID/name tables, and lists anything it couldn't match so a person can fix it.

**Pool for each season:**
1. The top ~150 by ADP (QB/RB/WR/TE only).
2. **Breakouts:** players outside that list whose season total would put them in the top ~150 by points above replacement. They get no ADP.
3. **Decoys** *(Claude's call)*: an equal number of other undrafted players, picked **without looking at that season's results**. Use the best of last season's scorers who aren't already in the pool. Without decoys, the "—" group would simply be a list of the breakouts, which gives away the answers.

Breakouts and decoys are shown together in the "—" group, in alphabetical order. **Trimming the pool to size uses ADP only, never results.**

**Replacement level** *(Claude's call)*: per season, for each position, the average weekly points of the **QB13, RB25, WR31 and TE13** by season total. That's roughly the best player still on waivers in a 12-team league.

### Update script

A script in the repo, e.g. `tools/update_data`. When run, it:
1. Downloads nflverse weekly stats and schedules for each season it builds.
2. Reads the stored ADP table for each season.
3. Builds each season's pool and replacement levels.
4. Writes the season data files.
5. Rebuilds the game HTML.

**Normal use:** run it once a week during the season to refresh the current season, then commit. The README explains how.

**Adding a new season:** collect that season's preseason ADP table, then run the script.

### Screens

1. **Title:** "Ball Knowledge", with Play, How to Play, and the best scores.
2. **How to Play,** written for someone who has never played fantasy football. It covers:
   - what a draft is
   - the lineup (1 QB, 2 RB, 2 WR, 1 TE, 1 FLEX, 3 bench)
   - that you're graded on each pick against the best pick you could have made, judged by what really happened that season
   - that position needs matter: a 4th RB helps less than a WR you're missing
   - the speed bonus (up to +500 points, full for 20 seconds then gone 30 seconds later, and **only if you took the best player**)
   - the two figures on the results screen

   Linked from the title screen, and shown automatically the first time someone plays.
3. **Pick a season:** 2010 to the current season. Shows your best score for each season you've played.
4. **Draft position:** random from 1 to 12, shown with the correct ordinal ("7th pick").
5. **Draft:** see below.
6. **Grading:** a short "Grading your picks…" message, then results.
7. **Results:** see below. Ends with Play Again (same season) and Pick Another Season.

### Draft

**Order:** snake, 10 rounds.

**Computer teams:**
- At the start of each game, every player gets a **board value = ADP × a random factor from 0.85 to 1.15**.
- Breakouts (no ADP) are treated as ADP 200.
- On each computer pick, the team takes the available player with the **lowest board value**.
- **Roster rules (QB and TE only):** no 2nd QB or 2nd TE before round 8, and at most 2 QBs and 2 TEs. There are no limits on RB or WR.
- Computer picks are instant. The player sees a "Picks since your last turn" list.
- After the player's 10th pick, the draft ends. There's no need to finish the remaining computer picks.

**Player's pick:**
- **Header:** the round and pick number, plus your roster so far, shown by slot.
- **Available players:** one list sorted by real ADP, with breakouts at the bottom (alphabetical, "—").
- Each row shows ADP, name, position, team, and a Draft button.
- **Position filter:** All / QB / RB / WR / TE.
- **Bonus bar:** starts full (+500) when the pick opens, shows a 20-second "clock starts in" countdown, then drains to 0 over 30 seconds. It's labelled as only paying out for the best pick.
- **The timer measures from when the pick screen appears to the click.** Using the filter doesn't pause it.

### Grading (the core)

**Each pick is graded against the roster you had just before making it.**

**Added value of a candidate:**
1. **Your roster before the pick.** Start with the players you already drafted. Fill every empty starting slot with a replacement-level player for that position.
2. **Score that roster over the season.** For each scored week, set the best lineup:
   - the best QB
   - the best 2 RBs
   - the best 2 WRs
   - the best TE
   - FLEX: the best remaining RB, WR or TE

   Use each player's real points that week. Replacement players score the replacement level every week. Add up the weekly totals.
3. **Add the candidate and score it again.**
4. **Added value = (total with him) − (total without him).**

Bench players count only in weeks when they'd outscore a starter, for example because of a bye or injury.

**The best pick** is the available player with the highest added value. "Available" means every player still on the board when you picked, not only the ones shown by the position filter.

**Accuracy** = your player's added value ÷ the best player's added value.
- Floor at 0, cap at 1.
- If the best added value is 0, every pick gets accuracy 1, because nobody could have helped.

**Speed bonus** = 500 × clamp(1 − (seconds − 20) ÷ 30, 0, 1): a 20-second look period at the full bonus, then a 30-second drain (author's change after playtesting), **only if your pick was the best pick**. Otherwise it's 0. *(Author's decision: speed only pays off when you're right. A fast near-miss can never beat a slow perfect pick.)*

**Pick points** = round(1,000 × accuracy + speed bonus).
- Ties: if your player's added value equals the best, he counts as the best pick.
- Examples: perfect and instant = 1,500; perfect after 50 seconds = 1,000; perfect within 20 seconds = 1,500; 85% and instant = 850.

**Ball Knowledge score** = the sum of the 10 pick points. The maximum is 15,000.

**When to grade:** after the draft, on the grading screen. The game saves a snapshot at each of your picks (who was available, your roster, and your time), so it can grade them later. The JavaScript test suggests this takes well under a second.

### Results

**Headline figures:**
- **Ball Knowledge score** (e.g. 11,240), with "NEW HIGH SCORE" if it's your best for that season.
- **Team weekly average:** the average of your real team's weekly best-lineup totals.
  - It uses only your drafted players. An empty slot scores 0, and no replacement players are used.
  - It counts the scored weeks, or the completed weeks for the current season.

**Pick by pick,** one row per pick:
- round
- your player and his added value
- the best pick and his added value (a ✓ if you took him)
- seconds taken
- pick points

**Week by week:**
- A grid with your 10 players as rows and the weeks as columns.
- Each cell shows the player's real points. Starters are highlighted, and a 0 is marked as BYE if he had no game.
- A team total row runs along the bottom.

**Buttons:** Play Again and Pick Another Season.

### High scores

- Stored in the browser with SugarCube's persistent storage, so they survive closing the browser.
- The game keeps the **best Ball Knowledge score for each season**, plus the overall best, shown on the title screen.
- **Current season** *(Claude's call)*: its best score is tagged with the data week it was set on ("through Week 14"). When an update moves the data on, that season's best resets, because the right answers have changed. Past seasons never change.

## Left to the builder

- Passage names, file layout inside the repo, and code structure.
- Exact wording (except the content list for How to Play), layout and styling, within the existing dark theme.
- **Build tooling:** for example Tweego with SugarCube. `src/` is the source of truth and `published/` is the built game. The README must explain how to rebuild and how to run the update script.
- **The update script's language,** with Python preferred, and how it fetches and caches data.
- How the data files are included (Story JavaScript, separate passages, etc.), as long as the published game is one HTML file.
- Writing the code so it can be tested, especially the grading and the computer-pick logic.
