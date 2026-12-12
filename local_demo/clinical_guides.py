"""Answer named clinical README questions and their documented follow-ups."""
import re

from .readme_resources import without_org_lab
from .resource_guides import norm, purpose


RA_IDS = ('MGB_RAPROD5', 'KDI_RA')
INVENTORY_WORDS = set(
    'what which do did does we you i our your the lab have had has got is are was were there '
    'any all some kinds types of data dataset datasets resource resources available availability '
    'currently current now here please show list me can could find for on about in tell see'.split()
)
STOPWORDS = set('a an the is are was were do does did how what which why when where who of in on for to and or '
                'i we you it this that these those be can could would should with by from me my our there have has '
                'tell show give about any all'.split())


def section_file_name(path):
    return path.rstrip('/').rsplit('/', 1)[-1]


def best_item(items, query):
    """Pick the documented sentence that shares the most content words with the question."""
    words = set(norm(query).split()) - STOPWORDS
    # Sentences that open with the asked-about term ("Calendar month (...): ...") define it; weight their opening words.
    item_words = [set(norm(item).split()) for item in items]
    # Ties go to the sentence sharing the rarer word ("yh" beats "crp", which most CRP sentences use).
    rarity = {w: 1 / sum(w in iw for iw in item_words) for w in words if any(w in iw for iw in item_words)}
    scored = [(len(words & iw) + 2 * len(words & set(norm(item).split()[:3])),
               sum(rarity[w] for w in words & iw), -i, item)
              for i, (item, iw) in enumerate(zip(items, item_words))]
    return max(scored)[3] if scored else None


def file_column_note(guide, path, query):
    """A column of the named file that the question asks the meaning of ("What does crp in monthly-crp.csv mean?")."""
    rest = norm(re.sub(r'(?<![\w.-])' + re.escape(section_file_name(path)) + r'(?![\w-])', ' ', query, flags=re.I))
    if not re.search(r'\bwhat\b|\bmeans?\b|\bstand for\b|\bdefin|\brepresents?\b', rest):
        return None
    for key in guide['file_columns'].get(path, []):
        note = guide['field_notes'].get(key, '')
        name, _, meaning = note.partition(' — ')
        name = name.strip('`')
        if meaning and re.search(r'(?<![\w])' + re.escape(norm(name)) + r'(?![\w])', rest):
            return name, meaning
    return None


def explorer_lines(tree):
    focus = tree['focus']
    category = next(c for c in tree['categories'] if c['id'] == focus['category'])
    lines = [category['label'] + ': ' + ', '.join(i['label'] for i in category['items'])]
    item = next((i for i in category['items'] if i['id'] == focus['item']), None)
    if item:
        lines += [f"{f['role']}: {f['name']}" for f in item['files']]
        if item.get('dictionary'):
            lines.append(f"{item['dictionary']['role']}: {item['dictionary']['name']}")
    return lines


def guide_focus(catalog, query, previous, selection):
    """Return the single clinical guide a question is about, if the context establishes one."""
    library = catalog.library
    named = [i for i in library.explicit(query) if 'guide' in library.entries.get(i, {})]
    if named:
        return named[0] if len(named) == 1 else None
    ids = [selection['id']] if selection and selection.get('kind') == 'resource' else previous or []
    return ids[0] if len(ids) == 1 and 'guide' in library.entries.get(ids[0], {}) else None


