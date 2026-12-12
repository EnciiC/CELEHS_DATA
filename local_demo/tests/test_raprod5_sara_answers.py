"""RAPROD5 facts Sara M Sweet confirmed in December 2026: calendar lab values, data pull, first-RA dates, yh and NLP."""
import pytest
from fastapi.testclient import TestClient

from local_demo.app import app
from local_demo.clinical_guides import best_item


@pytest.fixture(scope='module')
def client():
    with TestClient(app) as c:
        yield c


def ask(client, query, previous=('MGB_RAPROD5',)):
    body = {'query': query, 'previous_dataset_ids': list(previous), 'use_llm': False}
    response = client.post('/api/chat', json=body)
    assert response.status_code == 200
    return response.json()


def test_crp_column_in_calendar_file_is_the_measured_value(client):
    result = ask(client, 'What does the crp column in monthly-crp.csv mean?')
    assert result['intro'].startswith('`crp` in `monthly-crp.csv`: Measured CRP value.')
    assert 'not a monthly mean' in result['intro']
    assert result['resources'][0]['blocks'][0]['kind'] == 'file'


def test_count_in_calendar_lab_file_counts_repeats_of_the_same_value(client):
    result = ask(client, 'What does count mean in monthly-crp.csv?')
    assert result['intro'] == ('`count` in `monthly-crp.csv`: Number of times this same value occurs for the patient '
                               'in that calendar month; otherwise 1.')


def test_calendar_lab_values_source_is_yunqing_han_extracts(client):
    result = ask(client, 'Where do the calendar lab values come from?')
    assert "Yunqing Han's lab-value extracts from September 2025" in result['intro']
    assert 'Some recent results may be missing' in result['intro']


def test_recommended_monthly_nlp_file(client):
    result = ask(client, 'Which monthly NLP file should I use?')
    assert 'Sara M Sweet recommends the calendar-month NLP_monthly.RData' in result['intro']
    brass = ask(client, 'What is the BRASS NLP file?')
    assert 'BRASS_RAPROD5_NLP_MONTHLY_data.csv is for the BRASS project only' in brass['intro']


@pytest.mark.parametrize('question', ['Who made the yh CRP files?', 'What does yh stand for?'])
def test_yh_is_yunqing_han(client, question):
    assert ask(client, question)['intro'] == \
        'The yh files were made by Yunqing Han (yh), who worked on the BWH side with Austin.'


def test_first_ra_date_file_is_on_eris_not_o2(client):
    result = ask(client, 'Is the first RA date file on O2?')
    assert result['intro'].startswith('The first-RA-date file the calendar scripts read (PROD5_1stRADate.csv) is on Eris, not O2.')
    count = ask(client, 'How many patients have a first RA date?')
    assert 'exactly one first RA date per patient, for 74,282 patients' in count['intro']


def test_calendar_files_use_the_same_pull(client):
    result = ask(client, 'Are the calendar files a new pull?')
    assert result['intro'].startswith('The calendar-month files use the same data pull as the visit files')
    assert "Vidul's 2023 pull" in result['intro']


def test_crp_versions(client):
    differ = ask(client, 'What is the difference between CRP.csv and monthly-crp.csv?')
    assert differ['intro'].startswith('Unlike CRP.csv, which summarizes values by month since the first RA diagnosis')
    assert differ['intro'].count('September 2025') == 1
    which = ask(client, 'Which CRP file should I use?')
    assert which['intro'].startswith('There are four CRP sources')  # no documented recommendation, so list the options
    standardized = ask(client, 'What is STANDARDIZED_CRP.csv?')
    assert 'STANDARDIZED_CRP.csv' in standardized['intro']


def test_open_questions_stay_out_of_displayed_text(client):
    # The CRP unit and the STANDARDIZED meaning are still unconfirmed: model notes only, never shown as facts.
    guide = client.app.state.catalog.library.entries['MGB_RAPROD5']['guide']
    shown = ' '.join(i for s in guide['sections'] for i in s['items'])
    assert 'mg/L' not in shown and 'mg/dL' not in shown
    assert any('STANDARDIZED_CRP.csv differ' in n for n in guide['model_notes'])
    assert any('unit of the crp values' in n for n in guide['model_notes'])


def test_best_item_breaks_ties_on_the_rarer_word():
    items = ['CRP.csv has CRP values by month.', 'yh is Yunqing Han.', 'CRP sources are listed.']
    assert best_item(items, 'who is yh crp') == 'yh is Yunqing Han.'


def test_calendar_nlp_count_question_stays_on_the_calendar_file(client):
    result = ask(client, 'What does the count in the calendar NLP file mean?')
    assert result['matched_sections'] and 'NLP_MONTHLY.csv' not in result['intro']
    shown = ' '.join(i for b in result['resources'][0]['blocks'] for i in b.get('items', []))
    assert 'NLP_MONTHLY.csv contains' not in shown
    recommended = ask(client, 'Which monthly NLP file should I use?')
    shown = recommended['intro'] + ' '.join(i for b in recommended['resources'][0]['blocks'] for i in b.get('items', []))
    assert shown.count('recommends') == 1
