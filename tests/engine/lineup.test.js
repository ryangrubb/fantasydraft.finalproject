const test = require('node:test');
const assert = require('node:assert/strict');
require('../../src/engine/10-lineup.js');
const { bestLineup, seasonTotal, weeklyBreakdown, weekEntries } = globalThis.BK.lineup;

const e = (pos) => (id, pts) => ({ id, pos, pts });
const q = e('QB'), r = e('RB'), w = e('WR'), t = e('TE');
const seasonOf = (o) => Object.assign({
  year: 2099, weeks: 17, lastWeek: 17, repl: { QB: 14, RB: 7, WR: 8, TE: 5 }, players: []
}, o);
const P = (pos, wk) => ({ id: pos + wk.join(','), pos, wk: wk.concat(new Array(17).fill(0)).slice(0, 17) });

test('greedy lineup fills FLEX with best leftover', () => {
  const es = [q('A',20), r('B',15), r('C',12), r('D',11), w('E',14), w('F',9), w('G',10.5), t('H',8)];
  const L = bestLineup(es);
  assert.equal(L.total, 20+15+12+14+10.5+8+11);
  assert.deepEqual(L.starters, ['A','B','C','E','G','H','D']);
});
test('empty slots score 0', () => assert.equal(bestLineup([q('A',20)]).total, 20));
test('replacement fills empty starters and FLEX', () => {
  assert.equal(seasonTotal([], seasonOf({lastWeek: 1}), true), 14 + 7*2 + 8*2 + 5 + 8);
});
test('player below replacement adds nothing', () => {
  const s = seasonOf({lastWeek: 1}); const weakRB = P('RB', [3]);
  assert.equal(seasonTotal([weakRB], s, true), seasonTotal([], s, true));
});
test('in-progress season ignores weeks after lastWeek', () => {
  const s = seasonOf({lastWeek: 2}); const p = P('QB', [10, 20, 5, 5]);
  assert.equal(seasonTotal([p], s, false), 30);
  assert.equal(weeklyBreakdown([p], s).length, 2);
});
test('weekEntries uses 1-based week and adds replacement pad only when asked', () => {
  const s = seasonOf(); const p = P('WR', [0, 9]);
  const no = weekEntries([p], s, 2, false);
  assert.deepEqual(no, [{ id: p.id, pos: 'WR', pts: 9 }]);
  assert.equal(weekEntries([p], s, 2, true).length, 1 + 1 + 3 + 3 + 2);
});
test('weeklyBreakdown reports starter ids per week', () => {
  const p = P('QB', [10]);
  const b = weeklyBreakdown([p], seasonOf({lastWeek: 1}));
  assert.equal(b[0].week, 1); assert.equal(b[0].total, 10);
  assert.deepEqual(b[0].starters, [p.id]);
});
