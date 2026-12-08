(function (root) {
  var BK = root.BK = root.BK || {};
  BK.ui = BK.ui || {};

  var FILTERS = ['ALL', 'QB', 'RB', 'WR', 'TE'];
  var SLOTS = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE', 'FLEX', 'BN', 'BN', 'BN'];
  var FLEX_POS = { RB: 1, WR: 1, TE: 1 };
  var timerId = null;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function stopTimer() {
    if (timerId !== null) { clearInterval(timerId); timerId = null; }
  }

  function secondsOpen(game) {
    return (performance.now() - game.pickOpenedAt) / 1000;
  }

  // Fill slots greedily, taking players in ADP order (no ADP last).
  function rosterBySlot(game) {
    var players = game.rosters[game.userTeam].map(function (id) { return game.season.byId[id]; });
    players.sort(function (a, b) {
      return (a.adp == null ? 1e9 : a.adp) - (b.adp == null ? 1e9 : b.adp);
    });
    var filled = SLOTS.map(function () { return null; });
    players.forEach(function (p) {
      var i = SLOTS.findIndex(function (s, k) { return !filled[k] && s === p.pos; });
      if (i < 0) i = SLOTS.findIndex(function (s, k) { return !filled[k] && s === 'FLEX' && FLEX_POS[p.pos]; });
      if (i < 0) i = SLOTS.findIndex(function (s, k) { return !filled[k] && s === 'BN'; });
      if (i >= 0) filled[i] = p;
    });
    return filled;
  }

  function renderDraft(container, game, onDone) {
    if (!container) return;
    stopTimer();
    if (BK.draft.isDone(game)) { onDone(); return; }
    var filter = 'ALL';

    function draw() {
      stopTimer();
      container.textContent = '';
      var pickNo = game.pickIndex + 1;
      var round = Math.floor(game.pickIndex / 12) + 1;

      var head = el('div', 'bk-head');
      head.appendChild(el('p', 'bk-where', 'Round ' + round + ' of 10 · Pick ' + pickNo + ' overall'));
      var slots = el('ul', 'bk-roster');
      rosterBySlot(game).forEach(function (p, i) {
        var li = el('li', p ? 'filled' : 'empty');
        li.appendChild(el('span', 'bk-slot', SLOTS[i]));
        li.appendChild(el('span', 'bk-slot-player', p ? p.name + ' (' + p.pos + ', ' + p.team + ')' : '—'));
        slots.appendChild(li);
      });
      head.appendChild(slots);
      container.appendChild(head);

      var since = el('div', 'bk-since');
      since.appendChild(el('h3', null, 'Picks since your last turn'));
      if (game.sinceLastTurn.length) {
        var ul = el('ul');
        game.sinceLastTurn.forEach(function (s) {
          var p = game.season.byId[s.id];
          ul.appendChild(el('li', null, s.pick + ' — ' + p.name + ' (' + p.pos + ', ' + p.team + ')'));
        });
        since.appendChild(ul);
      } else {
        since.appendChild(el('p', null, 'None yet.'));
      }
      container.appendChild(since);

      var bar = el('div', 'bk-bonus');
      var label = el('div', 'bk-bonus-label');
      var track = el('div', 'bk-bonus-track');
      var fill = el('div', 'bk-bonus-fill');
      track.appendChild(fill);
      bar.appendChild(label);
      bar.appendChild(track);
      container.appendChild(bar);

      var filters = el('div', 'bk-filters');
      FILTERS.forEach(function (f) {
        var b = el('button', f === filter ? 'bk-filter active' : 'bk-filter', f === 'ALL' ? 'All' : f);
        b.type = 'button';
        b.addEventListener('click', function () { filter = f; drawList(); });
        filters.appendChild(b);
      });
      container.appendChild(filters);

      var listBox = el('div', 'bk-list');
      container.appendChild(listBox);

      function drawList() {
        Array.prototype.forEach.call(filters.children, function (b, i) {
          b.className = FILTERS[i] === filter ? 'bk-filter active' : 'bk-filter';
        });
        listBox.textContent = '';
        var table = el('table', 'bk-table');
        BK.draft.availableList(game, filter).forEach(function (p) {
          var tr = el('tr');
          tr.appendChild(el('td', 'adp', p.adp == null ? '—' : p.adp.toFixed(1)));
          tr.appendChild(el('td', 'name', p.name));
          tr.appendChild(el('td', 'pos', p.pos));
          tr.appendChild(el('td', 'team', p.team));
          var td = el('td');
          var btn = el('button', 'bk-draft-btn', 'Draft');
          btn.type = 'button';
          btn.addEventListener('click', function (e) {
            if (BK.draft.isDone(game) || e.detail > 1) return;
            stopTimer();
            var seconds = (performance.now() - game.pickOpenedAt) / 1000;
            BK.draft.userPick(game, p.id, seconds);
            if (BK.draft.isDone(game)) onDone(); else draw();
          });
          td.appendChild(btn);
          tr.appendChild(td);
          table.appendChild(tr);
        });
        listBox.appendChild(table);
      }

      function tick() {
        if (!container.isConnected) { stopTimer(); return; }
        var s = secondsOpen(game);
        var n = Math.round(500 * BK.grading.bonusFraction(s));
        var look = Math.ceil(BK.grading.LOOK_SECONDS - s);
        label.textContent = look > 0
          ? 'Speed bonus: +500 (best pick only) — clock starts in ' + look + 's'
          : 'Speed bonus: +' + n + ' (best pick only)';
        fill.style.width = (n / 5) + '%';
      }

      drawList();
      game.pickOpenedAt = performance.now();
      tick();
      timerId = setInterval(tick, 100);
    }

    draw();
  }

  BK.ui.renderDraft = renderDraft;
})(typeof window !== 'undefined' ? window : globalThis);
