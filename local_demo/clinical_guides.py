"""Answer named clinical README questions and their documented follow-ups."""
import re

from .resource_guides import norm, purpose


RA_IDS = ('MGB_RAPROD5', 'KDI_RA')
INVENTORY_WORDS = set(
    'what which do did does we you i our your the lab have had has got is are was were there '
    'any all some kinds types of data dataset datasets resource resources available availability '
    'currently current now here please show list me can could find for on about in tell see'.split()
)


def clinical_guide_answer(catalog, query, previous, selection):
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
                return dict(query=query, engine='catalog', model=None, intent='resource_overview',
                            intro=intro, answer=intro, datasets=[], resources=views,
                            sources=[v['source'] for v in views], context_dataset_ids=[e['id'] for e in options],
                            selection=None, pending_topic=None, warning=None, compact=False, actions=[], elapsed_seconds=0)
    if len(ids)!=1 or ids[0] not in library.entries or 'guide' not in library.entries[ids[0]]:
        return None
    entry = library.entries[ids[0]]
    requested = purpose(query)
    file_paths = [path for path in entry['guide'].get('file_columns', {})
                  if re.search(r'(?<![\w.-])' + re.escape(path.rsplit('/', 1)[-1]) + r'(?![\w-])', query, re.I)]
    matches = [s for s in entry['guide']['sections'] if re.search(s['match'],q)]
    matched = bool(matches)
    if requested=='compare' or (not named and not ra_site_selected and not matched and not file_paths and requested=='overview' and 'tell me more' not in q):
        return None
    if matched and (requested not in {'location','access'} or any(s.get('priority', 0) for s in matches)):
        requested='topic'
    if requested=='samples':
        intro='The README describes the file structure. This entry has no synthetic sample rows.'
        requested='columns'
    else:
        intro=entry['label']
    view = library.view(entry,requested,query)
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
    if not view['blocks'] and not view['show_locations']:
        intro='The README does not document that detail.'
    lines=[intro]
    for block in view['blocks']:
        if block['kind'] == 'file':
            file = block['files'][0]
            lines.extend([file['path'], *file['columns']])
        elif block['text'] or block['items']:
            lines.append(block['text'] or '\n'.join(block['items']))
    if view['locations'] and all(loc['kind']=='code' for loc in view['locations']):
        lines.extend(loc['value'] for loc in view['locations'])
    return {'query':query,'engine':'catalog','model':None,'intent':'resource_'+requested,
            'intro':intro,'answer':'\n\n'.join(lines),'datasets':[],'resources':[view],
            'sources':view['sources'],'context_dataset_ids':ids,'selection':{'kind':'resource','id':ids[0]},
            'pending_topic':None,'warning':None,'compact':False,'actions':[],'elapsed_seconds':0}
