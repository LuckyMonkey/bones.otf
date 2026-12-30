/* The catalog page: search, filter, open one object, copy it as text, character, HTML or SVG. No dependencies.
   Reads window.GLYPH_CATALOG (catalog.js, generated). The same file serves BONES.OTF and PCB.OTF. */
(function () {
  const catalog = window.GLYPH_CATALOG;
  if (!catalog) return;
  const root = document.documentElement.dataset.root || '';
  const objects = catalog.objects;
  const byShortcode = new Map(objects.map((item) => [item.shortcode, item]));
  const $ = (selector) => document.querySelector(selector);
  const el = (tag, attributes = {}, ...children) => {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attributes)) {
      if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
      else if (value !== null && value !== undefined) node.setAttribute(key, value);
    }
    node.append(...children.filter((child) => child !== null));
    return node;
  };
  const character = (item) => String.fromCodePoint(parseInt(item.codepoint.slice(2), 16));
  const html = (item) => `<span class="${catalog.css}" role="img" aria-label="${item.label}">${item.shortcode}</span>`;

  /* ---- copying ---- */
  const status = $('#copy-status');
  async function copy(text, what, button) {
    let done = false;
    try {
      await navigator.clipboard.writeText(text);
      done = true;
    } catch (error) {                                     // no permission, or a page served without https
      const area = el('textarea', { style: 'position:fixed;opacity:0' });
      area.value = text;
      (button?.closest('dialog') || document.body).append(area);
      area.select();
      done = document.execCommand('copy');
      area.remove();
      button?.focus();
    }
    if (status) status.textContent = done ? `Copied ${what}` : `Could not copy ${what}. Select it and copy by hand.`;
    if (button && done) {
      button.dataset.label ??= button.textContent;
      button.textContent = 'Copied';
      clearTimeout(button.timer);
      button.timer = setTimeout(() => { button.textContent = button.dataset.label; }, 1200);
    }
  }

  /* ---- the playground ---- */
  const input = $('#playground');
  if (input) {
    const update = () => {
      $('#ligature-output').textContent = input.value;
      $('#unicode-output').replaceChildren(...input.value.split(/(:[a-z0-9_]+:)/g).map((part) => {
        const item = byShortcode.get(part);
        return item ? el('span', { role: 'img', 'aria-label': item.label }, character(item)) : part;
      }));
    };
    input.addEventListener('input', update);
    update();
  }

  /* ---- one object ---- */
  const dialog = $('#detail');
  function open(item, record = true) {
    if (!dialog) return;
    const picture = el('img', { width: 320, height: 320 });
    let svg = null;
    const show = async ([label, path]) => {
      picture.src = root + path;
      picture.alt = `${item.label}, ${label.toLowerCase()}`;
      svg = null;                                         // read now: a browser allows a copy only during the click
      const response = await fetch(root + path).catch(() => null);
      const text = response?.ok ? await response.text() : null;
      if (picture.src.endsWith(path)) svg = text;
    };
    const views = item.views.length > 1 ? el('div', { class: 'choices', role: 'group', 'aria-label': 'Drawing' }, ...item.views.map(([label, path], index) =>
      el('button', { type: 'button', 'aria-pressed': String(index === 0), onclick: (event) => {
        show([label, path]);
        for (const button of event.target.parentNode.children) button.setAttribute('aria-pressed', String(button === event.target));
      } }, label))) : null;
    const copySvg = (event) => {
      if (svg) copy(svg, `the ${item.label} SVG`, event.target);
      else status.textContent = 'The SVG is not loaded. Try again in a moment.';
    };
    show(item.views[0]);
    const action = (label, text, what) => el('button', { type: 'button', onclick: (event) => copy(text, what, event.target) }, label);
    $('#detail-body').replaceChildren(
      el('div', { class: 'detail-picture' }, picture, views),
      el('div', { class: 'detail-text' },
        el('h2', { id: 'detail-title' }, item.label),
        el('p', { class: 'sizes', 'aria-hidden': 'true' }, ...[16, 24, 40].map((size) => el('span', { class: `${catalog.css}-small`, style: `font-size:${size}px` }, character(item))),
          ...[64].map((size) => el('span', { class: catalog.css, style: `font-size:${size}px` }, character(item)))),
        el('div', { class: 'actions' },
          action('Copy shortcode', item.shortcode, item.shortcode),
          action('Copy character', character(item), `the ${item.label} character, ${item.codepoint}`),
          action('Copy HTML', html(item), 'the HTML'),
          el('button', { type: 'button', onclick: copySvg }, 'Copy SVG')),
        el('dl', {}, ...[['Shortcode', item.shortcode], ['Character', item.codepoint], ['Identifier', item.id], ...item.facts]
          .flatMap(([term, value]) => [el('dt', {}, term), el('dd', {}, value)]))));
    if (!dialog.open) dialog.showModal();
    if (record) history.replaceState(null, '', `#${item.name}`);
  }
  if (dialog) {
    dialog.addEventListener('close', () => history.replaceState(null, '', location.pathname + location.search));
    dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  }

  /* ---- the grid ---- */
  const grid = $('#grid');
  if (!grid) return;
  const search = $('#search');
  let group = 'all';
  const tiles = objects.map((item) => {
    const tile = el('button', { type: 'button', class: 'tile', onclick: () => open(item) },
      el('span', { class: `glyph ${catalog.css}-small`, 'aria-hidden': 'true' }, character(item)),
      el('span', { class: 'name' }, item.label), el('code', {}, ...item.shortcode.split(/(?<=_)/).flatMap((part, index) => (index ? [el('wbr'), part] : [part]))));
    const words = [item.id, item.label, item.shortcode, item.codepoint, item.group, ...item.aliases, ...item.facts.flat()].join(' ').toLowerCase();
    return { item, tile, row: el('li', {}, tile), words };
  });
  grid.replaceChildren(...tiles.map(({ row }) => row));

  function update() {
    const terms = search.value.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const { item, row, words } of tiles) {
      const match = (group === 'all' || item.group === group) && terms.every((term) => words.includes(term));
      row.hidden = !match;
      shown += match;
    }
    $('#counts').textContent = `${shown} of ${objects.length}`;
    $('#empty').hidden = shown > 0;
  }
  const groups = [...new Set(objects.map((item) => item.group))];
  $('#filters').replaceChildren(...['all', ...groups].map((name) => el('button', { type: 'button', 'aria-pressed': String(name === 'all'), onclick: (event) => {
    group = name;
    for (const button of event.target.parentNode.children) button.setAttribute('aria-pressed', String(button === event.target));
    update();
  } }, name === 'all' ? 'All' : name[0].toUpperCase() + name.slice(1))));
  search.addEventListener('input', update);

  document.addEventListener('keydown', (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey || dialog?.open) return;
    if (event.key === '/' && !/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) {
      event.preventDefault();
      search.focus();
      return;
    }
    const shown = tiles.filter(({ row }) => !row.hidden).map(({ tile }) => tile);
    const at = shown.indexOf(document.activeElement);
    if (at < 0) return;
    const top = shown[at].offsetTop;
    const columns = Math.max(1, shown.findIndex((tile) => tile.offsetTop > shown[0].offsetTop));
    const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns }[event.key];
    if (step && shown[at + step] && top !== undefined) {
      event.preventDefault();
      shown[at + step].focus();
    }
  });

  const params = new URLSearchParams(location.search);
  search.value = params.get('q') || '';
  update();
  const linked = objects.find((item) => item.name === decodeURIComponent(location.hash.slice(1)));
  if (linked) open(linked, false);
}());