def field_answer(library, entry, key, asked, ids):
    """A documented column: its meaning (or the guide sentence that uses it) and the files that contain it."""
    guide = entry['guide']
    note = guide['field_notes'][key]
    meaning = note.split(' — ', 1)[1] if ' — ' in note else None
    mentions = re.compile(r'(?<![\w])' + re.escape(key) + r'(?![\w])')
    used = [sentence for s in guide['sections'] for i in s['items']
            for sentence in re.split(r'(?<=[.!?])\s+', i) if mentions.search(sentence)]
    paths = [p for p, keys in guide.get('file_columns', {}).items() if key in keys]
    intro = (f'{key}: {meaning}' if meaning else used[0] if used else
             f'{key} is a documented column. The README does not describe it further.')
    if meaning and used and used[0] != intro:
        intro += ' ' + used[0]
    blocks = [dict(title=f['name'], kind='file', files=[f], text=None, items=[])
              for f in (library.file_detail(guide, p) for p in paths[:2])]
    if len(paths) > 2:
        blocks.append(dict(title='Other files', kind='bullets', text=None,
                           items=[f'{key} also appears in {len(paths) - 2} more files; see Files and contents.']))
    view = library.view(entry, 'columns', asked)
    view.update(blocks=blocks, locations=[], show_locations=False)
    lines = [intro, *[b['files'][0]['path'] for b in blocks if b['kind'] == 'file']]
    return {'query': asked, 'engine': 'catalog', 'model': None, 'intent': 'resource_field', 'intro': intro,
            'answer': '\n\n'.join(lines), 'datasets': [], 'resources': [view], 'sources': view['sources'],
            'context_dataset_ids': ids, 'selection': {'kind': 'resource', 'id': ids[0]}, 'pending_topic': None,
            'warning': None, 'compact': False, 'actions': [], 'elapsed_seconds': 0, 'matched_sections': []}


