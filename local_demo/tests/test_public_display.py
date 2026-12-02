"""What website users see: aligned tabs, category explorers, and no unconfirmed curator notes."""
import json
import re

import pytest
from fastapi.testclient import TestClient

from local_demo.app import app
from local_demo.public_text import UNCONFIRMED, scrub


@pytest.fixture(scope='module')
def client():
    with TestClient(app) as c:
        yield c


def flat(value):
    """All display strings in a view, skipping synthetic-data labels (they say the rows are fake)."""
    if isinstance(value, dict):
        return ' '.join(flat(v) for k, v in value.items() if k not in {'demo_rule', 'Demo rule'})
    if isinstance(value, list):
        return ' '.join(flat(v) for v in value)
    return value if isinstance(value, str) else ''


def explorer(record):
    return next(b['explorer'] for b in record['views']['files'] if b['kind'] == 'explorer')


def test_raprod5_brass_is_a_linked_dataset_and_first_ra_date_is_gone(client):
    record = client.get('/api/resources/MGB_RAPROD5').json()
    tree = explorer(record)
    cohort = next(c for c in tree['categories'] if c['id'] == 'cohort')
    assert cohort['label'] == 'Cohort & linked data'
    assert [i['id'] for i in cohort['items']] == ['demographics', 'komap', 'brass']
    brass = next(i for i in cohort['items'] if i['id'] == 'brass')
    assert brass['label'] == 'BRASS (linked dataset)'
    assert 'registry' not in flat(brass).lower()
    assert brass['files'][0]['path'] == '/n/data1/hsph/biostat/celehs/lab/SHARE/SHARE2/MGB/BRASS/'
    text = json.dumps(record) + client.get('/api/resources/MGB_RAPROD5/readme').json()['text']
    assert 'RAPROD5_1stRADate' not in text and 'First RA diagnosis date' not in text
    answer = client.post('/api/chat', json={'query': 'Can we link these patients to a registry?',
                                            'previous_dataset_ids': ['MGB_RAPROD5'], 'use_llm': False}).json()
    assert 'BRASS is a separate MGB dataset' in answer['intro'] and 'registry' not in answer['intro'].lower()


@pytest.mark.parametrize('resource,categories', [
    ('MGB_BIOBANK', ['Codified EHR', 'NLP', 'Demographics']),
    ('KDI_RA', ['Cohort', 'Clinical notes', 'DAS agent output']),
])
def test_biobank_and_kdi_browse_by_category(client, resource, categories):
    record = client.get('/api/resources/' + resource).json()
    tree = explorer(record)
    assert [c['label'] for c in tree['categories']] == categories
    for category in tree['categories']:
        for item in category['items']:
            assert item['facts'] or item['files'], item['label']
            for file in item['files']:
                assert file['path'].startswith('/'), file['path']


def test_kdi_paths_are_used_as_written(client):
    tree = explorer(client.get('/api/resources/KDI_RA').json())
    results = next(i for c in tree['categories'] for i in c['items'] if i['id'] == 'results')
    assert results['files'][0]['path'] == '/mnt/mvpfs/MVP_CORE_OPS/caitianrun/DAS_Agent/TEST/output/results.csv'
    assert any('`calculated_das_category` — High, moderate, low or remission' in c for c in results['files'][0]['columns'])


def test_tabs_do_not_repeat_each_other(client):
    for summary in client.get('/api/resources').json()['resources']:
        views = client.get('/api/resources/' + summary['id']).json()['views']
        start, files, code = flat(views['start']), flat(views['files']), flat(views['code'])
        assert start != files, summary['id']
        for sentence in re.split(r'(?<=[.!?])\s+', start):
            if len(sentence) > 40:
                assert sentence not in code, (summary['id'], sentence)


# Rule: text another author wrote (Zongxin's READMEs, SM Sweet's Biobank and Austin Cai's KDI RA documents) is shown
# as written, including its open items. Only text we compiled (guide summaries, the RAPROD5 guide, IBD READMEs and
# dictionaries, the resource catalog) has unconfirmed curator notes removed.
OUR_NOTES = re.compile(r'to be confirmed|open question|curator question|_{4,}|to be supplied|not (?:yet )?supplied'
                       r'|confirm (?:the|with|whether|which|its)', re.I)


