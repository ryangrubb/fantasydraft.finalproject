(function (root) {
  var BK = root.BK = root.BK || {};

  function lineup() { return BK.lineup; }

  function indexSeason(season) {
    var map = {};
    season.players.forEach(function (p) { map[p.id] = p; });
    Object.defineProperty(season, 'byId', {
      value: map, enumerable: false, writable: true, configurable: true
    });
    return season;
  }

  function lookup(season, id) {
    if (!season.byId) indexSeason(season);
    var p = season.byId[id];
    if (!p) throw new Error('Unknown player id: ' + id);
    return p;
  }

  // Season totals are sums of floats; strip accumulation drift so genuine ties compare equal.
  function clean(v) { return Math.round(v * 1e6) / 1e6; }

  function addedValue(roster, candidate, season) {
    var L = lineup();
    return clean(L.seasonTotal(roster.concat([candidate]), season, true) -
                 L.seasonTotal(roster, season, true));
  }

  // Bonus timing: a free look period, then the bonus drains to 0.
  var LOOK_SECONDS = 20;
  var DRAIN_SECONDS = 30;

  // Full bonus during the look period; then shrinks evenly to 0.
  function bonusFraction(seconds) {
    return Math.max(0, Math.min(1, 1 - (seconds - LOOK_SECONDS) / DRAIN_SECONDS));
  }

  function speedBonus(seconds, isBest) {
    return isBest ? 500 * bonusFraction(seconds) : 0;
  }

  function adpOf(p) { return p.adp == null ? Infinity : p.adp; }

  function gradePick(snap, season) {
    var L = lineup();
    var roster = snap.rosterIds.map(function (id) { return lookup(season, id); });
    var baseTotal = L.seasonTotal(roster, season, true);
    var valueOf = function (p) {
      return clean(L.seasonTotal(roster.concat([p]), season, true) - baseTotal);
    };

    var pickedValue = valueOf(lookup(season, snap.pickedId));

    var bestId = null, bestValue = -Infinity, bestAdp = Infinity;
    snap.availableIds.forEach(function (id) {
      var p = lookup(season, id);
      var v = valueOf(p);
      var adp = adpOf(p);
      if (v > bestValue || (v === bestValue && adp < bestAdp)) {
        bestId = id; bestValue = v; bestAdp = adp;
      }
    });

    var isBest = pickedValue >= bestValue;
    if (isBest) { bestId = snap.pickedId; bestValue = pickedValue; }

    var accuracy = bestValue <= 0 ? 1 : Math.min(1, Math.max(0, pickedValue / bestValue));
    var bonus = speedBonus(snap.seconds, isBest);
    return {
      round: snap.round,
      pickedId: snap.pickedId,
      pickedValue: pickedValue,
      bestId: bestId,
      bestValue: bestValue,
      isBest: isBest,
      accuracy: accuracy,
      bonus: bonus,
      points: Math.round(1000 * accuracy + bonus),
      seconds: snap.seconds
    };
  }

  function gradeDraft(snaps, season) {
    var picks = snaps.map(function (s) { return gradePick(s, season); });
    var score = picks.reduce(function (a, g) { return a + g.points; }, 0);
    return { picks: picks, score: score };
  }

  function teamAverage(roster, season) {
    if (!(season.lastWeek > 0)) return { avg: 0, weeks: [] };
    var weeks = lineup().weeklyBreakdown(roster, season);
    var sum = weeks.reduce(function (a, w) { return a + w.total; }, 0);
    return { avg: Math.round(sum / season.lastWeek * 10) / 10, weeks: weeks };
  }

  BK.grading = {
    indexSeason: indexSeason,
    addedValue: addedValue,
    speedBonus: speedBonus,
    bonusFraction: bonusFraction,
    LOOK_SECONDS: LOOK_SECONDS,
    DRAIN_SECONDS: DRAIN_SECONDS,
    gradePick: gradePick,
    gradeDraft: gradeDraft,
    teamAverage: teamAverage
  };
})(typeof window !== 'undefined' ? window : globalThis);
