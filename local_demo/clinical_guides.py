"""Answer named clinical README questions and their documented follow-ups."""
import re

from .resource_guides import norm, purpose


def clinical_guide_answer(catalog, query, previous, selection):
    library = catalog.library
    q = norm(query)
    if re.search(r'\b(compare|versus|vs|download real|real patient|uk biobank|prs|ibd|alzheimer|multiple sclerosis|ms|ad)\b', q):
        return None
    named = library.explicit(query)
    ids = named or ([selection['id']] if selection and selection.get('kind')=='resource' else previous or [])
    if not named and re.search(r'\b(ra|rheumatoid arthritis)\b', q):
        if re.search(r'\b(mgb|bwh)\b', q):
            ids = ['MGB_RAPROD5']
        elif re.search(r'\bkdi\b', q):
            ids = ['KDI_RA']
        elif not re.search(r'\b(upmc|bch|vinci|va)\b', q) and ids not in (['KDI_RA'], ['MGB_RAPROD5']):
            options = [library.entries[k] for k in ('MGB_RAPROD5', 'KDI_RA') if k in library.entries]
            if len(options) == 2:
                intro = 'Which RA resource would you like to explore: MGB RAPROD5 on O2, or KDI RA clinical notes and disease activity scores?'
                views = [library.view(e, 'overview', query) for e in options]
                return dict(query=query, engine='catalog', model=None, intent='resource_overview',
                            intro=intro, answer=intro, datasets=[], resources=views,
                            sources=[v['source'] for v in views], context_dataset_ids=[e['id'] for e in options],
                            selection=None, pending_topic=None, warning=None, compact=False, actions=[], elapsed_seconds=0)
    if len(ids)!=1 or ids[0] not in library.entries or 'guide' not in library.entries[ids[0]]:
        return None
    entry = library.entries[ids[0]]
    requested = purpose(query)
    matched = any(re.search(s['match'],q) for s in entry['guide']['sections'])
    if requested=='compare' or (not named and not matched and requested=='overview' and 'tell me more' not in q):
        return None
    if matched and requested not in {'location','access'}:
        requested='topic'
    if requested=='samples':
        intro='The README describes the file structure. This entry has no synthetic sample rows.'
        requested='columns'
    else:
        intro=entry['label']
    view = library.view(entry,requested,query)
    if not view['blocks'] and not view['show_locations']:
        intro='The README does not document that detail.'
    lines=[intro,*[b['text'] or '\n'.join(b['items']) for b in view['blocks']]]
    return {'query':query,'engine':'catalog','model':None,'intent':'resource_'+requested,
            'intro':intro,'answer':'\n\n'.join(lines),'datasets':[],'resources':[view],
            'sources':view['sources'],'context_dataset_ids':ids,'selection':{'kind':'resource','id':ids[0]},
            'pending_topic':None,'warning':None,'compact':False,'actions':[],'elapsed_seconds':0}