def test_our_compiled_guides_have_no_curator_notes(client):
    for resource in ['MGB_RAPROD5', 'MGB_BIOBANK', 'KDI_RA']:
        text = flat(client.get('/api/resources/' + resource).json()['views'])
        note = OUR_NOTES.search(text)
        assert not note, (resource, note and note.group(0))
    readme = client.get('/api/resources/MGB_RAPROD5/readme').json()['text']
    assert not re.search(r'confirm|pending|absent from|curator question', readme, re.I)


def test_other_authors_text_is_shown_as_written(client):
    library = client.app.state.catalog.library

    def view_text(resource):  # every tab, plus the caveats shown for "what should I keep in mind" questions
        entry = library.entries[resource]
        return flat([library.view(entry, v, '') for v in ('overview', 'start', 'files', 'access', 'code', 'limitations')])
    assert 'do not silently substitute later PrimeKG' in view_text('ZX_PRIMEKG')
    assert 'Recipient licence status is not established' in view_text('ZX_UMLS')
    assert 'MVP/VA/KDI data-use and recipient rules apply' in view_text('ZX_MVP_MULTI')
    assert 'remain unresolved' in view_text('ZX_AOU')
    assert 'pending DUA acceptance between HMS and BWH' in view_text('MGB_BIOBANK')
    manifest = {e['id']: e for e in json.load(open('resource_guides/source_manifest.json', encoding='utf-8'))['entries']}
    for resource, phrase in [('MGB_BIOBANK', 'Pending DUA acceptance'), ('KDI_RA', '[Give the starting population')]:
        record = client.get('/api/resources/' + resource).json()
        assert record['sha256'] == manifest[resource]['sha256']
        assert phrase in client.get(f'/api/resources/{resource}/readme').json()['text'], resource


def test_no_unconfirmed_notes_on_dataset_pages(client):
    for dataset in client.get('/api/inventory').json()['datasets']:
        record = client.get('/api/datasets/' + dataset['id']).json()
        shown = {k: record[k] for k in ('column_descriptions', 'documented_files', 'readme_topics', 'resources', 'file_details')
                 if k in record}
        text = flat(shown)
        match = UNCONFIRMED.search(text)
        assert not match, (dataset['id'], text[max(0, match.start() - 80):match.end() + 40])


def test_scrub_keeps_documented_part_and_checks():
    assert scrub('Diagnosis: UC, CD and a few IC entries. Definition of IC to be confirmed.') == 'Diagnosis: UC, CD and a few IC entries.'
    assert scrub('Sex field; response coding to be supplied.') == 'Sex field.'
    assert scrub('- Confirm that every feature date falls inside the declared window.') == \
        '- Confirm that every feature date falls inside the declared window.'
    assert scrub('| `low` | Field named low. Its definition is pending. | Pending |') == '| `low` | Field named low. |  |'
    assert scrub('Data contact: ____________________\n\nKeep this.\n') == '\nKeep this.\n'


@pytest.mark.parametrize('question,previous,expected', [
    ('Where is the medication data?', ['MGB_BIOBANK'], 'The Biobank 2025 project is on Eris/Partners'),
    ('Is it on O2?', ['MGB_BIOBANK'], 'O2: the README (September 2026) lists access on O2 as pending'),
    ('What are the demographic columns?', ['MGB_BIOBANK'], 'The demographics file has 34 columns'),
    ('What are the DAS categories?', ['KDI_RA'], 'DAS categories are high, moderate, low and remission'),
    ('What is BRASS?', ['KDI_RA'], 'BRASS is a separate MGB dataset'),
])
def test_chat_leads_with_the_same_fact_the_browse_page_shows(client, question, previous, expected):
    result = client.post('/api/chat', json={'query': question, 'previous_dataset_ids': previous,
                                            'selection': {'kind': 'resource', 'id': previous[0]}, 'use_llm': False}).json()
    assert result['intro'].startswith(expected), result['intro']


def test_model_notes_reach_the_model_but_not_the_page(client):
    from local_demo.guide_qa import resource_documentation
    entry = client.app.state.catalog.library.entries['MGB_RAPROD5']
    docs = dict(resource_documentation(entry))
    assert 'STANDARDIZED_CRP.csv differ' in docs['Not described in the README']
    page = json.dumps(client.get('/api/resources/MGB_RAPROD5').json())
    assert 'model_notes' not in page and 'Not described in the README' not in page
    assert 'STANDARDIZED_CRP.csv differ' not in page
