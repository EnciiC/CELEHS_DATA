// README resource guides use a separate view from clinical synthetic files.
function resourceCard(resource) {
  const card = el('button', null, 'dataset-card resource-card'); card.type = 'button';
  card.setAttribute('aria-label', `Open ${resource.label}`);
  const top = el('div', null, 'card-top');
  top.append(el('span', resource.resource_type, 'site-label'), el('span', '↗', 'arrow'));
  const bottom = el('div', null, 'card-bottom');
  bottom.append(el('span', resource.storage), el('span', 'README guide · ' + resource.contact));
  card.append(top, el('h3', resource.label), el('p', resource.description), bottom);
  card.addEventListener('click', () => openResource(resource.id)); return card;
}
function resourceCategoryLabel(id) {
  return {datasets:'Datasets', derived:'Derived & reference data', models:'Models'}[id];
}
function categoryDescription(id) {
  return {datasets:'Clinical datasets, notes and annotations, and guides to external datasets.',
    derived:'Relation tables, matrices, knowledge graphs and terminology files. Public reference releases are included here.',
    models:'Model weights, checkpoints and instructions for using them.'}[id];
}
function chooseResourceCategory(id) {
  state.category=id;renderInventory();show('browse');window.scrollTo({top:0,behavior:'smooth'});
}
function renderResourceSidebar() {
  const sidebar=$('#sidebar-resources');sidebar.replaceChildren();
  for(const category of ['datasets','derived','models']){
    const count=state.resources.filter(r=>r.category===category).length+(category==='datasets'?state.datasets.length:0);
    const button=el('button',null,'resource-group-button');button.type='button';
    button.append(el('span',resourceCategoryLabel(category)),el('span',String(count),'resource-count'));
    button.classList.toggle('active',state.category===category);button.setAttribute('aria-pressed',String(state.category===category));
    button.addEventListener('click',()=>chooseResourceCategory(category));sidebar.append(button);
  }
  const category=state.category;
  const entries=[...(category==='datasets'?state.datasets.map(d=>({id:d.id,label:d.label,storage:d.platforms.join(' / '),clinical:true})):[]),
    ...state.resources.filter(r=>r.category===category)];
  const list=el('div',null,'sidebar-resource-list');list.setAttribute('aria-label',resourceCategoryLabel(category)+' entries');
  for(const resource of entries){
    const button=el('button',resource.label,'dataset-nav');button.type='button';button.dataset.resource=resource.id;
    button.append(el('small',resource.storage));
    button.addEventListener('click',()=>resource.clinical?openDataset(resource.id):openResource(resource.id));list.append(button);
  }
  sidebar.append(list);
}
function renderInventory() {
  for (const selector of ['#home-cards','#browse-cards']) {
    const node = $(selector);
    const clinical = state.category === 'datasets' ? state.datasets.map(datasetCard) : [];
    const guides = state.resources.filter(r => r.category === state.category).map(resourceCard);
    node.replaceChildren(...clinical, ...guides);
    if (!clinical.length && !guides.length) {
      const message = el('div', null, 'panel-box empty-resources');
      message.append(el('h3', 'Model resources'),
        el('p', 'Model weights, versions and setup instructions.'));
      node.append(message);
    }
  }
  for (const selector of ['#home-categories','#browse-categories']) {
    const nav = $(selector); if (!nav) continue;
    nav.replaceChildren(...['datasets','derived','models'].map(id => {
      const count = state.resources.filter(r => r.category === id).length + (id === 'datasets' ? state.datasets.length : 0);
      const button = smallButton(`${resourceCategoryLabel(id)} (${count})`, () => {state.category=id;renderInventory();}, '');
      button.classList.toggle('active', state.category === id); button.setAttribute('aria-pressed', String(state.category===id));
      return button;
    }));
  }
  $('#dataset-total').textContent = `${state.datasets.length+state.resources.length} documented entries`;
  $('#category-description').textContent=categoryDescription(state.category);
  renderResourceSidebar();
}
function resourceLocationView(resource) {
  if(!resource.locations?.length)return document.createDocumentFragment();
  const body = el('div');
  for (const location of resource.locations || []) {
    const row = el('div', null, 'resource-location'); row.append(el('strong', location.label));
    row.append(el('code', location.value, 'source-location'));
    if (location.kind === 'external' && /^https:\/\//.test(location.value)) row.append(link('Open external workspace', location.value));
    else row.append(smallButton('Copy path', () => navigator.clipboard.writeText(location.value).then(() => toast('Path copied')).catch(() => toast('Select and copy the path'))));
    body.append(row);
  }
  return disclosure('Show location', body);
}
function fieldRows(columns) {
  // Field notes read "`name` — meaning"; split them into a Column | Meaning table.
  return columns.map(note => {
    const [head, ...rest] = note.split(' — ');
    const names = [...head.matchAll(/`([^`]+)`/g)].map(m => m[1]);
    if (names.length) return {Column:names.join(', '), Meaning:rest.join(' — ')};
    return {Column:'(no header)', Meaning:note};
  });
}
function explorerFile(file) {
  const row = el('div', null, 'explorer-file');
  const title = el('div', null, 'explorer-file-title');
  title.append(el('span', file.role, 'file-role'), el('code', file.name, 'column-name'));
  row.append(title);
  const body = el('div', null, 'path-body');
  body.append(el('code', file.path, 'source-location'),
    smallButton('Copy path', () => navigator.clipboard.writeText(file.path).then(() => toast('Path copied')).catch(() => toast('Select and copy the path'))));
  const rows = fieldRows(file.columns);
  if (rows.length && rows.every(r => !r.Meaning)) {
    // Only names are documented: show them as a compact list rather than a table with an empty column.
    const names = el('div', null, 'column-list');
    for (const r of rows) for (const name of r.Column.split(', ')) names.append(el('code', name, 'column-name'), document.createTextNode(' '));
    body.append(names);
  } else if (rows.length) body.append(table(['Column','Meaning'], rows, 'field-table'));
  else body.append(el('p', file.is_folder ? 'Folder. Column details are listed under the item description when documented.' : 'Columns are not documented for this file.', 'note'));
  row.append(disclosure(file.columns.length ? `Path and ${file.columns.length} columns` : 'Path', body, 'path-disclosure'));
  return row;
}
function explorerItemCard(item) {
  const card = el('div', null, 'panel-box explorer-item'), heading = el('div', null, 'file-heading');
  const names = el('div'); names.append(el('h3', item.label));
  if (item.subtitle) names.append(el('p', item.subtitle, 'item-subtitle'));
  heading.append(names, el('span', 'DOCUMENTATION ONLY', 'documented-label'));
  card.append(heading);
  if (item.facts.length) {
    const facts = el('ul', null, 'item-facts');
    for (const fact of item.facts) {const li = el('li'); appendInline(li, fact); facts.append(li);}
    card.append(facts);
  }
  if (item.files.length) card.append(el('h4', item.files.length > 1 ? 'Files' : 'File', 'explorer-subhead'));
  for (const file of item.files) card.append(explorerFile(file));
  if (item.dictionary) card.append(el('h4', 'Units and reference ranges', 'explorer-subhead'), explorerFile(item.dictionary));
  return card;
}
function guideExplorer(tree, startCategory = null, startItem = null) {
  // Category → item → file card, matching the IBD Files and columns browser.
  const root = el('div', null, 'guide-explorer');
  const groups = el('nav', null, 'file-picker file-groups'); groups.setAttribute('aria-label', 'File categories');
  const summary = el('div', null, 'explorer-summary'), items = el('nav', null, 'file-picker'), area = el('div');
  items.setAttribute('aria-label', 'Items in this category');
  function openItem(category, item) {
    [...items.children].forEach(b => {const on = b.dataset.item === item.id; b.classList.toggle('active', on); b.setAttribute('aria-pressed', String(on));});
    area.replaceChildren(explorerItemCard(item));
  }
  function openCategory(id, itemId = null) {
    const category = tree.categories.find(c => c.id === id) || tree.categories[0];
    [...groups.children].forEach(b => {const on = b.dataset.group === category.id; b.classList.toggle('active', on); b.setAttribute('aria-pressed', String(on));});
    summary.replaceChildren(el('p', category.summary));
    for (const fact of category.facts) summary.append(el('p', fact, 'note'));
    items.replaceChildren(...category.items.map(item => {
      const b = smallButton(item.label, () => openItem(category, item), ''); b.dataset.item = item.id; return b;
    }));
    const item = category.items.find(i => i.id === itemId) || (category.items.length === 1 ? category.items[0] : null);
    if (item) openItem(category, item);
    else area.replaceChildren(el('p', 'Choose an item to see its files, paths and columns.', 'note explorer-hint'));
  }
  for (const category of tree.categories) {
    const b = smallButton(`${category.label} (${category.items.length})`, () => openCategory(category.id), '');
    b.dataset.group = category.id; groups.append(b);
  }
  root.append(el('p', tree.intro, 'explorer-intro'), groups, summary, items, area);
  openCategory(startCategory || tree.focus.category, startItem || tree.focus.item);
  root.openCategory = openCategory;
  return root;
}
function explorerOverview(tree, onPick) {
  // At-a-glance list of what the resource contains, by category and sub-item.
  const grid = el('div', null, 'explorer-overview');
  for (const category of tree.categories) {
    const card = el('div', null, 'explorer-overview-card');
    const title = smallButton(category.label, () => onPick(category.id, null), 'explorer-overview-title');
    const chips = el('div', null, 'explorer-chips');
    for (const item of category.items) chips.append(smallButton(item.label, () => onPick(category.id, item.id), 'explorer-chip'));
    card.append(title, el('p', category.summary, 'note'), chips);
    grid.append(card);
  }
  return grid;
}
function resourceBlocks(blocks, supporting = false) {
  const body = el('div');
  const evidence = el('div');
  for (const block of blocks || []) {
    if (block.kind === 'explorer') {body.append(guideExplorer(block.explorer)); continue;}
    if (supporting && block.kind === 'bullets') {
      evidence.append(el('h4', block.title));
      if (block.text) evidence.append(markdownDocument(block.text));
      const list = el('ul');
      for (const text of block.items || []) {const item=el('li');item.append(markdownDocument(text));list.append(item);}
      if (block.items?.length) evidence.append(list);
      continue;
    }
    if (block.files) {
      const content = el('div');
      for (const file of block.files) {
        const detail = el('div');
        detail.append(disclosure('File path', el('code',file.path,'source-location')));
        const definitions = el('div');
        for (const column of file.columns) definitions.append(markdownDocument(column));
        if (file.columns.length) detail.append(disclosure('Column descriptions', definitions));
        if (block.kind === 'file') content.append(el('h4',file.name),detail);
        else content.append(disclosure(file.name,detail));
      }
      body.append(block.kind === 'file' ? content : disclosure('Explore files',content));
      continue;
    }
    body.append(el('h4', block.title));
    if (block.text) body.append(markdownDocument(block.text));
    if (block.items?.length) {
      const list = el(block.kind === 'steps' ? 'ol' : 'ul');
      for (const text of block.items) {const item=el('li');item.append(markdownDocument(text));list.append(item);}
      body.append(list);
    }
    if(block.table){
      const grid=table(block.table.columns,block.table.rows,'field-table');
      for(const cell of grid.querySelectorAll('tbody td:first-child')){const value=cell.textContent;cell.replaceChildren(el('code',value,'column-name'));}
      body.append(grid);
    }
    for(const item of block.links||[]){const a=link(item.label,item.url);a.target='_blank';a.rel='noopener';body.append(a);}
  }
  if (evidence.hasChildNodes()) body.prepend(disclosure('Where this comes from in the README', evidence, 'evidence-disclosure'));
  return body;
}
async function openResourceReadme(id) {
  try {
    const doc = await api(`/api/resources/${id}/readme`);
    $('#document-title').textContent = doc.title;
    $('#document-scope').textContent = doc.scope_note || '';
    const text=doc.display_format==='west_txt'?doc.text.replace(/^# ([A-Za-z0-9_]+) - (.+)$/gm,'- **$1**: $2'):doc.text;
    $('#document-text').replaceChildren(markdownDocument(text));
    $('#document-dialog').showModal();
  } catch(error) {toast(error.message);}
}
function resourceFollowups(resource) {
  const actions = el('div', null, 'resource-followups');
  if(resource.selected_file_name){
    actions.append(smallButton('Original README',()=>openResourceReadme(resource.id),''));
    return actions;
  }
  for (const [label, question] of [
    ['How to start', `How do I get started with ${resource.label}?`],
    ['Files and contents', `What files are included in ${resource.label}?`],
    ['Access requirements', `What access requirements apply to ${resource.label}?`],
    ['Related code', `What code is documented for ${resource.label}?`]]) {
    if(label==='Access requirements' && resource.has_access===false)continue;
    if(label==='Related code' && resource.has_code===false)continue;
    actions.append(smallButton(label, () => ask(question), ''));
  }
  if(resource.has_columns)actions.append(smallButton('Columns',()=>ask(`Show the columns for ${resource.label}`),''));
  actions.append(smallButton('Original README', () => openResourceReadme(resource.id), ''));
  return actions;
}
function renderResourceResults(result, box) {
  if (result.inventory) {
    const rows = el('div', null, 'resource-inventory');
    for (const dataset of result.inventory.datasets || []) rows.append(smallButton(`${dataset.label} · ${dataset.platforms.join(' / ')}`, () => openDataset(dataset.id)));
    for (const resource of result.inventory.resources || []) rows.append(smallButton(`${resource.label} · ${resource.storage}`, () => openResource(resource.id)));
    box.append(rows);
  }
  for (const resource of result.resources || []) {
    const section = el('section', null, 'answer-section resource-answer');
    const heading = el('h3', resource.label); heading.append(smallButton('View resource', () => openResource(resource.id)));
    if (resource.supporting) {
      // A model answer is already shown above; keep the documentation compact underneath.
      const readme = el('div', null, 'resource-followups');
      readme.append(smallButton('Original README', () => openResourceReadme(resource.id), ''));
      section.append(heading, resourceBlocks(resource.blocks, true), readme);
      box.append(section); continue;
    }
    const storage = el('p', null, 'resource-storage'); storage.append(el('strong',(resource.location_label||'Storage')+': '), document.createTextNode(resource.storage));
    section.append(heading, el('span',resource.resource_type,'site-label'), storage, resourceBlocks(resource.blocks),
      resourceLocationView(resource), resourceFollowups(resource));
    box.append(section);
  }
}
async function openResource(id) {
  try {
    const record = await api(`/api/resources/${id}`); state.category=record.category;renderInventory();state.detail=record;state.previous=[id];state.pending=null;state.selection={kind:'resource',id};show('detail');
    const node = $('#detail-view'); node.replaceChildren(smallButton('← Back to resources', () => show('browse'), 'back-button'));
    const heading = el('div', null, 'page-heading');
    heading.append(el('span',resourceCategoryLabel(record.category).toUpperCase(),'eyebrow'),
      el('h1',record.label));
    const meta = el('div',null,'detail-meta');
    for (const [name,value] of [['Type',record.resource_type],[record.location_label||'Storage',record.storage],['README contact',record.contact]]) {
      const cell=el('div');cell.append(el('small',name),el('span',value));meta.append(cell);
    }
    heading.append(meta);node.append(heading);
    const nav=el('nav',null,'detail-tabs resource-tabs');nav.setAttribute('aria-label','Resource information');
    const area=el('div');
    const explorerBlock=record.views.files.find(b=>b.kind==='explorer');
    const views={'Overview':'overview','How to start':'start','Files and contents':'files',
      ...(record.has_columns&&!explorerBlock?{'Columns':'columns'}:{}),...(record.has_access!==false?{'Access':'access'}:{}),...(record.has_code!==false?{'Code':'code'}:{})};
    function select(label, category=null, item=null) {
      [...nav.children].forEach(b=>b.classList.toggle('active',b.textContent===label));
      const panel=el('div',null,'panel-box resource-guide');
      if (explorerBlock && label==='Overview') {
        panel.append(resourceBlocks(record.views.overview.filter(b=>b.kind!=='explorer')),
          el('h4','What is inside'), explorerOverview(explorerBlock.explorer,(c,i)=>select('Files and contents',c,i)));
      } else if (explorerBlock && label==='Files and contents') {
        panel.append(guideExplorer(explorerBlock.explorer, category, item));
      } else panel.append(resourceBlocks(record.views[views[label]]));
      if (label==='Overview' || label==='How to start' || label==='Files and contents') panel.append(resourceLocationView(record));
      if (label==='Code') {
        const urls=JSON.stringify(record.views.code).match(/https:\/\/github\.com\/[a-zA-Z0-9_.-]+\/[a-zA-Z0-9_.-]+/g) || [];
        for (const url of [...new Set(urls)]) panel.append(link('Open registered repository',url));
      }
      panel.append(smallButton('Read original README',()=>openResourceReadme(id)),
        link('Download original README',`/api/resources/${id}/download/readme`));
      area.replaceChildren(panel);
    }
    for(const label of Object.keys(views))nav.append(smallButton(label,()=>select(label),''));
    node.append(nav,area,resourceFollowups(record));select('Overview');window.scrollTo({top:0,behavior:'smooth'});
  }catch(error){toast(error.message);}
}
