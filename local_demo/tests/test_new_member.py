"""A new lab member's session: stay on the dataset in focus, explain terms briefly, and do not over-answer."""
import re
import pytest
from fastapi.testclient import TestClient

from local_demo.agent import trim_table
from local_demo.app import app
from local_demo.glossary import term_question
from local_demo.readme_resources import is_lab_query
from local_demo.recommend import comparison_targets


@pytest.fixture(scope='module')
def client():
    with TestClient(app) as c:
        yield c


def ask(client, query, previous=None, selection=None):
    body = {'query': query, 'previous_dataset_ids': previous or [], 'use_llm': False}
    if selection:
        body['selection'] = selection
    response = client.post('/api/chat', json=body)
    assert response.status_code == 200
    return response.json()


def session(client, questions):
    previous, selection, results = [], None, []
    for question in questions:
        result = ask(client, question, previous, selection)
        previous = result.get('context_dataset_ids') or [s['dataset']['id'] for s in result.get('datasets', [])]
        selection = result.get('selection')
        results.append(result)
    return results


def test_new_to_the_lab_is_not_a_lab_value_question(client):
    assert not is_lab_query("Hi, I just joined the lab. What data do we have?")
    assert not is_lab_query('What datasets does our lab have?')
    assert is_lab_query('What lab data do we have?') and is_lab_query('Show the lab')
    result = ask(client, "I'm new to the lab. What is the MGB Biobank data?")
    assert result['intro'] == client.app.state.catalog.library.entries['MGB_BIOBANK']['guide']['overview']
    tree = next(b['explorer'] for b in result['resources'][0]['blocks'] if b['kind'] == 'explorer')
    assert tree['focus']['item'] is None


def test_a_site_reply_picks_that_dataset_and_later_questions_stay_there(client):
    results = session(client, ["Tell me about the Alzheimer's data", 'UPMC', 'What is a CUI?', 'Is there raw data too?'])
    assert results[1]['context_dataset_ids'] == ['UPMC_AD']
    assert results[2]['intent'] == 'glossary' and results[2]['context_dataset_ids'] == ['UPMC_AD']
    assert results[2]['messages'][0] == 'General definition, not from the README.'
    assert results[3]['context_dataset_ids'] == ['UPMC_AD']


@pytest.mark.parametrize('question,terms', [
    ('What is a CUI?', ['CUI']),
    ('What is a Phecode?', ['Phecode']),
    ('What does rolled mean in rolled_Phecode_Group_Code?', ['Rolled-up codes']),
    ("What's the difference between codified and NLP data?", ['Codified data', 'NLP data']),
    ('What does SES-CD mean?', ['SES-CD']),
    ('What is EDSS?', []),                 # the MS documentation defines it
    ('What is in it?', []),
    ('What is the CRP file?', []),
    ('What are the CCP files?', []),
    ('What is BRASS?', []),
])
def test_term_questions(question, terms):
    assert term_question(question) == terms


def test_definitions_point_to_where_the_term_is_used(client):
    result = ask(client, 'What is KOMAP?', ['KDI_RA'], {'kind': 'resource', 'id': 'KDI_RA'})
    assert result['intent'] == 'glossary' and result['context_dataset_ids'] == ['KDI_RA']
    assert result['messages'][1].startswith('In KDI RA: 1,987 KOMAP-positive RA patients')
    assert result['actions'][0]['label'] == 'Back to KDI RA'
    assert client.app.state.agent.model_plan('What is KOMAP?', ['KDI_RA'], {'kind': 'resource', 'id': 'KDI_RA'}) is None


def test_a_concept_question_is_not_a_dataset_comparison(client):
    catalog = client.app.state.catalog
    assert comparison_targets(catalog, "What's the difference between codified and NLP data?") == []
    assert len(comparison_targets(catalog, 'Compare IBD and RA datasets')) >= 2


def test_access_question_says_when_the_readme_gives_no_procedure(client):
    selection = {'kind': 'resource', 'id': 'MGB_BIOBANK'}
    assert client.app.state.agent.model_plan('How do I get access?', ['MGB_BIOBANK'], selection) is None
    result = ask(client, 'How do I get access?', ['MGB_BIOBANK'], selection)
    assert result['intro'] == 'The README does not describe how to request access. SM Sweet wrote the README (September 2026).'
    shown = [i for b in result['resources'][0]['blocks'] if b['kind'] == 'bullets' for i in b['items']]
    assert any('pending DUA acceptance' in i for i in shown) and not any('SM Sweet' in i for i in shown)
    assert ask(client, 'How do I get access?', ['KDI_RA'], {'kind': 'resource', 'id': 'KDI_RA'})['intro'].startswith('KDI access is required')


def test_a_documented_column_is_explained_from_the_guide(client):
    result = ask(client, 'What is TiuDocumentSID?', ['KDI_RA'], {'kind': 'resource', 'id': 'KDI_RA'})
    assert result['intent'] == 'resource_field'
    assert result['intro'].startswith('TiuDocumentSID: Note ID') and 'Parquet' not in result['intro']
    result = ask(client, 'What is calculated_das_category?', ['KDI_RA'], {'kind': 'resource', 'id': 'KDI_RA'})
    assert 'calculated_das_category' in result['intro']


