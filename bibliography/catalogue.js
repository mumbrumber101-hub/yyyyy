(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const entries = JSON.parse(byId('data').textContent);
  const fields = ['query', 'scope', 'category', 'priority', 'language', 'sort'];
  const controls = Object.fromEntries(fields.map(id => [id, byId(id)]));
  const priority = ['Essential', 'Substantial', 'Useful brief', 'Reference', 'Research lead'];
  const sections = {selected:'Criticism and resources', posts:'Posts and conversations', all:'All entries'};
  const collator = new Intl.Collator('en', {sensitivity:'base', numeric:true});
  const norm = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'')
    .replace(/['’‘]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const filing = s => s.replace(/\p{P}/gu,'').trim();
  const titleKey = s => filing(s).replace(/^(a|an|the)\s+/i,'');
  const indexed = entries.map(e => ({
    record: e,
    row: byId(e.id),
    words: norm([e.id,e.title,e.author,e.sortAuthor,e.date,e.venue,e.annotation,e.category,e.language,e.priority,...(e.citedIn || []).map(ref=>ref.label)].join(' ')),
    author: filing(e.sortAuthor),
    title: titleKey(e.title),
    // An approximate year still files by year. Ignore dates of later postscripts.
    year: /^(?:undated|date not|exact|individual)/i.test(e.date)
      ? null : Number(e.date.match(/\b(?:19|20)\d\d\b/)?.[0]) || null
  }));
  const byTitle = (a,b) => collator.compare(a.title,b.title);
  const byAuthor = (a,b) => collator.compare(a.author,b.author) || byTitle(a,b);
  const byYear = direction => (a,b) => {
    if (a.year === b.year) return byAuthor(a,b);
    if (!a.year || !b.year) return a.year ? -1 : 1;
    return direction * (a.year-b.year);
  };
  const orders = {
    priority:(a,b) => priority.indexOf(a.record.priority) - priority.indexOf(b.record.priority) || byAuthor(a,b),
    author:byAuthor, title:(a,b)=>byTitle(a,b)||byAuthor(a,b),
    dateAsc:byYear(1), dateDesc:byYear(-1)
  };
  let current = [];
  let lastOrder;
  const back = document.querySelector('.back');
  // Place return links in the flow so a long citation can use the full screen.
  const returns = [];
  function placeReturns() {
    const needed = Math.floor((current.length - 1) / 10);
    for (let i = 0; i < needed; i++) {
      const row = byId(current[(i + 1) * 10 - 1].id);
      const actions = row.querySelector('.entry-actions');
      if (!actions) continue;
      if (!returns[i]) {
        const link = back.cloneNode(true);
        link.className = 'return-link';
        link.hidden = false;
        returns[i] = link;
      }
      if (returns[i].parentElement !== actions) actions.append(returns[i]);
    }
    while (returns.length > Math.max(0, needed)) returns.pop().remove();
    back.hidden = !current.length;
  }
  function apply() {
    const query = controls.query.value.trim();
    const number = /^#?L\s*(\d{1,5})$/i.exec(query);
    const id = number ? 'L' + number[1].padStart(3,'0') : '';
    const words = norm(query).split(/\s+/).filter(Boolean);
    const {category,priority,language,scope,sort} = controls;
    if (lastOrder !== sort.value) {
      indexed.sort((a,b) => orders[sort.value](a,b) || collator.compare(a.record.id,b.record.id));
      const fragment = document.createDocumentFragment();
      for (const item of indexed) fragment.append(item.row);
      byId('entries').append(fragment);
      lastOrder = sort.value;
    }
    current = [];
    for (const {record:e, words:text, row} of indexed) {
      const match = (id ? e.id === id : words.every(word=>text.includes(word))) &&
        (!category.value || e.category === category.value) &&
        (!priority.value || e.priority === priority.value) &&
        (!language.value || e.language === language.value) &&
        (scope.value === 'all' || e.section === sections[scope.value]);
      if (row.hidden === match) row.hidden = !match;
      if (match) current.push(e);
    }
    const count = current.length;
    placeReturns();
    byId('count').textContent = count === entries.length ? count.toLocaleString('en-US') + ' entries' : count.toLocaleString('en-US') + ' of ' + entries.length.toLocaleString('en-US') + ' entries';
    byId('empty').hidden = !!count;
    byId('downloadFiltered').disabled = !count;
    byId('print').disabled = !count;
    byId('listTitle').textContent = sections[scope.value];
  }
  const form = document.querySelector('.controls');
  form.addEventListener('submit', event => event.preventDefault());
  for (const field of fields) controls[field].addEventListener(field === 'query' ? 'input' : 'change', apply);
  function reset() {
    HTMLFormElement.prototype.reset.call(form);
    apply();
    controls.query.focus();
  }
  byId('reset').addEventListener('click', reset);
  byId('clear').addEventListener('click', reset);
  function csv(list, suffix) {
    const keys = ['id','section','author','title','date','venue','language','category','priority','annotation','url','alternate','citedIn'];
    const quote = v => '"' + String(v ?? '').replace(/"/g,'""') + '"';
    const cell = (e,k) => k === 'citedIn' ? (e.citedIn || []).map(r=>r.label+' '+r.url).join(' | ') : e[k];
    const csvText = '\ufeff' + [keys.map(quote).join(','), ...list.map(e=>keys.map(k=>quote(cell(e,k))).join(','))].join('\r\n');
    const a = document.createElement('a');
    const url = URL.createObjectURL(new Blob([csvText], {type:'text/csv;charset=utf-8'}));
    a.href = url;
    a.download = 'Lafferty_Annotated_Bibliography_' + suffix + '.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(()=> URL.revokeObjectURL(url),30000);
  }
  byId('downloadAll').addEventListener('click',()=>csv(indexed.map(item=>item.record),'All'));
  byId('downloadFiltered').addEventListener('click',()=>csv(current,'Filtered'));
  byId('print').addEventListener('click',()=>window.print());
  document.addEventListener('click',event=>{
    if (!event.target.closest('a.back, a.return-link') || event.defaultPrevented ||
        event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    controls.query.focus({preventScroll:true});
    window.scrollTo(0,0);
    if (location.hash) history.replaceState(null,'',location.pathname + location.search);
  });
  function revealEntry() {
    const hash = location.hash.slice(1).toUpperCase();
    if (!/^L\d+$/.test(hash)) return;
    const row = byId(hash);
    if (!row) return;
    if (row.hidden) { HTMLFormElement.prototype.reset.call(form); apply(); }
    row.scrollIntoView({block:'start'});
  }
  window.addEventListener('hashchange',revealEntry);
  apply();
  if (location.hash) {
    revealEntry();
    document.fonts.ready.then(revealEntry);
  }
})();
