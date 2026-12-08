const test = require('node:test');
const assert = require('node:assert/strict');
require('../../src/engine/10-lineup.js');
require('../../src/engine/20-grading.js');
require('../../src/engine/30-draft.js');
const D = globalThis.BK.draft;
const { snakeOrder, ordinal, mulberry32, buildBoard, cpuChoose, newGame, advanceToUser, userPick, isDone, availableList } = D;

const POS = ['QB', 'RB', 'WR', 'TE'];
function pl(id, pos, adp, name) {
  return { id, name: name || id, pos, team: 'XX', adp, bye: null, wk: new Array(17).fill(10) };
}
function mkSeason(extra) {
  const players = [pl('top1', 'RB', 1.7), pl('top2', 'WR', 4.5), pl('top3', 'RB', 4.7)];
  for (let i = 0; i < 150; i++) players.push(pl('p' + i, POS[i % 4], 6 + i));
  return { year: 2099, weeks: 17, lastWeek: 17, repl: { QB: 14, RB: 7, WR: 8, TE: 5 }, players: players.concat(extra || []) };
}

test('snake order', () => {
  const o = snakeOrder(12, 10);
  assert.equal(o.length, 120);
  assert.deepEqual(o.slice(0, 3), [0, 1, 2]);
  assert.deepEqual(o.slice(11, 14), [11, 11, 10]);
});

test('ordinal', () => assert.deepEqual([1, 2, 3, 4, 11, 12, 13, 21, 22].map(ordinal),
  ['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd']));

test('board wobble stays within +-15% and nulls use 200', () => {
  const players = [pl('a', 'RB', 10), pl('b', 'WR', null), pl('c', 'QB', 100)];
  for (let s = 0; s < 200; s++) {
    const b = buildBoard(players, mulberry32(s));
    assert.ok(b.a >= 8.5 && b.a <= 11.5);
    assert.ok(b.b >= 170 && b.b <= 230);
    assert.ok(b.c >= 85 && b.c <= 115);
  }
});

test('top-3 ADP players are all gone by the user\'s pick 6 across 200 seeds', () => {
  const players = [pl('top1', 'RB', 1.7), pl('top2', 'WR', 4.5), pl('top3', 'RB', 4.7), pl('next', 'WR', 7.5)];
  for (let i = 0; i < 150; i++) players.push(pl('p' + i, POS[i % 4], 9 + i));
  const season = { year: 2099, weeks: 17, lastWeek: 17, repl: { QB: 14, RB: 7, WR: 8, TE: 5 }, players };
  for (let s = 0; s < 200; s++) {
    const g = newGame(season, 5, mulberry32(s));
    advanceToUser(g);
    assert.equal(g.pickIndex, 5);
    ['top1', 'top2', 'top3'].forEach((id) => assert.ok(!g.available.includes(id), id + ' left at seed ' + s));
    assert.ok(g.sinceLastTurn.slice(0, 4).some((x) => x.id === 'top1'), 'top1 not in picks 1-4 at seed ' + s);
  }
});

test('cpu skips 2nd QB before round 8 and 3rd QB ever', () => {
  const season = mkSeason([pl('q1', 'QB', 0.1), pl('q2', 'QB', 0.2), pl('q3', 'QB', 0.3), pl('r1', 'RB', 50)]);
  const byId = {}; season.players.forEach((p) => { byId[p.id] = p; });
  const board = {}; season.players.forEach((p) => { board[p.id] = p.adp; });
  const ids = season.players.map((p) => p.id);
  assert.equal(cpuChoose(ids, [], 1, board, byId), 'q1');
  assert.notEqual(byId[cpuChoose(ids.filter((i) => i !== 'q1'), [byId.q1], 7, board, byId)].pos, 'QB');
  assert.equal(cpuChoose(ids.filter((i) => i !== 'q1'), [byId.q1], 8, board, byId), 'q2');
  assert.notEqual(byId[cpuChoose(ids.filter((i) => i !== 'q1' && i !== 'q2'), [byId.q1, byId.q2], 10, board, byId)].pos, 'QB');
});

