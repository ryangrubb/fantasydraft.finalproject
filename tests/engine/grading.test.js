const test = require('node:test');
const assert = require('node:assert/strict');
require('../../src/engine/10-lineup.js');
require('../../src/engine/20-grading.js');
const G = globalThis.BK.grading;
const { speedBonus, gradePick, gradeDraft, teamAverage, indexSeason, addedValue } = G;

const flat = (v, n = 17) => new Array(n).fill(v);
const pl = (id, pos, v, adp) => ({ id, name: id, pos, team: 'XX', adp: adp === undefined ? 50 : adp, bye: null, wk: Array.isArray(v) ? v : flat(v) });
const mk = (players, o) => indexSeason(Object.assign({
  year: 2099, weeks: 17, lastWeek: 17, repl: { QB: 14, RB: 7, WR: 8, TE: 5 }, players
}, o));
const snap = (o) => Object.assign({ round: 1, rosterIds: [], availableIds: [], pickedId: null, seconds: 50 }, o);

test('speed bonus only for best pick', () => {
  assert.equal(speedBonus(0, true), 500);
  assert.equal(speedBonus(20, true), 500);   // 20-second look period: no drain yet
  assert.equal(speedBonus(35, true), 250);   // halfway through the 30-second drain
  assert.equal(speedBonus(50, true), 0);
  assert.equal(speedBonus(65, true), 0);
  assert.equal(speedBonus(0, false), 0);
});

test('indexSeason is non-enumerable and safe to call twice', () => {
  const s = mk([pl('a', 'QB', 20)]);
  assert.equal(indexSeason(s), s);
  assert.equal(s.byId.a.id, 'a');
  assert.ok(!Object.keys(s).includes('byId'));
  assert.equal(Object.keys(JSON.parse(JSON.stringify(s))).includes('byId'), false);
});

test('perfect instant = 1500, perfect slow = 1000, 85% instant = 850 (+0 bonus)', () => {
  const s = mk([pl('best', 'RB', 17), pl('ok', 'RB', 15.45)]);
  // best adds (17-7)*17 = 170; ok adds (15.45-7)*17 = 143.65 -> 0.845
  let g = gradePick(snap({ availableIds: ['best', 'ok'], pickedId: 'best', seconds: 0 }), s);
  assert.equal(g.points, 1500);
  g = gradePick(snap({ availableIds: ['best', 'ok'], pickedId: 'best', seconds: 50 }), s);
  assert.equal(g.points, 1000);
  const s2 = mk([pl('best', 'RB', 17), pl('ok', 'RB', 15.5)]);
  g = gradePick(snap({ availableIds: ['best', 'ok'], pickedId: 'ok', seconds: 0 }), s2);
  assert.equal(g.isBest, false);
  assert.equal(g.bonus, 0);
  assert.equal(g.points, 850);
});

test('4th RB worth less than a needed WR (roster-aware)', () => {
  const s = mk([pl('r1', 'RB', 20), pl('r2', 'RB', 20), pl('r3', 'RB', 20), pl('r4', 'RB', 16), pl('w1', 'WR', 12)]);
  const g = gradePick(snap({ rosterIds: ['r1', 'r2', 'r3'], availableIds: ['r4', 'w1'], pickedId: 'r4', seconds: 1 }), s);
  assert.equal(g.bestId, 'w1');
  assert.equal(g.bonus, 0);
  assert.ok(g.points < 1000);
});

test('round 1 favours RB over higher-scoring QB (positional scarcity)', () => {
  const s = mk([pl('qb', 'QB', 22), pl('rb', 'RB', 18)]);
  const g = gradePick(snap({ availableIds: ['qb', 'rb'], pickedId: 'qb', seconds: 5 }), s);
  assert.equal(g.bestId, 'rb');
  assert.equal(g.isBest, false);
  assert.ok(g.accuracy < 1);
});

test('best is chosen from all available, not a filtered subset', () => {
  const s = mk([pl('qb', 'QB', 22), pl('wr', 'WR', 25)]);
  const g = gradePick(snap({ availableIds: ['qb', 'wr'], pickedId: 'qb' }), s);
  assert.equal(g.bestId, 'wr');
});

test('bestValue 0 => accuracy 1; tie counts as best and gets bonus', () => {
  const s = mk([pl('a', 'QB', 5), pl('b', 'RB', 3)]);
  const g = gradePick(snap({ availableIds: ['a', 'b'], pickedId: 'b', seconds: 0 }), s);
  assert.equal(g.bestValue, 0);
  assert.equal(g.accuracy, 1);
  assert.equal(g.isBest, true);
  assert.equal(g.points, 1500);
  const s2 = mk([pl('x', 'RB', 17), pl('y', 'RB', 17)]);
  const g2 = gradePick(snap({ availableIds: ['x', 'y'], pickedId: 'y', seconds: 0 }), s2);
  assert.equal(g2.isBest, true);
  assert.equal(g2.bestId, 'y');
  assert.equal(g2.points, 1500);
});

