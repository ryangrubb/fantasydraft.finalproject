(function (root) {
  var BK = root.BK = root.BK || {};

  var REPL_PAD = { QB: 1, RB: 3, WR: 3, TE: 2 };
  var POSITIONS = ['QB', 'RB', 'WR', 'TE'];

  function byPtsDesc(a, b) { return b.pts - a.pts; }

  // Greedy: best QB, 2 RB, 2 WR, TE, then FLEX = best remaining RB/WR/TE.
  function bestLineup(entries) {
    var pool = { QB: [], RB: [], WR: [], TE: [] };
    entries.forEach(function (e) { pool[e.pos].push(e); });
    POSITIONS.forEach(function (p) { pool[p].sort(byPtsDesc); });

    var slots = [
      pool.QB.shift(), pool.RB.shift(), pool.RB.shift(),
      pool.WR.shift(), pool.WR.shift(), pool.TE.shift()
    ];
    var flex = pool.RB.concat(pool.WR, pool.TE).sort(byPtsDesc)[0];
    slots.push(flex);

    var total = 0;
    var starters = slots.map(function (s) {
      if (!s) return null;
      total += s.pts;
      return s.id;
    });
    return { total: total, starters: starters };
  }

  function weekEntries(roster, season, week, withRepl) {
    var entries = roster.map(function (p) {
      return { id: p.id, pos: p.pos, pts: p.wk[week - 1] };
    });
    if (withRepl) {
      POSITIONS.forEach(function (pos) {
        for (var i = 0; i < REPL_PAD[pos]; i++) {
          entries.push({ id: null, pos: pos, pts: season.repl[pos] });
        }
      });
    }
    return entries;
  }

  function seasonTotal(roster, season, withRepl) {
    var sum = 0;
    for (var wk = 1; wk <= season.lastWeek; wk++) {
      sum += bestLineup(weekEntries(roster, season, wk, withRepl)).total;
    }
    return sum;
  }

  function weeklyBreakdown(roster, season) {
    var out = [];
    for (var wk = 1; wk <= season.lastWeek; wk++) {
      var L = bestLineup(weekEntries(roster, season, wk, false));
      out.push({
        week: wk,
        total: L.total,
        starters: L.starters.filter(function (id) { return id !== null; })
      });
    }
    return out;
  }

  BK.lineup = {
    REPL_PAD: REPL_PAD,
    bestLineup: bestLineup,
    weekEntries: weekEntries,
    seasonTotal: seasonTotal,
    weeklyBreakdown: weeklyBreakdown
  };
})(typeof window !== 'undefined' ? window : globalThis);