test('cpu applies the same limit to TE', () => {
  const season = mkSeason([pl('t1', 'TE', 0.5), pl('t2', 'TE', 0.6)]);
  const byId = {}; season.players.forEach((p) => { byId[p.id] = p; });
  const board = {}; season.players.forEach((p) => { board[p.id] = p.adp; });
  const ids = season.players.map((p) => p.id);
  assert.notEqual(byId[cpuChoose(ids.filter((i) => i !== 't1'), [byId.t1], 7, board, byId)].pos, 'TE');
  assert.equal(cpuChoose(ids.filter((i) => i !== 't1'), [byId.t1], 8, board, byId), 't2');
});

test('pool at user pick varies across seeds', () => {
  const at = (seed) => {
    const g = newGame(mkSeason(), 3, mulberry32(seed));
    advanceToUser(g);
    for (let r = 0; r < 3; r++) userPick(g, g.available[0], 5);
    return g.available.slice().sort().join(',');
  };
  assert.equal(at(1), at(1));
  assert.notEqual(at(1), at(2));
});

test('user at position 12 picks twice in a row with empty sinceLastTurn', () => {
  const g = newGame(mkSeason(), 11, mulberry32(7));
  advanceToUser(g);
  assert.equal(g.pickIndex, 11);
  assert.equal(g.sinceLastTurn.length, 11);
  userPick(g, g.available[0], 5);
  assert.equal(g.pickIndex, 12);
  assert.equal(g.order[g.pickIndex], 11);
  assert.deepEqual(g.sinceLastTurn, []);
});

test('user at position 1 gets the first pick immediately', () => {
  const g = newGame(mkSeason(), 0, mulberry32(7));
  advanceToUser(g);
  assert.equal(g.pickIndex, 0);
  assert.deepEqual(g.sinceLastTurn, []);
  assert.equal(g.snaps.length, 0);
});

test('snapshot availableIds include all positions regardless of UI filter and are pre-pick', () => {
  const g = newGame(mkSeason(), 0, mulberry32(7));
  advanceToUser(g);
  const before = g.available.slice();
  const rosterBefore = g.rosters[0].slice();
  availableList(g, 'QB');
  userPick(g, 'top1', 12);
  const s = g.snaps[0];
  assert.deepEqual(s, { round: 1, rosterIds: rosterBefore, availableIds: before, pickedId: 'top1', seconds: 12 });
  assert.ok(s.availableIds.includes('top1'));
  assert.deepEqual(new Set(s.availableIds.map((id) => g.season.byId[id].pos)), new Set(POS));
  assert.equal(g.snaps.length, 1);
  userPick(g, g.available[0], 3);
  assert.equal(g.snaps[1].round, 2);
  assert.deepEqual(g.snaps[1].rosterIds, ['top1']);
});

test('snapshots feed grading', () => {
  const g = newGame(mkSeason(), 4, mulberry32(3));
  advanceToUser(g);
  userPick(g, g.available[0], 10);
  const r = globalThis.BK.grading.gradePick(g.snaps[0], g.season);
  assert.ok(r);
});

test('draft ends after the user\'s 10th pick', () => {
  for (const team of [0, 5, 11]) {
    const g = newGame(mkSeason(), team, mulberry32(9));
    advanceToUser(g);
    let n = 0;
    while (!isDone(g)) { userPick(g, g.available[0], 5); n++; assert.ok(n <= 10); }
    assert.equal(n, 10);
    assert.equal(g.snaps.length, 10);
    assert.equal(g.rosters[team].length, 10);
    assert.throws(() => userPick(g, g.available[0], 5));
  }
});

test('availableList sorts by ADP, nulls last alphabetical', () => {
  const season = mkSeason([pl('z', 'WR', null, 'Zed'), pl('a', 'QB', null, 'Abe')]);
  const g = newGame(season, 0, mulberry32(1));
  const all = availableList(g, 'ALL');
  assert.deepEqual(all.slice(-2).map((p) => p.name), ['Abe', 'Zed']);
  assert.equal(all[0].id, 'top1');
  for (let i = 1; i < all.length - 2; i++) assert.ok(all[i - 1].adp <= all[i].adp);
  assert.ok(availableList(g, 'QB').every((p) => p.pos === 'QB'));
  assert.equal(availableList(g, 'QB').slice(-1)[0].name, 'Abe');
});
