(function (root) {
  var BK = root.BK = root.BK || {};

  var ROSTER_SIZE = 10;

  function ordinal(n) {
    var m100 = n % 100;
    if (m100 >= 11 && m100 <= 13) return n + 'th';
    var s = { 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th';
    return n + s;
  }

  function snakeOrder(teams, rounds) {
    teams = teams == null ? 12 : teams;
    rounds = rounds == null ? 10 : rounds;
    var out = [];
    for (var r = 0; r < rounds; r++) {
      for (var i = 0; i < teams; i++) out.push(r % 2 === 0 ? i : teams - 1 - i);
    }
    return out;
  }

  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function buildBoard(players, rng) {
    var board = {};
    players.forEach(function (p) {
      board[p.id] = (p.adp == null ? 200 : p.adp) * (0.85 + 0.30 * rng());
    });
    return board;
  }

  function count(roster, pos) {
    var n = 0;
    for (var i = 0; i < roster.length; i++) if (roster[i].pos === pos) n++;
    return n;
  }

  // round is 1-based. No 2nd QB/TE before round 8; never more than 2 of either.
  function allowed(p, roster, round) {
    if (p.pos !== 'QB' && p.pos !== 'TE') return true;
    var have = count(roster, p.pos);
    if (have >= 2) return false;
    if (have >= 1 && round < 8) return false;
    return true;
  }

  function cpuChoose(availableIds, teamRoster, round, board, byId) {
    var best = null, bestVal = Infinity, fallback = null, fallbackVal = Infinity;
    for (var i = 0; i < availableIds.length; i++) {
      var id = availableIds[i], v = board[id];
      if (v < fallbackVal) { fallbackVal = v; fallback = id; }
      if (v < bestVal && allowed(byId[id], teamRoster, round)) { bestVal = v; best = id; }
    }
    return best != null ? best : fallback;
  }

  function newGame(season, userTeam, rng) {
    BK.grading.indexSeason(season);
    var teams = 12, rosters = [];
    for (var t = 0; t < teams; t++) rosters.push([]);
    return {
      season: season,
      board: buildBoard(season.players, rng),
      order: snakeOrder(teams, ROSTER_SIZE),
      pickIndex: 0,
      userTeam: userTeam,
      rosters: rosters,
      available: season.players.map(function (p) { return p.id; }),
      sinceLastTurn: [],
      snaps: [],
      pickOpenedAt: null
    };
  }

  function isDone(game) { return game.rosters[game.userTeam].length >= ROSTER_SIZE; }

  function applyPick(game, team, id) {
    var i = game.available.indexOf(id);
    if (i < 0) throw new Error('Player not available: ' + id);
    game.available.splice(i, 1);
    game.rosters[team].push(id);
    game.pickIndex++;
  }

  function rosterPlayers(game, team) {
    return game.rosters[team].map(function (id) { return game.season.byId[id]; });
  }

  function advanceToUser(game) {
    game.sinceLastTurn = [];
    while (!isDone(game) && game.pickIndex < game.order.length &&
           game.order[game.pickIndex] !== game.userTeam) {
      var team = game.order[game.pickIndex];
      var round = Math.floor(game.pickIndex / 12) + 1;
      var id = cpuChoose(game.available, rosterPlayers(game, team), round, game.board, game.season.byId);
      game.sinceLastTurn.push({ pick: game.pickIndex + 1, team: team, id: id });
      applyPick(game, team, id);
    }
  }

  function userPick(game, id, seconds) {
    if (isDone(game) || game.order[game.pickIndex] !== game.userTeam) throw new Error('Not the user\'s turn');
    if (game.available.indexOf(id) < 0) throw new Error('Player not available: ' + id);
    game.snaps.push({
      round: Math.floor(game.pickIndex / 12) + 1,
      rosterIds: game.rosters[game.userTeam].slice(),
      availableIds: game.available.slice(),
      pickedId: id,
      seconds: seconds
    });
    applyPick(game, game.userTeam, id);
    advanceToUser(game);
  }

  function availableList(game, filter) {
    var byId = game.season.byId;
    var list = game.available.map(function (id) { return byId[id]; });
    if (filter && filter !== 'ALL') list = list.filter(function (p) { return p.pos === filter; });
    return list.sort(function (a, b) {
      if (a.adp == null && b.adp == null) return a.name < b.name ? -1 : a.name > b.name ? 1 : 0;
      if (a.adp == null) return 1;
      if (b.adp == null) return -1;
      return a.adp - b.adp;
    });
  }

  BK.draft = {
    ordinal: ordinal, snakeOrder: snakeOrder, mulberry32: mulberry32, buildBoard: buildBoard,
    cpuChoose: cpuChoose, newGame: newGame, advanceToUser: advanceToUser, userPick: userPick,
    isDone: isDone, availableList: availableList
  };
})(typeof window !== 'undefined' ? window : globalThis);
