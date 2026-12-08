(function (root) {
  var BK = root.BK = root.BK || {};

  var KEY = 'bk-scores';

  function isEntry(e) {
    return !!e && typeof e === 'object' && typeof e.score === 'number' && isFinite(e.score);
  }

  function create(storage) {
    // Returns the stored map { year: {score, week} }, or {} on any problem.
    function read() {
      try {
        var raw = storage.get(KEY);
        if (raw && typeof raw === 'object' && !Array.isArray(raw)) return raw;
      } catch (e) { /* storage blocked */ }
      return {};
    }

    function write(map) {
      try { storage.set(KEY, map); } catch (e) { /* dropped silently */ }
    }

    function validEntry(map, year, dataWeek) {
      var e = map[String(year)];
      return isEntry(e) && e.week === dataWeek ? e : null;
    }

    function best(year, dataWeek) {
      var e = validEntry(read(), year, dataWeek);
      return e ? e.score : null;
    }

    function submit(year, dataWeek, score) {
      var map = read();
      var e = validEntry(map, year, dataWeek);
      var previous = e ? e.score : null;
      if (previous !== null && score <= previous) return { isNew: false, previous: previous };
      var next = {};
      Object.keys(map).forEach(function (k) { next[k] = map[k]; });
      next[String(year)] = { score: score, week: dataWeek };
      write(next);
      return { isNew: true, previous: previous };
    }

    function all(currentWeeks) {
      var map = read();
      var out = {};
      Object.keys(currentWeeks || {}).forEach(function (y) {
        var e = validEntry(map, y, currentWeeks[y]);
        if (e) out[y] = e.score;
      });
      return out;
    }

    function overall(currentWeeks) {
      var scores = all(currentWeeks);
      var top = null;
      Object.keys(scores).forEach(function (y) {
        if (top === null || scores[y] > top.score) top = { score: scores[y], year: Number(y) };
      });
      return top;
    }

    return { best: best, submit: submit, all: all, overall: overall };
  }

  BK.scores = { create: create };
})(typeof window !== 'undefined' ? window : globalThis);
