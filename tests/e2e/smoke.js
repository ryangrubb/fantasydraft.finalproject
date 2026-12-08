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
    for (const needle of ['+500', '30 seconds', '15,000', '1 QB', '3 bench']) {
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
    assert.equal(await bonus(), 'Speed bonus: +500 (best pick only)');
    await page.waitForTimeout(1100);
    const later = Number((await bonus()).match(/\+(\d+)/)[1]);
    assert.ok(later < 500 && later > 400, `bonus decays after 1s, got ${later}`);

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
      await draft.locator('.bk-draft-btn').first().click();
      if (n < 10) {
        await page.waitForFunction((k) => SugarCube.setup.game.rosters[SugarCube.setup.game.userTeam].length === k, n);
        assert.ok(Number((await bonus()).match(/\+(\d+)/)[1]) >= 490, 'timer reset for next pick');
      }
    }
    await page.getByRole('heading', { name: 'Grading' }).waitFor();
    assert.equal(await page.evaluate(() => SugarCube.setup.game.rosters[SugarCube.setup.game.userTeam].length), 10);

    // After a reload setup.game is gone: Draft sends the player to Title.
    await page.evaluate(() => { SugarCube.setup.game = null; SugarCube.Engine.play('Draft'); });
    await page.locator('#passages p.best').waitFor();
    assert.equal((await page.locator('#passages h1').innerText()).toUpperCase(), 'BALL KNOWLEDGE');

    // memorize/recall round-trip the plain object the score store writes.
    const round = await page.evaluate((y) => {
      const S = SugarCube.setup;
      S.scores.submit(y, S.currentWeeks[y], 1234);
      return { best: S.scores.best(y, S.currentWeeks[y]), overall: S.scores.overall(S.currentWeeks) };
    }, year);
    assert.equal(round.best, 1234);
    assert.deepEqual(round.overall, { score: 1234, year });
    await page.reload();
    await page.locator('#passages h1').waitFor();
    await page.evaluate(() => SugarCube.Engine.play('Title'));
    await page.locator('#passages p.best').waitFor();
    assert.match(await text(), /1,234/);

    // Seen-how-to persists across reloads: Play goes straight to PickSeason.
    await page.locator('#passages').getByText('Play', { exact: true }).click();
    await page.getByRole('heading', { name: /pick a season/i }).waitFor();
    assert.match(await text(), /best: 1,234/);

    assert.deepEqual(errors, []);
    console.log(`smoke ok (${path.basename(abs)}, season ${year})`);
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error('smoke FAILED:', e.message);
  process.exit(1);
});