def clinical_guide_answer(catalog, asked, previous, selection):
    # Match on the question without "new to the lab" / "our lab" (the group, not lab values); show it as asked.
    query = without_org_lab(asked) or asked
    library = catalog.library
    q = norm(query)
    if re.search(r'\b(compare|versus|vs|download real|real patient|uk biobank|prs|ibd|alzheimer|multiple sclerosis|ms|ad)\b', q):
        return None
    named = library.explicit(query)
    ids = named or ([selection['id']] if selection and selection.get('kind')=='resource' else previous or [])
    ra = re.search(r'\b(ra|rheumatoid arthritis)\b', q)
    broad_ra = bool(ra) and set((q[:ra.start()] + ' ' + q[ra.end():]).split()) <= INVENTORY_WORDS
    ra_site_selected = False
    if not named and (ra or (set(ids) == set(RA_IDS) and q in {'mgb', 'bwh', 'kdi', 'o2'})):
        if re.search(r'\b(mgb|bwh)\b', q):
            ids = ['MGB_RAPROD5']
            ra_site_selected = True
        elif q == 'o2':
            ids = ['MGB_RAPROD5']
            ra_site_selected = True
        elif re.search(r'\bkdi\b', q):
            ids = ['KDI_RA']
            ra_site_selected = True
        elif not re.search(r'\b(upmc|bch|vinci|va)\b', q) and (broad_ra or ids not in (['KDI_RA'], ['MGB_RAPROD5'])):
            options = [library.entries[k] for k in RA_IDS if k in library.entries]
            if len(options) == 2:
                intro = 'We have two RA resources: MGB RAPROD5 on O2 and KDI RA clinical notes and disease activity scores. Which would you like to explore?'
                views = [library.view(e, 'overview', query) for e in options]
                for view in views:  # a choice between resources shows what each is, not each file explorer
                    view['blocks'] = [b for b in view['blocks'] if b.get('kind') != 'explorer']
                return dict(query=asked, engine='catalog', model=None, intent='resource_overview',
                            intro=intro, answer=intro, datasets=[], resources=views,
                            sources=[v['source'] for v in views], context_dataset_ids=[e['id'] for e in options],
                            selection=None, pending_topic=None, warning=None, compact=False,
                            actions=[{'label': 'MGB RAPROD5', 'query': 'MGB'}, {'label': 'KDI RA', 'query': 'KDI'}],
                            elapsed_seconds=0)
    if len(ids)!=1 or ids[0] not in library.entries or 'guide' not in library.entries[ids[0]]:
        return None
    entry = library.entries[ids[0]]
    requested = purpose(query)
    file_paths = [path for path in entry['guide'].get('file_columns', {})
                  if not path.endswith('/') and
                  re.search(r'(?<![\w.-])' + re.escape(section_file_name(path)) + r'(?![\w-])', query, re.I)]
    # "What is TiuDocumentSID?": a documented column named in a definition question.
    fields = [k for k in entry['guide'].get('field_notes', {}) if len(k) > 3 and
              re.search(r'(?<![\w])' + re.escape(k) + r'(?![\w])', query)] \
        if not file_paths and re.search(r'\bwhat\b|\bmeans?\b|\bstand for\b|\bdefin|\bwhich files?\b', q) else []
    matches = [s for s in entry['guide']['sections'] if re.search(s['match'],q)]
    matched = bool(matches)
    if fields and not matched:
        return field_answer(library, entry, fields[0], asked, ids)
    if not matched and re.fullmatch(r"(?:so )?(?:what(?: s| is) (?:in|inside) (?:it|this|there)|what does (?:it|this) (?:contain|include|have)"
                                    r"|what (?:data|files) (?:does it|is in it|are in it|are there)|what can i find (?:in it|there))", q):
        named = named or ids  # an inventory follow-up about the resource already in focus
    if (requested=='compare' and not matched) or (not named and not ra_site_selected and not matched and not file_paths and requested=='overview' and 'tell me more' not in q):
        return None
    if matched and (requested not in {'location','access'} or any(s.get('priority', 0) for s in matches)):
        requested='topic'
    if requested=='samples':
        intro='The README describes the file structure. This entry has no synthetic sample rows.'
        requested='columns'
    else:
        intro=entry['label']
    view = library.view(entry,requested,query)
    file_intro = None
    if any(b['title']=='Monthly aggregation scripts' for b in view['blocks']):
        view['locations'] = [loc for loc in view['locations'] if loc['kind']=='code']
    if file_paths and (purpose(query) in {'location','columns','files'} or
                       re.search(r'look like|fields|layout|schema|^\s*\S+\.(csv|rdata|txt)\s*\??$', query, re.I)):
        guide = entry['guide']
        view['blocks'] = []
        view['locations'] = []
        for path in file_paths:
            file = library.file_detail(guide, path)
            view['blocks'].append(dict(title=file['name'], kind='file', files=[file], text=None, items=[]))
        view['show_locations'] = False
        if len(file_paths) == 1:
            # Name the file and its folder first; the card below has the full path and the columns.
            file = view['blocks'][0]['files'][0]
            where = f"`{file['folder']}/`" if file['folder'] else 'the top level'
            file_intro = f"`{file['name']}` is in {where} of {entry['label']}. Its full path and columns are below."
    if len(file_paths) == 1:
        column = file_column_note(entry['guide'], file_paths[0], query)
        if column:
            # The asked-about column leads; the file card below has the path and the other columns.
            file = library.file_detail(entry['guide'], file_paths[0])
            view['blocks'] = [dict(title=file['name'], kind='file', files=[file], text=None, items=[])]
            view['locations'] = []
            view['show_locations'] = False
            file_intro = f"`{column[0]}` in `{file['name']}`: {column[1]}"
    if requested == 'location':
        # Lead with the documented storage sentence; the explorer below shows the matching folder if one is named.
        storage = [s for s in entry['guide']['sections'] if 'location' in s['views'] and s['items']]
        if storage:
            # The storage sentence closest to the question ("Is it on O2?" leads with the O2 line).
            items = storage[0]['items']
            q_words = set(norm(query).split()) - STOPWORDS
            intro = next((i for i in items if q_words & set(norm(i).split()) - {'data', 'project'}), items[0]) \
                if q_words else items[0]
            for block in view['blocks']:
                if block['kind'] == 'bullets' and intro in block['items']:
                    block['items'] = [i for i in block['items'] if i != intro]
            view['blocks'] = [b for b in view['blocks'] if b['kind'] != 'bullets' or b['items'] or b['text']]
    if requested == 'access':
        # Lead with the documented access rule; if the README gives none, say so and name the contact.
        sections = entry['guide']['sections']
        rule = next((s['items'][0] for s in sections if s['title'].lower().startswith('access') and s['items']), None)
        contact = next((s['items'][0] for s in sections if s['title'] == 'Contact' and s['items']), None)
        intro = rule or ' '.join(['The README does not describe how to request access.', *([contact] if contact else [])])
        for block in view['blocks']:
            if block['kind'] == 'bullets':
                block['items'] = [i for i in block['items'] if i not in (rule, contact)]
        view['blocks'] = [b for b in view['blocks'] if b['kind'] != 'bullets' or b['items'] or b['text']]
    if requested == 'limitations' and view['blocks']:
        intro = 'The README documents these caveats. Confirm anything else with the dataset contact.'
    if requested in {'overview', 'research'} and not file_paths:
        # Lead with what the resource is; the explorer below shows what is inside.
        intro = entry['guide']['overview']
        view['blocks'] = [b for b in view['blocks'] if b['title'] != 'What it is']
    if requested == 'topic':
        # Lead with the documented sentence that answers the question; keep the rest as supporting detail.
        candidates = [item for b in view['blocks'] if b['kind'] == 'bullets' for item in b['items']]
        # A column named exactly in the question ("calculated_das_category") picks the sentence that names it.
        exact = [i for i in candidates if any(re.search(r'(?<![\w])' + re.escape(f) + r'(?![\w])', i) for f in fields)]
        if not exact and re.search(r'\bhow many\b|\bnumber of\b|\bcounts?\b', q):
            # A count question leads with a sentence that has the numbers.
            exact = [i for i in candidates if re.search(r'\d{2,}', i)]
        if not exact and re.search(r'\bwhich\b.*\b(?:use|start|pick|choose)\b', q):
            # "Which file should I use?" leads with a documented recommendation, else with the list of options.
            exact = [i for i in candidates if 'recommend' in i] or [i for i in candidates if i.startswith('There are ')]
        if not exact and len(file_paths) == 1:
            # "What is STANDARDIZED_CRP.csv?" leads with a sentence that names that file.
            named_file = re.compile(r'(?<![\w.-])' + re.escape(section_file_name(file_paths[0])) + r'(?![\w-])')
            exact = [i for i in candidates if named_file.search(i)]
        lead = best_item(exact or candidates, query)
        if lead:
            intro = lead
            for block in view['blocks']:
                if lead in block['items']:
                    block['items'] = [i for i in block['items'] if i != lead]
            view['blocks'] = [b for b in view['blocks'] if b['kind'] != 'bullets' or b['items'] or b['text']]
    if file_intro:
        intro = file_intro
    if not view['blocks'] and not view['show_locations'] and intro == entry['label']:
        intro='The README does not document that detail.'
    lines=[intro]
    for block in view['blocks']:
        if block['kind'] == 'file':
            file = block['files'][0]
            lines.extend([file['path'], *file['columns']])
        elif block['kind'] == 'explorer':
            lines.extend(explorer_lines(block['explorer']))
        elif block['text'] or block['items']:
            lines.append(block['text'] or '\n'.join(block['items']))
    if view['locations'] and all(loc['kind']=='code' for loc in view['locations']):
        lines.extend(loc['value'] for loc in view['locations'])
    return {'query':asked,'engine':'catalog','model':None,'intent':'resource_'+requested,
            'intro':intro,'answer':'\n\n'.join(lines),'datasets':[],'resources':[view],
            'sources':view['sources'],'context_dataset_ids':ids,'selection':{'kind':'resource','id':ids[0]},
            'pending_topic':None,'warning':None,'compact':False,'actions':[],'elapsed_seconds':0,
            'matched_sections':[s['title'] for s in matches]}
