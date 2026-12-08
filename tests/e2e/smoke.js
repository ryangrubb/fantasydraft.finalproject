// Usage: NODE_PATH=$(npm root -g) node tests/e2e/smoke.js <built-html-path>
// BK_SMOKE_YEAR chooses the season for later checks (default 2099).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const htmlPath = process.argv[2];
if (!htmlPath) {
  console.error('usage: node tests/e2e/smoke.js <html-path>');
  process.exit(2);
}
const abs = path.resolve(htmlPath);
const year = Number(process.env.BK_SMOKE_YEAR || 2099);

(async () => {
  assert.ok(fs.existsSync(abs), `built game not found: ${abs}`);
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.goto('file://' + abs);
    await page.locator('#passages h1').waitFor();
    assert.equal((await page.locator('#passages h1').innerText()).toUpperCase(), 'BALL KNOWLEDGE');
    const text = () => page.locator('#passages').innerText();
    assert.match(await text(), /No high score yet/);

    // First Play -> How to Play, with the rules that matter.
    await page.locator('#passages').getByText('Play', { exact: true }).click();
    await page.getByRole('heading', { name: /how to play/i }).waitFor();
    const howTo = await text();
    for (const needle of ['+500', '20 seconds', '30 seconds', '15,000', '1 QB', '3 bench']) {
      assert.ok(howTo.includes(needle), `How to Play should mention ${needle}`);
    }

    // Second Play (after returning to the title) -> PickSeason.
    await page.locator('#passages').getByText('Back to title').click();
    await page.locator('#passages').getByText('Play', { exact: true }).click();
    await page.getByRole('heading', { name: /pick a season/i }).waitFor();
    assert.ok((await text()).includes(String(year)), `PickSeason lists ${year}`);

    // Pick the season -> DraftPosition shows the pick slot.
    await page.locator('#passages').getByText(`${year} season`).click();
    await page.getByRole('heading', { name: new RegExp(`${year} draft`, 'i') }).waitFor();
    assert.match(await text(), /You have the (1st|2nd|3rd|[4-9]th|1[0-2]th) pick/);

    // Starting the draft builds the Game outside story state and reaches Draft.
    await page.locator('#passages').getByText('Start the draft').click();
    await page.getByRole('heading', { name: 'Draft', exact: true }).waitFor();
    const game = await page.evaluate(() => ({
      season: SugarCube.setup.game.season.year,
      user: SugarCube.setup.game.userTeam,
      stateYear: SugarCube.State.variables.year,
      inState: 'game' in SugarCube.State.variables
    }));
    assert.equal(game.season, year);
    assert.equal(game.stateYear, year);
    assert.equal(game.inState, false);

    // Draft screen: bonus bar, no leaks, ADP ordering, filter, ten picks.
    const draft = page.locator('#bk-draft');
    await draft.locator('.bk-draft-btn').first().waitFor();
    const bonus = () => draft.locator('.bk-bonus-label').innerText();
    assert.match(await bonus(), /^Speed bonus: \+500 \(best pick only\) \u2014 clock starts in (20|19)s$/);
    await page.waitForTimeout(1100);
    assert.match(await bonus(), /^Speed bonus: \+500 .*clock starts in (19|18)s$/, 'no drain during the 20s look');
    // Jump past the look period instead of waiting 21 real seconds.
    await page.evaluate(() => { SugarCube.setup.game.pickOpenedAt -= 21000; });
    await page.waitForTimeout(250);
    const later = Number((await bonus()).match(/\+(\d+)/)[1]);
    assert.ok(later < 500 && later > 450, `bonus drains after the look period, got ${later}`);
    assert.ok(!(await bonus()).includes('clock starts'), 'countdown gone once draining');

    const checkList = async (onlyPos) => {
      const rows = await draft.locator('.bk-table tr').evaluateAll((trs) =>
        trs.map((tr) => [...tr.children].map((td) => td.textContent)));
      assert.ok(rows.length > 0, 'list has rows');
      let seenDash = false, prev = -Infinity;
      for (const r of rows) {
        assert.equal(r.length, 5);
        if (onlyPos) assert.equal(r[2], onlyPos);
        if (r[0] === '—') { seenDash = true; continue; }
        assert.ok(!seenDash, 'rows without ADP come last');
        assert.match(r[0], /^\d+\.\d$/);
        assert.ok(Number(r[0]) >= prev, 'ADP non-decreasing');
        prev = Number(r[0]);
      }
    };
    const noLeak = async () => {
      const t = await draft.innerText();
      assert.doesNotMatch(t, /\bpts\b|points/i, 'no points shown during the draft');
    };
    assert.match(await draft.innerText(), /Round 1 of 10 · Pick \d+ overall/);
    assert.match(await draft.innerText(), /Picks since your last turn/i);

    let t0 = 0;
    for (let n = 1; n <= 10; n++) {
      await checkList();
      await noLeak();
      if (n === 2) {
        const opened = await page.evaluate(() => SugarCube.setup.game.pickOpenedAt);
        await draft.locator('.bk-filter', { hasText: 'WR' }).click();
        await checkList('WR');
        assert.equal(await page.evaluate(() => SugarCube.setup.game.pickOpenedAt), opened, 'filter keeps timer');
        await draft.locator('.bk-filter', { hasText: 'All' }).click();
      }
      if (n === 10) t0 = Date.now();
      await draft.locator('.bk-draft-btn').first().click();
      if (n < 10) {
        await page.waitForFunction((k) => SugarCube.setup.game.rosters[SugarCube.setup.game.userTeam].length === k, n);
        assert.ok(Number((await bonus()).match(/\+(\d+)/)[1]) >= 490, 'timer reset for next pick');
      }
    }
    // Grading moves on to Results; the whole step is fast.
    const results = page.locator('#bk-results');
    await results.locator('.bk-pick-row').first().waitFor();
    const elapsed = Date.now() - t0;
    assert.ok(elapsed < 3000, `Draft click to Results took ${elapsed} ms`);
    assert.equal(await page.evaluate(() => SugarCube.setup.game.rosters[SugarCube.setup.game.userTeam].length), 10);
    const rt = await results.innerText();
    assert.ok(rt.includes('BALL KNOWLEDGE SCORE'), 'score label');
    assert.ok(rt.includes('TEAM WEEKLY AVG'), 'average label');
    assert.equal(await results.locator('.bk-pick-row').count(), 10);
    assert.match(await results.locator('.bk-pick-row .you').first().innerText(), /\([A-Z]{2,3}, [A-Z]{2,3}\)/, 'results show pos and team');
    const pts = await results.locator('.bk-pick-row .pts').allInnerTexts();
    const sum = pts.reduce((a, t) => a + Number(t.replace(/,/g, '')), 0);
    const shown = Number((await results.locator('.bk-stat-value').first().innerText()).replace(/,/g, ''));
    assert.equal(shown, sum, 'score equals the sum of pick points');
    // A season in progress shows only the weeks played so far.
    const lastWeek = await page.evaluate(() => SugarCube.setup.game.season.lastWeek);
    assert.equal(await results.locator('.bk-grid tr').first().locator('th.wk').count(), lastWeek);
    if (lastWeek < 17) assert.match(rt, new RegExp(`through Week ${lastWeek}`));
    assert.ok(await results.locator('.bk-grid td.starter').count() > 0, 'starters highlighted');
    assert.match(rt, /Rd 1\s.*You: .*\([+\-−]\d+\).*Best: /);
    assert.match(rt, /NEW HIGH SCORE/);
    assert.ok(await results.locator('.bk-grid tr.bk-total').count() === 1, 'team total row');
    // Re-rendering the same finished game does not submit again.
    const again = await page.evaluate(() => {
      const S = SugarCube.setup;
      const before = S.scores.best(S.game.season.year, S.game.season.lastWeek);
      const r = BK.ui.renderResults(document.getElementById('bk-results'), S.game, S.scores);
      return { before, after: S.scores.best(S.game.season.year, S.game.season.lastWeek), isNew: r.isNew };
    });
    assert.equal(again.after, again.before);
    assert.equal(again.isNew, true, 'cached result keeps the NEW HIGH SCORE flag');

    // In-progress season: label and week grid follow lastWeek (stub store, real scores untouched).
    const partial = await page.evaluate(() => {
      const g = SugarCube.setup.game;
      const season = Object.assign({}, g.season, { lastWeek: 14 });
      BK.grading.indexSeason(season);
      const copy = Object.assign({}, g, { season, result: null });
      const box = document.createElement('div');
      BK.ui.renderResults(box, copy, { submit: () => ({ isNew: false, previous: null }) });
      return {
        text: box.innerText || box.textContent,
        cols: box.querySelectorAll('.bk-grid tr:first-child th.wk').length
      };
    });
    assert.match(partial.text, /through Week 14/);
    assert.equal(partial.cols, 14);
    if (lastWeek === 17) assert.ok(!/through Week/.test(rt), 'finished season has no through-week label');

    // Title shows the high score; a persisted score survives a reload.
    await page.locator('#passages').getByText('Pick Another Season').waitFor();
    await page.evaluate(() => SugarCube.Engine.play('Title'));
    await page.locator('#passages p.best').waitFor();
    assert.match(await text(), new RegExp(shown.toLocaleString('en-US')));

    // Play Again goes to DraftPosition for the same season.
    await page.evaluate(() => SugarCube.Engine.play('Results'));
    await page.locator('#bk-results .bk-pick-row').first().waitFor();
    await page.locator('#passages').getByText('Play Again').click();
    await page.getByRole('heading', { name: new RegExp(`${year} draft`, 'i') }).waitFor();

    // After a reload setup.game is gone: Draft, Grading and Results send the player to Title.
    for (const name of ['Draft', 'Grading', 'Results']) {
      await page.evaluate((n) => { SugarCube.setup.game = null; SugarCube.Engine.play(n); }, name);
      await page.locator('#passages p.best').waitFor();
      assert.equal((await page.locator('#passages h1').innerText()).toUpperCase(), 'BALL KNOWLEDGE');
    }

    await page.reload();
    await page.locator('#passages h1').waitFor();
    await page.evaluate(() => SugarCube.Engine.play('Title'));
    await page.locator('#passages p.best').waitFor();
    assert.match(await text(), new RegExp(shown.toLocaleString('en-US')));

    // Seen-how-to persists across reloads: Play goes straight to PickSeason.
    await page.locator('#passages').getByText('Play', { exact: true }).click();
    await page.getByRole('heading', { name: /pick a season/i }).waitFor();
    assert.match(await text(), new RegExp(`best: ${shown.toLocaleString('en-US')}`));

    assert.deepEqual(errors, []);
    console.log(`smoke ok (${path.basename(abs)}, season ${year})`);
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error('smoke FAILED:', e.message);
  process.exit(1);
});
