"""Short general definitions for terms the READMEs use without defining.

These are our own plain-language definitions of standard terms, shown as "General definition" so they are not
mistaken for README content. Terms a README defines (EDSS, PDDS, month_from_firstRA, DAS categories) are not here,
so their documented answers keep precedence. Keep each definition to one or two sentences.
"""
import re

TERMS = {
    'CUI': (r'cuis?|concept unique identifiers?',
            'A Concept Unique Identifier is the ID that the UMLS Metathesaurus gives to one medical concept, so different '
            'wordings of the same concept (for example "heart attack" and "myocardial infarction") share one CUI. '
            'NLP features are usually recorded as CUIs.'),
    'Phecode': (r'phe ?codes?',
                'A Phecode groups related ICD diagnosis codes into one clinically meaningful phenotype, for example '
                'several ICD codes for type 2 diabetes. Phecodes were developed for phenome-wide association studies (PheWAS).'),
    'Rolled-up codes': (r'roll(?:ed)?[- ]?ups?|rolled|rollup codes?|group codes?',
                        'Rolled-up (grouped) codes map detailed raw codes to a broader standard code, for example ICD codes '
                        'to Phecodes or medication codes to RxNorm ingredients, so that equivalent records are counted together.'),
    'Codified data': (r'codified(?: data)?',
                      'Codified data are structured EHR entries recorded as codes: diagnoses (ICD or Phecode), medications '
                      '(RxNorm), lab tests (LOINC) and procedures (CPT).'),
    'NLP data': (r'nlp(?: data)?|natural language processing',
                 'NLP (natural language processing) data are concepts found automatically in free-text clinical notes, '
                 'usually recorded as CUIs with counts per patient and time period.'),
    'ICD': (r'icd(?:[- ]?(?:9|10)(?:[- ]?cm)?)?(?: codes?)?',
            'ICD (International Classification of Diseases) codes are the standard diagnosis codes used in billing and '
            'EHRs; US records use ICD-9-CM before October 2015 and ICD-10-CM after.'),
    'CPT': (r'cpt(?: codes?)?', 'CPT (Current Procedural Terminology) codes describe medical procedures and services.'),
    'LOINC': (r'loinc(?: codes?)?', 'LOINC (Logical Observation Identifiers Names and Codes) is the standard code system for lab tests and clinical measurements.'),
    'RxNorm': (r'rx ?norm(?: codes?)?', 'RxNorm is the US standard code system for clinical drugs, linking brand and generic names to one ingredient-level concept.'),
    'EMPI': (r'empi', 'EMPI (Enterprise Master Patient Index) is an identifier that links one patient\'s records across the '
                      'hospitals and clinics of a health system.'),
    'KOMAP': (r'komap', 'KOMAP is an automated phenotyping method from the CELEHS group. It uses codified and NLP features to '
                        'score how likely each patient is to have a disease; a cutoff on that score defines the cohort.'),
    'PPV': (r'ppv|positive predictive value', 'PPV (positive predictive value) is the share of patients flagged as positive who '
                                               'truly have the condition, for example on chart review.'),
    'NILE': (r'nile', 'NILE (Narrative Information Linear Extraction) is an NLP tool that finds medical concepts in clinical '
                      'notes and maps them to CUIs.'),
    'EHR': (r'ehr|electronic health records?', 'An EHR (electronic health record) is the digital patient record kept by a '
                                                'hospital or clinic.'),
    'O2': (r'o2', 'O2 is the high-performance computing cluster run by Harvard Medical School Research Computing. Many lab '
                  'datasets are stored there.'),
    'Eris': (r'eris(?:one)?', 'Eris is Mass General Brigham\'s research computing environment. Some MGB datasets are stored '
                              'there instead of O2.'),
    'CRP': (r'crp|c[- ]reactive protein', 'CRP (C-reactive protein) is a blood test for inflammation.'),
    'ESR': (r'esr|erythrocyte sedimentation rate', 'ESR (erythrocyte sedimentation rate) is a blood test for inflammation.'),
    'CCP': (r'(?:anti[- ]?)?ccp', 'Anti-CCP (cyclic citrullinated peptide) antibody is a blood test used in diagnosing '
                                  'rheumatoid arthritis.'),
    'RF': (r'rf|rheumatoid factor', 'RF (rheumatoid factor) is an antibody blood test used in diagnosing rheumatoid arthritis.'),
    'FCP': (r'fcp|fecal calprotectin', 'FCP (fecal calprotectin) is a stool test for intestinal inflammation, used in IBD.'),
    'SES-CD': (r'ses[- ]?cd', 'SES-CD (Simple Endoscopic Score for Crohn\'s Disease) scores Crohn\'s disease severity seen '
                              'at endoscopy.'),
    'DAS': (r'das(?:28| ?28)?|disease activity scores?',
            'DAS (Disease Activity Score) measures rheumatoid arthritis activity. The common DAS28 combines tender and '
            'swollen counts in 28 joints, ESR or CRP, and the patient\'s global assessment.'),
    'PRS': (r'prs|polygenic risk scores?', 'A PRS (polygenic risk score) sums many genetic variants, weighted by their '
                                           'effect sizes, into one estimate of inherited risk.'),
}

