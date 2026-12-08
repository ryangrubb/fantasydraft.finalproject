const test = require('node:test');
const assert = require('node:assert/strict');
require('../../src/engine/40-scores.js');
const S = globalThis.BK.scores;

function memStorage() {
  const m = {};
  return { m, get: (k) => (k in m ? m[k] : null), set: (k, v) => { m[k] = v; } };
}
const throwing = {
  get() { throw new Error('blocked'); },
  set() { throw new Error('blocked'); },
};

test('stores and returns the best per season', () => {
  const st = memStorage();
  const s = S.create(st);
  assert.equal(s.best(2024, 5), null);
  assert.deepEqual(s.submit(2024, 5, 80), { isNew: true, previous: null });
  assert.deepEqual(s.submit(2023, 18, 70), { isNew: true, previous: null });
  assert.equal(s.best(2024, 5), 80);
  assert.equal(s.best('2023', 18), 70);
  assert.deepEqual(Object.keys(st.m), ['bk-scores']);
});

test('a lower or equal score does not replace it', () => {
  const s = S.create(memStorage());
  s.submit(2024, 5, 80);
  assert.deepEqual(s.submit(2024, 5, 60), { isNew: false, previous: 80 });
  assert.deepEqual(s.submit(2024, 5, 80), { isNew: false, previous: 80 });
  assert.equal(s.best(2024, 5), 80);
  assert.deepEqual(s.submit(2024, 5, 90), { isNew: true, previous: 80 });
  assert.equal(s.best(2024, 5), 90);
});

test('best is ignored after dataWeek changes, and a new score replaces it', () => {
  const s = S.create(memStorage());
  s.submit(2024, 5, 80);
  assert.equal(s.best(2024, 6), null);
  assert.deepEqual(s.submit(2024, 6, 40), { isNew: true, previous: null });
  assert.equal(s.best(2024, 6), 40);
});

test('all and overall return only valid entries', () => {
  const s = S.create(memStorage());
  s.submit(2022, 18, 70);
  s.submit(2023, 18, 95);
  s.submit(2024, 5, 120);
  assert.deepEqual(s.all({ 2022: 18, 2023: 18, 2024: 6 }), { 2022: 70, 2023: 95 });
  assert.deepEqual(s.overall({ 2022: 18, 2023: 18, 2024: 6 }), { score: 95, year: 2023 });
  assert.deepEqual(s.overall({ 2022: 18, 2023: 18, 2024: 5 }), { score: 120, year: 2024 });
  assert.equal(s.overall({}), null);
  assert.equal(S.create(memStorage()).overall({ 2024: 5 }), null);
});

test('throwing storage is swallowed', () => {
  const s = S.create(throwing);
  assert.equal(s.best(2024, 5), null);
  assert.deepEqual(s.submit(2024, 5, 80), { isNew: true, previous: null });
  assert.deepEqual(s.all({ 2024: 5 }), {});
  assert.equal(s.overall({ 2024: 5 }), null);
});

test('garbage stored data is treated as empty', () => {
  for (const bad of ['junk', 5, [], { 2024: 'x' }, { 2024: { score: 'a', week: 5 } }]) {
    const st = memStorage();
    st.m['bk-scores'] = bad;
    const s = S.create(st);
    assert.equal(s.best(2024, 5), null);
    assert.deepEqual(s.submit(2024, 5, 10), { isNew: true, previous: null });
    assert.equal(s.best(2024, 5), 10);
  }
});
