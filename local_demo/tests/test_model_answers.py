"""RAPROD5 file explorer, follow-up context, and checked model answers (model calls are mocked)."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from local_demo.agent import Agent
from local_demo.app import app
from local_demo.catalog import Catalog
from local_demo.guide_qa import clean, sentences, ungrounded_reason, wants_model
from local_demo.recommend import is_recommendation


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope='module')
def catalog():
    return Catalog()


def chat(client, query, previous=None, selection=None, history=None):
    body = {'query': query, 'previous_dataset_ids': previous or [], 'use_llm': False}
    if selection:
        body['selection'] = selection
    if history:
        body['history'] = history
    response = client.post('/api/chat', json=body)
    assert response.status_code == 200
    return response.json()


def explorer_of(result):
    return next(b['explorer'] for b in result['resources'][0]['blocks'] if b['kind'] == 'explorer')


# ---------- RAPROD5 explorer ----------

def test_files_are_grouped_by_category_and_item(client):
    record = client.get('/api/resources/MGB_RAPROD5').json()
    tree = next(b['explorer'] for b in record['views']['files'] if b['kind'] == 'explorer')
    labels = [c['label'] for c in tree['categories']]
    assert labels == ['Labs', 'Codified EHR', 'NLP', 'Visit-level records', 'Codebooks & dictionaries',
                      'Cohort & linked data', 'Scripts']
    labs = tree['categories'][0]
    assert [i['label'] for i in labs['items']] == ['CRP', 'ESR', 'CCP', 'RF']
    ccp = labs['items'][2]
    # Both time versions sit under one item, with the unit dictionary alongside.
    assert [f['name'] for f in ccp['files']] == ['CCP.csv', 'monthly-ccp.csv']
    assert {f['role'] for f in ccp['files']} == {'By month since first RA diagnosis', 'By calendar month (each measured value)'}
    assert ccp['dictionary']['name'] == 'CCP_unit_ranges.txt'
    assert any('`units`' in column for column in ccp['dictionary']['columns'])
    assert ccp['files'][0]['path'].startswith('/n/data1/hsph/biostat/celehs/lab/SHARE/SHARE2/MGB/RAPROD5/PROCESSED/')
    dictionaries = next(c for c in tree['categories'] if c['id'] == 'dictionaries')
    assert {'Codified codebook', 'NLP codebook', 'Lab unit dictionaries'} <= {i['label'] for i in dictionaries['items']}
    folder = next(i for i in dictionaries['items'] if i['id'] == 'codified_codebook')['files'][0]
    assert folder['is_folder'] and folder['name'] == 'CODIFIED_CODEBOOK/'


def test_relative_and_calendar_months_are_one_section(client):
    guide = Catalog().library.entries['MGB_RAPROD5']['guide']
    titles = [s['title'] for s in guide['sections']]
    assert 'How months are defined' in titles
    assert 'Relative months' not in titles and 'Calendar months' not in titles
    month_locations = [l['label'] for l in guide['locations'] if 'month' in l['label'].lower()]
    assert month_locations == ['Monthly codified and lab files', 'Monthly NLP files']
    prior = ['MGB_RAPROD5']
    relative = chat(client, 'How is the relative month defined in MGB RA?', prior)
    assert relative['intro'].startswith('Relative month (month_from_firstRA)')
    calendar = chat(client, 'How is the calendar month defined in MGB RA?', prior)
    assert calendar['intro'].startswith('Calendar month (month, year)')


def test_no_text_left_from_review_notes(client):
    text = str(client.get('/api/resources/MGB_RAPROD5').json())
    assert 'with Sara.' not in text


@pytest.mark.parametrize('question,section,item', [
    ('Show me the CCP files', 'labs', 'ccp'),
    ('What about NLP?', 'nlp', None),
    ('Are there codebooks?', 'dictionaries', None),
])
def test_topic_answers_open_the_matching_category(client, question, section, item):
    result = chat(client, question, ['MGB_RAPROD5'], {'kind': 'resource', 'id': 'MGB_RAPROD5'})
    assert result['context_dataset_ids'] == ['MGB_RAPROD5']
    focus = explorer_of(result)['focus']
    assert focus['category'] == section
    if item:
        assert focus['item'] == item


def test_followups_stay_with_the_resource(client):
    selection = {'kind': 'resource', 'id': 'MGB_RAPROD5'}
    units = chat(client, 'What units are used?', ['MGB_RAPROD5'], selection)
    assert units['context_dataset_ids'] == ['MGB_RAPROD5']
    assert 'CRP_unit_ranges.txt' in units['intro'] and 'ReferenceRange' in units['intro']
    inside = chat(client, 'What is in it?', ['MGB_RAPROD5'], selection)
    assert inside['intent'] == 'resource_overview' and inside['intro'].startswith('MGB RAPROD5 contains')
    versions = chat(client, 'Which CRP file versions are there?', ['MGB_RAPROD5'], selection)
    assert 'same columns' in versions['answer'] and 'curator' not in versions['answer']


def test_limitations_list_documented_caveats(client):
    result = chat(client, 'What are the limitations of the lab files?', ['MGB_RAPROD5'], {'kind': 'resource', 'id': 'MGB_RAPROD5'})
    assert result['intro'].startswith('The README documents these caveats')
    titles = [b['title'] for b in result['resources'][0]['blocks']]
    assert {'Lab units', 'CRP file versions'} <= set(titles)


def test_model_questions_return_documented_answer_first(client, monkeypatch):
    agent = app.state.agent

    async def forbidden(*args, **kwargs):
        pytest.fail('The deferred first answer must not call the model')
    monkeypatch.setattr(agent, 'structured', forbidden)
    body = {'query': 'Why are there both calendar month and relative month files?', 'previous_dataset_ids': ['MGB_RAPROD5'],
            'selection': {'kind': 'resource', 'id': 'MGB_RAPROD5'}, 'use_llm': True, 'defer_model': True}
    first = client.post('/api/chat', json=body).json()
    assert first['model_followup'] is True and first['engine'] == 'catalog'
    assert 'two versions' in first['answer']
    lookup = client.post('/api/chat', json={**body, 'query': 'How many patients have each lab test?'}).json()
    assert 'model_followup' not in lookup and 'CRP 43,945' in lookup['intro']


def test_one_model_attempt_per_question(catalog):
    agent = Agent(catalog)
    calls = []

    async def failing(system, context, schema, **kw):
        calls.append(1)
        raise ValueError('Hosted model unavailable or returned invalid JSON')
    agent.structured = failing
    result = ask_agent(agent, 'What is the difference between CRP.csv and STANDARDIZED_CRP.csv?', ['MGB_RAPROD5'],
                       {'kind': 'resource', 'id': 'MGB_RAPROD5'})
    assert len(calls) == 1
    assert 'same columns' in result['answer'] and result['warning']


def test_chat_accepts_bounded_history(client):
    result = chat(client, 'Who do I contact?', ['MGB_RAPROD5'], history=['Q: What RA data do we have? A: Two resources.'])
    assert 'Enci Cai' in result['intro']
    too_long = client.post('/api/chat', json={'query': 'hi', 'history': ['x' * 601]})
    assert too_long.status_code == 422


# ---------- checks on model output ----------

def test_grounding_rules():
    source = 'CRP 43,945 patients. Files: CRP.csv. Column `month_from_firstRA`.'
    assert ungrounded_reason('CRP has 43,945 patients in CRP.csv.', source, '') is None
    assert ungrounded_reason('CRP has 44,000 patients.', source, '') == 'number'
    assert ungrounded_reason('Use a 90-day window or the first 6 months.', source, '') is None
    assert ungrounded_reason('Use 12–24 months of follow-up.', source, '') is None
    assert ungrounded_reason('Use medication counts for months 13–36.', source, '') is None
    assert ungrounded_reason('See ESR.csv.', source, '') == 'filename'
    assert ungrounded_reason('Filter `month_from_firstRA = 1`.', source, '') is None
    assert ungrounded_reason('Use `first_crp_value`.', source, '') == 'code name'
    # Non-breaking hyphens from the model are normalized before names are compared.
    assert clean('monthly‑crp.csv') == 'monthly-crp.csv'
    assert clean('the *CRP.csv* file') == 'the CRP.csv file'
    assert sentences('One. Two `x`. Three?') == ['One.', 'Two `x`.', 'Three?']


@pytest.mark.parametrize('query,expected', [
    ('Why are there both calendar month and relative month files?', True),
    ('Which file should I start with if I want to look at CRP over time?', True),
    ('How would I define baseline CRP?', True),
    ('How many patients have each lab test?', False),
    ('How is a calendar month defined?', False),
    ('Can we link these patients to a registry?', False),
    ('How do I get started with FAVOR?', False),
])
def test_only_reasoning_questions_use_the_model(query, expected):
    assert wants_model(query) is expected


@pytest.mark.parametrize('query,expected', [
    ('Which dataset would be best to study inflammation markers over time?', True),
    ('I want to study whether early CRP predicts DMARD use. Which dataset should I use?', True),
    ('Which datasets have lab values?', True),
    ('What datasets do we have?', False),
    ('What RA data do we have?', False),
])
def test_recommendation_questions(query, expected):
    assert is_recommendation(query) is expected


def fake_model(rows, evidence=None, follow_ups=None):
    """rows: list of (text, kind, quote) sentences, as the model returns them."""
    async def structured(system, context, schema, **kw):
        return {'sentences': [{'text': t, 'kind': k, 'quote': q} for t, k, q in rows], 'documented': 'yes',
                'evidence': evidence or ['CRP file versions'],
                'follow_ups': follow_ups or ['Which units does CRP.csv use?']}
    return structured


def ask_agent(agent, query, previous=None, selection=None, history=None):
    return asyncio.run(agent.answer(query, previous or [], True, None, selection, history))


def test_reasoning_followup_gets_checked_model_answer():
    agent = Agent(Catalog())
    agent.structured = fake_model([
        ('CRP.csv and STANDARDIZED_CRP.csv have the same columns.', 'fact', 'CRP.csv and STANDARDIZED_CRP.csv have the same columns'),
        ('How they differ is not documented.', 'caveat', '')])
    result = ask_agent(agent, 'What is the difference between CRP.csv and STANDARDIZED_CRP.csv?', ['MGB_RAPROD5'],
                       {'kind': 'resource', 'id': 'MGB_RAPROD5'})
    assert result['interpretation'] == 'resource_model_answer' and result['engine'] == 'local_llm'
    assert result['intro'].startswith('CRP.csv and STANDARDIZED_CRP.csv')
    assert result['actions'] == [{'label': 'Which units does CRP.csv use?', 'query': 'Which units does CRP.csv use?'}]
    view = result['resources'][0]
    assert view['supporting'] and [b['title'] for b in view['blocks']][0] == 'CRP file versions'
    assert result['selection'] == {'kind': 'resource', 'id': 'MGB_RAPROD5'}


def test_invented_numbers_fall_back_to_documentation():
    agent = Agent(Catalog())
    agent.structured = fake_model([('CRP was measured in 61,000 patients.', 'fact', '')])
    result = ask_agent(agent, 'Why are there both calendar month and relative month files?', ['MGB_RAPROD5'],
                       {'kind': 'resource', 'id': 'MGB_RAPROD5'})
    assert result['engine'] == 'catalog' and 'could not answer this directly' in result['warning']
    assert 'Most monthly files come in two versions' in result['answer']


def test_unsupported_fact_sentences_are_removed():
    agent = Agent(Catalog())
    agent.structured = fake_model([
        ('Yes, RAPROD5 has CRP values by month since first RA diagnosis.', 'fact', 'CRP, ESR, CCP and RF have measured values'),
        ('DMARD prescriptions are recorded in the medication domain.', 'fact', 'DMARD prescriptions are recorded'),
        ('Confirm the join keys with the contact.', 'caveat', '')])
    result = ask_agent(agent, 'Can I do that with RAPROD5?', ['MGB_RAPROD5'], {'kind': 'resource', 'id': 'MGB_RAPROD5'},
                       ['Q: I want to study early CRP and later DMARD use. A: MGB RA (RAPROD5)'])
    assert result['interpretation'] == 'resource_model_answer'
    assert 'DMARD prescriptions' not in result['intro']
    assert result['intro'].startswith('Yes, RAPROD5 has CRP values')


def test_documented_terms_count_as_support_without_a_quote():
    agent = Agent(Catalog())
    agent.structured = fake_model([
        ('Start with CRP.csv, which has mean, median, min, max and count by month_from_firstRA.', 'fact', 'not a real quote'),
        ('Plot the monthly means to see trends.', 'advice', '')])
    result = ask_agent(agent, 'Which file should I start with for CRP over time?', ['MGB_RAPROD5'],
                       {'kind': 'resource', 'id': 'MGB_RAPROD5'})
    assert result['interpretation'] == 'resource_model_answer' and result['intro'].startswith('Start with CRP.csv')


def test_unsupported_lead_sentence_rejects_the_answer():
    agent = Agent(Catalog())
    agent.structured = fake_model([('The lab files include troponin results.', 'fact', 'not in the documentation at all'),
                                   ('Plot them by month.', 'advice', '')])
    result = ask_agent(agent, 'Why are there both calendar month and relative month files?', ['MGB_RAPROD5'],
                       {'kind': 'resource', 'id': 'MGB_RAPROD5'})
    assert result['engine'] == 'catalog'


def test_model_is_not_called_for_documented_lookups():
    agent = Agent(Catalog())

    async def forbidden(*args, **kwargs):
        pytest.fail('A documented lookup must not call the model')
    agent.structured = forbidden
    for question in ['How many patients have each lab test?', 'What units are used?', 'Are there codebooks?',
                     'Who do I contact?', 'What is in it?']:
        result = ask_agent(agent, question, ['MGB_RAPROD5'], {'kind': 'resource', 'id': 'MGB_RAPROD5'})
        assert result['context_dataset_ids'] == ['MGB_RAPROD5'], question


def test_study_ideas_cite_explorer_files():
    agent = Agent(Catalog())

    async def ideas(system, context, schema, **kw):
        keys = schema['properties']['ideas']['items']['properties']['files']['items']['enum']
        assert 'CRP.csv' in keys and 'MEDICATION_MONTHLY.csv' in keys
        return {'answer': 'Two ideas.', 'ideas': [{'question': 'Does early CRP relate to later medication counts?',
                                                   'approach': 'Align CRP and medication counts by month since diagnosis.',
                                                   'check': 'Confirm which medications are recorded.',
                                                   'files': ['CRP.csv', 'MEDICATION_MONTHLY.csv']}]}
    agent.structured = ideas
    result = ask_agent(agent, 'Suggest a study design using RAPROD5')
    assert result['intent'] == 'analysis_ideas' and result['analysis_ideas'][0]['files'] == ['CRP.csv', 'MEDICATION_MONTHLY.csv']
    assert result['intro'].startswith('Study ideas based on the documented MGB RA (RAPROD5) files')


def test_study_ideas_keep_measurable_ideas_and_drop_undocumented_measures():
    agent = Agent(Catalog())

    async def ideas(system, context, schema, **kw):
        return {'ideas': [
            {'question': 'Does early CRP elevation predict escalation to biologic DMARD therapy?',
             'approach': 'Align CRP with medication counts by month since diagnosis.',
             'check': 'Check which medication codes are recorded.', 'files': ['CRP.csv', 'MEDICATION_MONTHLY.csv']},
            {'question': 'Is a high baseline CCP level associated with a faster increase in ESR over the first year?',
             'approach': 'Use the first-month CCP mean and model the ESR slope over months 1 to 12.',
             'check': 'Check how many patients have repeated ESR values.', 'files': ['CCP.csv', 'ESR.csv']},
            {'question': 'Is the median ESR associated with the likelihood of RF positivity in any subsequent month?',
             'approach': 'Compare later RF values by early median ESR.', 'check': 'Check RF coverage.',
             'files': ['ESR.csv', 'RF.csv']}]}
    agent.structured = ideas
    result = ask_agent(agent, 'Suggest a study design using RAPROD5')
    assert result['intent'] == 'analysis_ideas'
    assert [i['files'] for i in result['analysis_ideas']] == [['CCP.csv', 'ESR.csv'], ['ESR.csv', 'RF.csv']]


def test_study_design_fallback_leads_with_the_resource_summary():
    agent = Agent(Catalog())

    async def broken(system, context, schema, **kw):
        return {'ideas': [{'question': 'Does biologic therapy reduce radiographic progression?', 'approach': 'x.',
                           'check': 'y.', 'files': ['CRP.csv']}]}
    agent.structured = broken
    result = ask_agent(agent, 'Suggest a study design using RAPROD5')
    assert result['intro'] == agent.catalog.library.entries['MGB_RAPROD5']['guide']['overview']


def test_single_dataset_overview_leads_with_its_description(client):
    result = chat(client, 'Show me the IBD monthly lab data')
    assert result['intro'] != 'Here is what we currently have.'
    assert result['intro'].startswith('This dataset combines the three IBD laboratory pulls')
    assert result['answer'].count('This dataset combines') == 1  # the lead is not repeated below


def test_recommendation_entries_say_what_the_readme_does_not_describe():
    from local_demo.recommend import candidates
    raprod5 = next(e for e in candidates(Catalog()) if e['id'] == 'MGB_RAPROD5')
    assert 'Not described in the README:' in raprod5['description'] and 'DMARD' in raprod5['description']


def test_recommendation_uses_labels_and_falls_back_when_ungrounded():
    agent = Agent(Catalog())

    async def recommend(system, context, schema, **kw):
        assert any(e['id'] == 'MGB_RAPROD5' and 'Labs: CRP, ESR, CCP, RF' in e['description'] for e in context['entries'])
        return {'answer': 'MGB_RAPROD5 is the best fit.', 'clarify': '',
                'picks': [{'id': 'MGB_RAPROD5', 'reason': 'It documents CRP values.', 'check': 'Confirm units.'}]}
    agent.structured = recommend
    result = ask_agent(agent, 'Which dataset would be best to study inflammation markers over time?')
    assert result['intent'] == 'recommendation' and result['intro'] == 'MGB RA (RAPROD5) is the best fit.'
    assert result['recommendations'][0]['label'] == 'MGB RA (RAPROD5)'

    async def invented(system, context, schema, **kw):
        return {'answer': 'Use MGB IBD, with 98,000 patients.', 'clarify': '',
                'picks': [{'id': 'IBD', 'reason': 'Large.', 'check': 'None.'}]}
    agent.structured = invented
    result = ask_agent(agent, 'Which dataset would be best to study inflammation markers over time?')
    assert result['intent'] != 'recommendation'


def test_model_comparison_when_documented_comparison_cannot_place_targets():
    agent = Agent(Catalog())

    async def compare(system, context, schema, **kw):
        ids = {e['id'] for e in context['entries']}
        assert {'IBD', 'MGB_RAPROD5'} <= ids
        return {'answer': 'MGB IBD covers endoscopy and registry outcomes; MGB RA (RAPROD5) covers RA labs.',
                'picks': [{'id': 'IBD', 'reason': 'Registry outcomes.', 'check': 'Confirm linkage.'},
                          {'id': 'MGB_RAPROD5', 'reason': 'CRP, ESR, CCP and RF.', 'check': 'Confirm units.'}]}
    agent.structured = compare
    result = ask_agent(agent, 'Compare the IBD and RA datasets')
    assert result['intent'] == 'comparison_model' and len(result['recommendations']) == 2


def test_dataset_reasoning_followup_uses_dataset_documentation():
    agent = Agent(Catalog())
    seen = {}

    async def structured(system, context, schema, **kw):
        seen['titles'] = [d['title'] for d in context['documentation']]
        return {'sentences': [{'text': 'Monthly summaries make lab values align with the other monthly files.',
                               'kind': 'advice', 'quote': ''}],
                'documented': 'partly', 'evidence': [seen['titles'][0]], 'follow_ups': []}
    agent.structured = structured
    result = ask_agent(agent, 'Why would the lab values be summarized by month?', ['IBD'], {'kind': 'dataset', 'id': 'IBD'})
    assert result['interpretation'] == 'resource_model_answer' and result['context_dataset_ids'] == ['IBD']
    assert any(t.startswith('File › IBD monthly laboratory summary') for t in seen['titles'])
    assert result['datasets'][0]['facts'][0]['category'] == 'original'
