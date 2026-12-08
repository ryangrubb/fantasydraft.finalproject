(function (root) {
  var BK = root.BK = root.BK || {};
  BK.ui = BK.ui || {};

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function fmt(n) { return Number(n).toLocaleString('en-US'); }
  function signed(v) {
    var r = Math.round(v);
    return (r < 0 ? '\u2212' : '+') + Math.abs(r);
  }

  // Grades the finished draft once per game; re-rendering reuses the stored result.
  function resultFor(game, scores) {
    if (!game.result) {
      var season = game.season;
      var roster = game.rosters[game.userTeam];
      var graded = BK.grading.gradeDraft(game.snaps, season);
      var team = BK.grading.teamAverage(roster.map(function (id) { return season.byId[id]; }), season);
      var sub = scores.submit(season.year, season.lastWeek, graded.score);
      game.result = {
        graded: graded, team: team,
        isNew: sub.isNew && graded.score > 0
      };
    }
    return game.result;
  }

  function stat(label, value, extra) {
    var d = el('div', 'bk-stat');
    d.appendChild(el('div', 'bk-stat-label', label));
    var v = el('div', 'bk-stat-value', value);
    d.appendChild(v);
    if (extra) d.appendChild(el('div', 'bk-stat-extra', extra));
    return d;
  }

  function who(p) { return p.name + ' (' + p.pos + ', ' + p.team + ')'; }

  function renderResults(container, game, scores) {
    if (!container) return;
    var res = resultFor(game, scores);
    var season = game.season;
    var byId = season.byId;
    container.textContent = '';

    var head = el('div', 'bk-headline');
    var scoreStat = stat('BALL KNOWLEDGE SCORE', fmt(res.graded.score));
    if (res.isNew) scoreStat.appendChild(el('div', 'bk-new-high', 'NEW HIGH SCORE'));
    head.appendChild(scoreStat);
    var inProgress = season.lastWeek < season.weeks;
    head.appendChild(stat('TEAM WEEKLY AVG', res.team.avg.toFixed(1) + ' pts',
      inProgress ? '(through Week ' + season.lastWeek + ')' : null));
    container.appendChild(head);

    container.appendChild(el('h3', null, 'Pick by pick'));
    var list = el('table', 'bk-picks');
    res.graded.picks.forEach(function (g) {
      var tr = el('tr', 'bk-pick-row');
      tr.appendChild(el('td', 'rd', 'Rd ' + g.round));
      tr.appendChild(el('td', 'you', 'You: ' + who(byId[g.pickedId]) + ' (' + signed(g.pickedValue) + ')'));
      tr.appendChild(el('td', 'best', 'Best: ' + who(byId[g.bestId]) + ' (' + signed(g.bestValue) + ')' + (g.isBest ? ' ✓' : '')));
      tr.appendChild(el('td', 'secs', Math.round(g.seconds) + 's'));
      tr.appendChild(el('td', 'pts', fmt(g.points)));
      list.appendChild(tr);
    });
    container.appendChild(list);

    container.appendChild(el('h3', null, 'Week by week'));
    var wrap = el('div', 'bk-grid-wrap');
    var grid = el('table', 'bk-grid');
    var hr = el('tr');
    hr.appendChild(el('th', null, 'Player'));
    for (var w = 1; w <= season.lastWeek; w++) hr.appendChild(el('th', 'wk', String(w)));
    grid.appendChild(hr);

    var startedIn = res.team.weeks.map(function (wk) {
      var m = {};
      wk.starters.forEach(function (id) { m[id] = true; });
      return m;
    });
    game.rosters[game.userTeam].forEach(function (id) {
      var p = byId[id];
      var tr = el('tr');
      tr.appendChild(el('td', 'who', who(p)));
      for (var wk = 1; wk <= season.lastWeek; wk++) {
        var v = p.wk[wk - 1];
        var bye = v === 0 && wk === p.bye;
        var td = el('td', startedIn[wk - 1][id] ? 'starter' : null, bye ? 'BYE' : v.toFixed(1));
        tr.appendChild(td);
      }
      grid.appendChild(tr);
    });
    var tot = el('tr', 'bk-total');
    tot.appendChild(el('td', 'who', 'Team total'));
    res.team.weeks.forEach(function (wk) { tot.appendChild(el('td', null, wk.total.toFixed(1))); });
    grid.appendChild(tot);
    wrap.appendChild(grid);
    container.appendChild(wrap);

    return { score: res.graded.score, avg: res.team.avg, isNew: res.isNew };
  }

  BK.ui.renderResults = renderResults;
})(typeof window !== 'undefined' ? window : globalThis);
