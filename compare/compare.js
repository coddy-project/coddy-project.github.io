(() => {
  const blocks = Array.from(document.querySelectorAll('.cmp-block'));
  const topics = document.querySelector('.topics');
  const buttons = Array.from(topics.querySelectorAll('button'));
  const picker = document.getElementById('rival');
  const map = document.querySelector('.orbits');
  const sun = map.querySelector('.sun');
  const selection = document.getElementById('selection');
  const names = Array.from(blocks[0].querySelectorAll('tbody th'), th => th.textContent.trim());
  const planets = [];
  let current = -1;
  let pendingLink;

  function syncLink(hash) {
    const url = new URL(location.href);
    if (picker.value) url.searchParams.set('with', picker.value);
    else url.searchParams.delete('with');
    url.hash = hash;
    document.querySelectorAll('.lang-switch a, .editions a').forEach(link => {
      link.search = url.search;
      link.hash = url.hash;
      link.dataset.baseHref = link.pathname + link.search;
    });
    // WebKit limits history writes. Keep the controls instant and coalesce rapid changes.
    clearTimeout(pendingLink);
    pendingLink = setTimeout(() => history.replaceState(null, '', url), 160);
  }

  // Transpose the two selected rows, preserving code markup and table semantics.
  function pairTable(source, name) {
    const pair = document.createElement('table');
    pair.className = 'cmp-table pair';
    const coddy = source.querySelector('.is-coddy');
    const rival = Array.from(source.tBodies[0].rows).find(row => row.cells[0].textContent.trim() === name);
    const header = pair.createTHead().insertRow();
    for (const label of [document.getElementById('pair-heading').content.textContent, names[0], name]) {
      const th = document.createElement('th');
      th.scope = 'col';
      th.textContent = label;
      header.append(th);
    }
    const body = pair.createTBody();
    for (const column of Array.from(source.tHead.rows[0].cells).slice(1)) {
      const row = body.insertRow();
      const th = column.cloneNode(true);
      th.scope = 'row';
      row.append(th, coddy.cells[column.cellIndex].cloneNode(true), rival.cells[column.cellIndex].cloneNode(true));
    }
    return pair;
  }

  function renderTable() {
    const region = blocks[current].querySelector('.cmp-scroll');
    const source = region.querySelector('table');
    const pair = region.querySelector('.pair');
    const name = picker.value;
    if (pair && pair.dataset.rival !== name) pair.remove();
    source.hidden = !!name;
    if (name && pair?.dataset.rival !== name) {
      const table = pairTable(source, name);
      table.dataset.rival = name;
      region.append(table);
    }
  }

  function choose(name) {
    picker.value = name;
    selection.textContent = name ? names[0] + ' / ' + name : picker.options[0].text;
    sun.setAttribute('aria-pressed', !name);
    planets.forEach(planet => planet.setAttribute('aria-pressed', planet.value === name));
    renderTable();
  }

  function selectProject(name) {
    choose(name);
    syncLink(location.hash);
  }

  function buildMap() {
    const colors = ['#ffc084', '#816aff', '#63e3d3', '#ff7d9d', '#4dbaf7', '#aa94ff', '#f78650'];
    // Three rings around Coddy, matching the comparison cover.
    for (const [radius, phase, limit] of [[21, 36, 4], [33, 9, 6], [45, 26]]) {
      const remaining = names.length - 1 - planets.length;
      const count = Math.min(limit ?? remaining, remaining);
      const ring = document.createElement('span');
      ring.className = 'ring';
      ring.style.setProperty('--radius', radius + '%');
      map.append(ring);
      for (let i = 0; i < count; i++) {
        const name = names[planets.length + 1];
        picker.add(new Option(name, name));
        const planet = document.createElement('button');
        planet.type = 'button';
        planet.className = 'planet';
        planet.value = name;
        const x = radius * Math.cos((phase + i * 360 / count) * Math.PI / 180);
        if (Math.abs(x) > 18) planet.dataset.edge = x < 0 ? 'left' : 'right';
        planet.setAttribute('aria-label', name);
        planet.style.setProperty('--angle', (phase + i * 360 / count) + 'deg');
        planet.style.setProperty('--radius', radius + '%');
        planet.style.setProperty('--size', (5 + (i * 3 + count) % 5) + 'cqw');
        planet.style.setProperty('--tint', colors[(i + radius) % colors.length]);
        planet.addEventListener('click', () => selectProject(name));
        planets.push(planet);
        map.append(planet);
      }
    }
    sun.setAttribute('aria-label', names[0] + ' / ' + picker.options[0].text);
    sun.addEventListener('click', () => selectProject(''));
    picker.addEventListener('change', () => selectProject(picker.value));
    map.parentElement.hidden = false;
    picker.parentElement.hidden = false;
  }

  function showTopic(index) {
    if (index === current) return;
    current = index;
    blocks.forEach((block, i) => {
      block.hidden = i !== index;
      buttons[i].setAttribute('aria-pressed', i === index);
    });
    const stars = document.getElementById('stars-note');
    if (stars) stars.hidden = index !== 0;
    renderTable();
  }

  function followLink() {
    const target = document.getElementById(location.hash.slice(1));
    if (target instanceof HTMLDetailsElement) target.open = true;
    const index = blocks.findIndex(block => block.contains(target));
    if (index >= 0) showTopic(index);
  }

  buttons.forEach((button, index) => {
    const id = blocks[index].querySelector('h3').id;
    button.setAttribute('aria-controls', id);
    button.addEventListener('click', () => {
      showTopic(index);
      syncLink(id);
    });
  });
  topics.hidden = false;
  buildMap();
  const requested = new URLSearchParams(location.search).get('with');
  followLink();
  if (current < 0) showTopic(0);
  choose(names.slice(1).includes(requested) ? requested : '');
  syncLink(location.hash);
  window.addEventListener('hashchange', () => {
    followLink();
    syncLink(location.hash);
  });
})();