def test_a_cited_table_keeps_only_the_asked_row(client):
    fact = next(f for f in client.app.state.catalog.facts['IBD'] if 'AIPW' in f['text'])
    assert trim_table(fact, 'What is AIPW?')['text'] == '| AIPW | Augmented inverse probability weighting |'
    assert trim_table(fact, 'What does the registry contain?') is None


def test_one_sentence_overview_is_not_repeated(client):
    result = ask(client, 'What is PrimeKG?')
    text = result['resources'][0]['description']
    assert result['intro'].endswith(text) and not any(b['title'] == 'What it is' for b in result['resources'][0]['blocks'])


def test_a_named_disease_survives_a_failed_router(client):
    # Tests run with the model unreachable, so routing fails; the named disease still finds its datasets.
    body = {'query': "Tell me about the Alzheimer's data", 'previous_dataset_ids': [], 'use_llm': True}
    result = client.post('/api/chat', json=body).json()
    assert result['context_dataset_ids'] == ['MGB_AD', 'UPMC_AD']


def test_ms_contact_question_names_the_author_and_no_procedure(monkeypatch):
    import asyncio
    monkeypatch.setenv('CATALOG_PROVIDER', 'cloudflare')
    from local_demo.agent import Agent
    from local_demo.catalog import Catalog
    agent = Agent(Catalog())
    for question in ['Who should I ask for access?', 'Who is the contact?']:
        result = asyncio.run(agent.answer(question, ['MGB_MS', 'UPMC_MS'], False, None, None))
        assert result['context_dataset_ids'] == ['MGB_MS', 'UPMC_MS']
        assert result['intro'].startswith('Benet wrote the MS documentation; it does not name a separate contact')


def test_upmc_ms_raw_and_processed_locations(monkeypatch):
    import asyncio
    monkeypatch.setenv('CATALOG_PROVIDER', 'cloudflare')
    from local_demo.agent import Agent
    from local_demo.catalog import Catalog
    agent = Agent(Catalog())
    result = asyncio.run(agent.answer('Where can I find MS UPMC raw data and monthly count or any processed data?',
                                      [], False, None, None))
    assert result['intro'] == 'UPMC MS raw inputs are on O2 under `/n/data1/hsph/biostat/celehs/lab/SHARE/UPMC/MS`.'
    assert 'data_raw/data_codified/ms_obs_fact_' in result['answer'] and 'data_table/data_processed/' in result['answer']
    files = [f['location'] for s in result['datasets'] for f in s['files']]
    assert '/n/data1/hsph/biostat/celehs/lab/bef299/preprocessed_UPMC/all_ehr_calendar_month_aggregation.parquet' in files
    follow_up = asyncio.run(agent.answer('Is there raw data?', ['UPMC_MS'], False, None, None))
    assert follow_up['intro'] == result['intro']


def test_inventory_counts_the_whole_catalog(client):
    result = ask(client, 'What datasets do we have?')
    assert re.match(r'There are \d+ dataset entries\. Derived & reference data \(11 entries\)', result['intro'])


def test_a_named_file_answer_says_where_the_file_is(client):
    result = ask(client, 'Where is monthly-crp.csv and what does each column mean?', ['MGB_RAPROD5'],
                 {'kind': 'resource', 'id': 'MGB_RAPROD5'})
    assert result['intro'].startswith('`monthly-crp.csv` is in `PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/lab_values/`')


def test_ad_session_keeps_its_dataset_and_finds_sara_documented_files(client):
    results = session(client, ['Where is the MGB AD data?', 'What is the date coverage?', 'How many patients are there?',
                               'What columns are in the monthly codified file?'])
    assert all(r['context_dataset_ids'] == ['MGB_AD'] for r in results)
    assert 'not listed in the README' in results[1]['answer']
    assert ask(client, 'Who is the contact for AD data?')['intro'] == 'Sara Morini is the documented contact for MGB AD and UPMC AD.'
    survival = ask(client, 'Do we have survival outcomes for MGB AD?')
    assert 'date_first_nh_code_post_t0' in survival['answer'] and '2026-04-06' in survival['answer']
    komap = ask(client, 'Is there a KOMAP phenotype for AD?')
    assert komap['intent'] == 'file_clarification' and len(komap['actions']) == 2
    assert ask(client, 'Is there chart review for MGB AD?')['intro'].startswith('Chart review gold-standard labels (MGB AD): 100')


def test_walkthrough_answers_lead_with_the_fact(client):
    count = ask(client, 'How many patients are in each codified data type?', ['MGB_BIOBANK'],
                {'kind': 'resource', 'id': 'MGB_BIOBANK'})
    assert count['intro'].startswith('Diagnosis: 156,735 patients')
    assert ask(client, 'What AD data do we have?')['intro'] == '2 datasets match: MGB AD and UPMC AD.'
    komap = ask(client, 'Is there a KOMAP phenotype for AD?')
    assert komap['intro'].startswith("MGB AD lists 2 versions: KOMAP (Sara's), KOMAP (Shurthi's).")