ASK = re.compile(r"^\s*(?:(?:so|and|ok|okay),?\s+)?(?:what(?:'s| is| are)\s+(?:a |an |the )?(?P<a>.+?)"
                 r"|what does (?:the term |the word )?(?P<b>.+?) (?:mean|stand for)(?: in .+)?"
                 r"|define (?:the term )?(?P<c>.+?)|(?:the term |meaning of )(?P<d>.+?))\s*[?.!]*\s*$", re.I)


def term_question(query):
    """Glossary terms a definition question asks about, or [] (only for questions that are about the term itself)."""
    match = ASK.match(query)
    if not match:
        return []
    subject = next(g for g in match.groups() if g).strip().strip('"\'`')
    subject = re.sub(r'^(?:the )?difference between ', '', subject, flags=re.I)
    parts = [p for p in re.split(r'\s+(?:and|vs\.?|versus|or)\s+|,\s*', subject) if p]
    found = []
    for part in parts:
        part = re.sub(r'\s+(?:in|of|for) .+$', '', part.strip())
        key = next((k for k, (pattern, _) in TERMS.items() if re.fullmatch(pattern, part, re.I)), None)
        if not key:
            return []  # one unknown part means the question is about something else
        found.append(key)
    return list(dict.fromkeys(found))


def where_used(catalog, key, terms):
    """The first short documented sentence in the focused dataset or resource that uses one of the terms."""
    if key in catalog.library.entries:
        guide = catalog.library.entries[key].get('guide') or {}
        texts = [i for s in guide.get('sections', []) for i in s['items']] if guide else \
            [line.strip('- ') for line in catalog.library.entries[key]['original'].splitlines()]
    else:
        texts = [f['text'] for f in catalog.facts.get(key, [])]
    sentences = [s.strip() for text in texts for s in re.split(r'(?<=[.!?])\s+|\n+', text)
                 if 20 <= len(s.strip()) <= 240 and '|' not in s and not re.match(r'\s*(?:`|columns?:)', s, re.I)]
    # First the term as a word; then inside a name (rolled_Phecode_Group_Code, KOMAP-positive).
    for edge in (r'[\w-]', r'[A-Za-z0-9]'):
        for term in terms:
            pattern = re.compile(r'(?<!' + edge + r')(?:' + TERMS[term][0] + r')(?!' + edge + r')', re.I)
            found = next((s for s in sentences if pattern.search(s)), None)
            if found:
                return found
    return None


def glossary_answer(catalog, query, previous, selection):
    terms = term_question(query)
    if not terms:
        return None
    lines = [f'{t}: {TERMS[t][1]}' if len(terms) > 1 else TERMS[t][1] for t in terms]
    intro = ' '.join(lines)
    known = lambda i: i in catalog.records or i in catalog.library.entries
    ids = [i for i in previous or [] if known(i)]
    if not ids and selection and selection.get('kind') in {'resource', 'dataset'} and known(selection.get('id')):
        ids = [selection['id']]
    label = None
    messages = ['General definition, not from the README.']
    if len(ids) == 1:
        key = ids[0]
        label = catalog.records[key]['label'] if key in catalog.records else catalog.library.entries[key]['label']
        usage = where_used(catalog, key, terms)
        if usage:
            messages.append(f'In {label}: {usage}')
    actions = [{'label': 'Back to ' + label, 'query': 'What is in ' + label + '?'}] if label else []
    return {'query': query, 'engine': 'catalog', 'model': None, 'intent': 'glossary', 'interpretation': 'glossary',
            'intro': intro, 'answer': '\n\n'.join([intro, *messages]), 'messages': messages, 'datasets': [], 'resources': [],
            'sources': [], 'context_dataset_ids': previous or [], 'selection': selection, 'pending_topic': None,
            'warning': None, 'compact': True, 'actions': actions, 'elapsed_seconds': 0}