test('tie for best when not picked goes to lowest ADP', () => {
  const s = mk([pl('x', 'RB', 17, 30), pl('y', 'RB', 17, 10), pl('z', 'RB', 17, null), pl('p', 'WR', 9)]);
  const g = gradePick(snap({ availableIds: ['x', 'z', 'y', 'p'], pickedId: 'p' }), s);
  assert.equal(g.bestId, 'y');
  const g2 = gradePick(snap({ availableIds: ['z', 'x', 'p'], pickedId: 'p' }), s);
  assert.equal(g2.bestId, 'x');
});

test('accuracy clamped at 0', () => {
  const s = mk([pl('good', 'RB', 17), pl('dud', 'RB', 2)]);
  const g = gradePick(snap({ availableIds: ['good', 'dud'], pickedId: 'dud', seconds: 0 }), s);
  assert.equal(g.pickedValue, 0);
  assert.equal(g.points, 0);
});

test('addedValue matches seasonTotal difference', () => {
  const s = mk([pl('rb', 'RB', 17)]);
  assert.equal(addedValue([], s.byId.rb, s), (17 - 7) * 17);
});

test('gradeDraft sums points', () => {
  const s = mk([pl('a', 'RB', 17), pl('b', 'WR', 17)]);
  const d = gradeDraft([
    snap({ round: 1, availableIds: ['a', 'b'], pickedId: 'a', seconds: 50 }),
    snap({ round: 2, rosterIds: ['a'], availableIds: ['b'], pickedId: 'b', seconds: 50 })
  ], s);
  assert.equal(d.picks.length, 2);
  assert.equal(d.score, d.picks[0].points + d.picks[1].points);
});

test('teamAverage divides by lastWeek and uses no replacement', () => {
  const s = mk([pl('q', 'QB', [10, 20].concat(flat(0, 15)))], { lastWeek: 2 });
  const t = teamAverage([s.byId.q], s);
  assert.equal(t.avg, 15);
  assert.equal(t.weeks.length, 2);
  const e = teamAverage([], s);
  assert.equal(e.avg, 0);
});

test('teamAverage rounds to 1 decimal', () => {
  const s = mk([pl('q', 'QB', [10, 10, 10].concat(flat(0, 14)))], { lastWeek: 3 });
  const s2 = mk([pl('q', 'QB', [10, 10, 11].concat(flat(0, 14)))], { lastWeek: 3 });
  assert.equal(teamAverage([s.byId.q], s).avg, 10);
  assert.equal(teamAverage([s2.byId.q], s2).avg, 10.3);
});

test('timing: 10 snapshots x 140 available over 17 weeks < 200ms', () => {
  const players = [];
  for (let i = 0; i < 140; i++) players.push(pl('p' + i, ['QB', 'RB', 'WR', 'TE'][i % 4], flat(5 + (i % 17)), i));
  const s = mk(players);
  const ids = players.map((p) => p.id);
  const snaps = [];
  for (let r = 0; r < 10; r++) snaps.push(snap({ round: r + 1, rosterIds: ids.slice(0, r), availableIds: ids.slice(10), pickedId: ids[r + 10] }));
  const t0 = process.hrtime.bigint();
  gradeDraft(snaps, s);
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  assert.ok(ms < 200, 'took ' + ms + 'ms');
});

test('genuine ties survive float drift: same weekly scores in different order', () => {
  // found by search: with raw float compare, picking 'a' was wrongly not best
  const a = [4.1, 9.7, 21.9, 18.7, 18.3, 19.2, 22.5, 5.3, 18.5, 21.3, 24.2, 7.2, 13.2, 9.9, 17.4, 7.1, 22];
  const b = [13.2, 18.7, 21.9, 22, 7.2, 5.3, 21.3, 18.5, 18.3, 9.7, 24.2, 4.1, 19.2, 17.4, 7.1, 22.5, 9.9];
  const s = mk([pl('a', 'WR', a), pl('b', 'WR', b), pl('c', 'RB', 1)]);
  for (const id of ['a', 'b']) {
    const g = gradePick(snap({ availableIds: ['a', 'b', 'c'], pickedId: id, seconds: 0 }), s);
    assert.equal(g.isBest, true, id);
    assert.equal(g.points, 1500, id);
  }
  // tie-break among unpicked tied players uses lowest ADP regardless of drift
  const s2 = mk([pl('a', 'WR', a, 40), pl('b', 'WR', b, 20), pl('c', 'RB', 1)]);
  assert.equal(gradePick(snap({ availableIds: ['a', 'b', 'c'], pickedId: 'c' }), s2).bestId, 'b');
});

test('teamAverage with lastWeek 0 is 0, not NaN', () => {
  const s = mk([pl('q', 'QB', 10)], { lastWeek: 0 });
  assert.deepEqual(teamAverage([s.byId.q], s), { avg: 0, weeks: [] });
});
