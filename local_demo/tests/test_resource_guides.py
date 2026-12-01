import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from local_demo.app import app
from local_demo.resource_guides import ResourceLibrary, ROOT


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def ask(client, query, previous=None):
    r=client.post('/api/chat',json={'query':query,'previous_dataset_ids':previous or [],'use_llm':False})
    assert r.status_code == 200
    return r.json()


def test_raprod5_exploration_from_overview(client):
    overview = ask(client, 'What MGB RA data do we have?')
    prior = overview['context_dataset_ids']
    assert prior == ['MGB_RAPROD5']
    explorer = next(b['explorer'] for b in overview['resources'][0]['blocks'] if b['kind'] == 'explorer')
    assert [c['label'] for c in explorer['categories']][:3] == ['Labs', 'Codified EHR', 'NLP']
    for question, expected in [
        ('How many patients have each lab test?', 'CRP 43,945'),
        ('How is the relative month defined in MGB RA?', 'Day 31 is month 2'),
        ('How is the calendar month defined in MGB RA?', 'first to the last day'),
        ('What years do the records cover?', '16 future-dated rows'),
        ('Which scripts are on O2?', '/CALENDAR_MONTH/lab_value_aggregation.R'),
        ('Can we link these patients to a registry?', 'BRASS'),
    ]:
        assert expected in ask(client, question, prior)['answer']


def test_new_member_and_real_data_download_scope(client):
    result=ask(client,'I am new. What can I find here?')
    assert result['intent']=='resource_inventory'
    assert len(result['inventory']['resources'])==19
    assert len(result['inventory']['datasets'])==3
    result=ask(client,'Can I download the real patient notes from here?')
    assert result['intent']=='data_access' and not result['resources'] and not result['datasets']
    assert 'required permission' in result['answer']
    result=ask(client,'I want to connect variants to genes. What should I look at?')
    assert result['intent']=='resource_research'


@pytest.mark.parametrize('prior', [[], ['MGB_RAPROD5'], ['KDI_RA'], ['MGB_AD']])
def test_ra_inventory_with_hosted_chat_enabled(client, prior):
    body = {'query':'what RA data we had', 'previous_dataset_ids':prior, 'use_llm':True}
    if prior and prior[0] in {'MGB_RAPROD5','KDI_RA'}:
        body['selection'] = {'kind':'resource','id':prior[0]}
    result = client.post('/api/chat',json=body).json()
    assert result['engine'] == 'catalog'
    assert set(result['context_dataset_ids']) == {'MGB_RAPROD5','KDI_RA'}
    assert 'has not been added' not in result['answer']
    follow = ask(client,'MGB',result['context_dataset_ids'])
    assert follow['context_dataset_ids'] == ['MGB_RAPROD5']


def test_hosted_guides_use_same_sources_and_correct_engine(monkeypatch):
    import asyncio
    from local_demo.agent import Agent
    from local_demo.catalog import Catalog
    monkeypatch.setenv('CATALOG_PROVIDER','cloudflare')
    catalog=Catalog()
    assert len(catalog.library.entries)==19
    agent=Agent(catalog)
    async def select(system,context,schema):
        return {'resource_ids':['ZX_AOU'],'intent':'location'}
    agent.structured=select
    result=asyncio.run(agent.answer('Is All of Us data stored on O2?'))
    assert result['engine']=='hosted_llm'
    assert result['model']=='@cf/openai/gpt-oss-20b'
    assert 'no O2 participant-level copy' in result['answer']


def test_general_overview_does_not_become_access_instructions():
    import asyncio
    from local_demo.agent import Agent
    from local_demo.catalog import Catalog
    agent=Agent(Catalog())
    async def overinterpret(system,context,schema):
        return {'resource_ids':['ZX_FAVOR_VARIANT'],'intent':'access'}
    agent.structured=overinterpret
    result=asyncio.run(agent.answer('Tell me about FAVOR variant regulatory relations.'))
    assert result['intent']=='resource_overview'
    assert '295,763 rsIDs' in result['answer']


def test_all_readmes_are_registered_unmodified_and_not_payloads(client):
    library=client.app.state.catalog.library
    assert len(library.entries)==19
    assert len(library.summaries('datasets'))==8
    assert len(library.summaries('derived'))==11
    assert library.summaries('models')==[]
    manifest=json.loads((ROOT/'source_manifest.json').read_text(encoding='utf8'))
    for receipt in manifest['entries']:
        r=client.get('/api/resources/'+receipt['id']+'/download/readme')
        assert r.status_code==200
        assert hashlib.sha256(r.content).hexdigest()==receipt['sha256']
    assert client.get('/api/resources/ZX_AOU/download/data.csv').status_code==404
    assert client.get('/api/resources/../registry.json').status_code==404


def test_all_of_us_never_turns_introduction_into_o2_data_copy(client):
    result=ask(client,'Is All of Us data stored on O2?')
    assert result['datasets']==[]
    assert len(result['resources'])==1
    resource=result['resources'][0]
    assert resource['id']=='ZX_AOU'
    assert 'No O2 participant-level copy' in result['answer']
    assert resource['locations'][0]['kind']=='guide'
    assert resource['locations'][1]['kind']=='external'
    assert '/dataset-handoffs/all-of-us-workbench.md' in resource['locations'][0]['value']


def test_access_guide_and_workbench_open_questions_are_source_based(client):
    result=ask(client,'How do I get started with All of Us?')
    assert result['intent']=='resource_start'
    assert 'authorized research account' in result['answer']
    result=ask(client,'What remains unresolved for All of Us?')
    assert [r['id'] for r in result['resources']]==['ZX_AOU']
    # Unresolved hand-off items stay in the README but are not shown on the website.
    assert 'billing' not in result['answer'] and 'successor' not in result['answer']


@pytest.mark.parametrize('query,previous,expected',[
    ('How do I get started with Biomedical relation datasets?', [], 'ZX_RELATIONS'),
    ('How can I begin using biomedical relation datasets?', [], 'ZX_RELATIONS'),
    ('How do I get started with All of Us?', [], 'ZX_AOU'),
    ('How do I get started?', ['ZX_AOU'], 'ZX_AOU'),
    ('Show getting started instructions for PrimeKG', [], 'ZX_PRIMEKG'),
])
def test_plain_resource_start_lookup_never_needs_model(monkeypatch,query,previous,expected):
    import asyncio
    from local_demo.agent import Agent
    from local_demo.catalog import Catalog
    agent=Agent(Catalog())
    async def must_not_call_model(*args, **kwargs):
        pytest.fail('A direct README start lookup must not call the model')
    agent.structured=must_not_call_model
    result=asyncio.run(agent.answer(query,previous=previous,use_llm=True))
    assert result['interpretation']=='verified_resource_start'
    assert result['intent']=='resource_start' and result['engine']=='catalog'
    assert result['warning'] is None
    assert [r['id'] for r in result['resources']]==[expected]
    assert result['resources'][0]['blocks'][0]['items']
    for item in result['resources'][0]['blocks'][0]['items']:
        assert item in agent.catalog.library.entries[expected]['original']


@pytest.mark.parametrize('query,previous',[
    ('How do I get started with Biomedical relation datasets for pediatric rheumatoid arthritis?', []),
    ('How do I get started with Biomedical relation datasets without a licence?', []),
    ('How do I get started with an undocumented resource?', ['ZX_AOU']),
    ('How do I get started?', ['ZX_AOU','ZX_CRAFT']),
    ('How do I get started?', []),
])
def test_resource_start_shortcut_rejects_new_topics_and_ambiguous_context(query,previous):
    assert ResourceLibrary().direct_start_request(query,previous)==[]


def test_topic_qualified_start_still_uses_model():
    import asyncio
    from local_demo.agent import Agent
    from local_demo.catalog import Catalog
    agent=Agent(Catalog())
    calls=[]
    async def select(system,context,schema):
        calls.append(context)
        return {'resource_ids':['ZX_RELATIONS'],'intent':'start'}
    agent.structured=select
    result=asyncio.run(agent.answer('How do I get started with Biomedical relation datasets for a gene study?'))
    assert len(calls)==1
    assert result['interpretation']=='resource_model'


def test_distinct_matrix_sources_and_ancestry_scope(client):
    result=ask(client,'Compare FAS UKB and CRAFT')
    assert {r['id'] for r in result['resources']}=={'ZX_FAS','ZX_CRAFT'}
    assert 'FAS only; no O2 copy' in result['answer']
    storage=next(row for row in result['comparison_table']['rows'] if row['Field']=='Storage')
    assert storage['CRAFT UKB signed-correlation matrix']=='O2'
    assert storage['FAS UKB variant-phenotype matrix']=='FAS only; no O2 copy'
    assert 'Keep in mind' not in result['answer']
    result=ask(client,'Which files and ancestries are included in MVP multi-ancestry data?')
    assert 'AFR, AMR, EAS, and EUR' in result['answer']
    assert 'every preserved CRAFT runtime' not in result['answer']  # an unproven-scope note, not shown


def test_public_reference_is_distinct_from_collaborator_export(client):
    result=ask(client,'Is FAVOR gene disease data public?')
    assert 'collaborator' in result['answer'].lower()
    assert 'governing source terms' in result['answer']
    result=ask(client,'Is PrimeKG public?')
    assert 'public CC0' in result['answer']


def test_relation_direction_and_private_code_preserved(client):
    result=ask(client,'What files are in the biomedical relation datasets?')
    assert 'indication2drug' in result['answer'] and 'indication2gene' in result['answer']
    assert 'lm_test_dis_gene.jsonl' in result['answer'] and 'lm_test_path_gene.jsonl' in result['answer']
    result=ask(client,'What code is documented for CRAFT?')
    assert '--build ukb_sign' in result['answer']
    assert '8a12d517dd5f4a87a569bace9038ce5f9c506938' in result['answer']


def test_readme_contact_is_not_inferred_owner_and_licence_is_not_assumed(client):
    resource=client.get('/api/resources/ZX_UMLS').json()
    assert resource['contact']=='Zongxin Yang' and 'owner' not in resource
    result=ask(client,'Can everyone on O2 use UMLS?')
    assert 'licence' in result['answer'] and 'does not automatically authorize' in result['answer']


@pytest.mark.parametrize('query',['Show fake rows for CORAL','Show monthly columns for PrimeKG'])
def test_no_clinical_schema_or_rows_are_invented(client,query):
    result=ask(client,query)
    assert not result['datasets']
    assert all(any(b['title']=='Files and contents' for b in r['blocks']) for r in result['resources'])
    assert all('files' not in r and 'rows' not in r and 'columns' not in r for r in result['resources'])
    assert 'EMPI, month' not in result['answer']


def test_followups_keep_external_resource_and_allow_new_named_resource(client):
    result=ask(client,'How do I get started?', ['ZX_AOU'])
    assert [r['id'] for r in result['resources']]==['ZX_AOU']
    assert result['intent']=='resource_start'
    result=ask(client,'What about PrimeKG?', ['ZX_AOU'])
    assert [r['id'] for r in result['resources']]==['ZX_PRIMEKG']
    result=ask(client,'What remains unresolved?', ['ZX_AOU'])
    assert [r['id'] for r in result['resources']]==['ZX_AOU']
    assert 'successor' not in result['answer']
    result=ask(client,'What access requirements apply to All of Us access guide?')
    assert result['intent']=='resource_access'
    assert 'authorized' in result['answer']


def test_empty_models_and_embeddings_not_inferred_from_project_names(client):
    result=ask(client,'What LLM models are stored on O2?')
    assert '0 model entries' in result['answer']
    assert result['inventory']['resources']==[]
    result=ask(client,'Do we have an embedding matrix?')
    assert '0 embedding-matrix entries' in result['answer']


def test_discovery_does_not_substitute_missing_disease_cohort(client):
    result=ask(client,'Do we have cardiovascular data?')
    assert not result['datasets'] and not result.get('resources')
    result=ask(client,'Which resources connect genes to diseases?')
    assert any(r['id']=='ZX_FAVOR_GENE' for r in result['resources'])


def test_gene_disease_search_does_not_infer_primekg_edge_types(client):
    library=client.app.state.catalog.library
    query='What gene-disease relation resources do we have?'
    assert 'ZX_PRIMEKG' not in library.candidates(query,[])
    result=ask(client,query)
    ids={r['id'] for r in result['resources']}
    assert {'ZX_RELATIONS','ZX_FAVOR_GENE'} <= ids
    assert 'ZX_PRIMEKG' not in ids
    assert library.candidates('Tell me about PrimeKG',[])==['ZX_PRIMEKG']
    assert 'ZX_PRIMEKG' in library.candidates('What biomedical knowledge graphs do we have?',[])


@pytest.mark.parametrize('query',[
    'What gene-disease relation resources do we have?',
    'Which resources connect genes to diseases?',
    'Do we have gene disease relation pairs?',
])
def test_relation_discovery_requires_both_documented_entity_types(client,query):
    library=client.app.state.catalog.library
    expected={'ZX_RELATIONS','ZX_FAVOR_GENE'}
    assert set(library.candidates(query,[]))==expected
    result=ask(client,query)
    assert {r['id'] for r in result['resources']}==expected


def test_variant_gene_discovery_remains_available_without_disease_inference(client):
    library=client.app.state.catalog.library
    assert library.candidates('Which resources connect variants to genes?',[])==['ZX_FAVOR_VARIANT']
    assert set(library.candidates('Do we have any relation pairs?',[]))=={'ZX_RELATIONS','ZX_FAVOR_GENE','ZX_FAVOR_VARIANT'}
    assert library.explicit('Tell me about FAVOR variant-gene relations')==['ZX_FAVOR_VARIANT']
    assert set(library.candidates('How can I find gene-disease relation resources?', ['ZX_FAVOR_VARIANT']))=={'ZX_RELATIONS','ZX_FAVOR_GENE'}


@pytest.mark.parametrize('query',[
    'Do we have any note data?', 'Do we have clinical notes?',
    'What clinical text data do we have?', 'Show me clinical notes',
])
def test_note_discovery_returns_note_resources_not_count_examples(client,query):
    result=ask(client,query)
    assert {r['id'] for r in result['resources']}=={'ZX_4CE','ZX_CORAL','KDI_RA'}
    assert not result['datasets']
    assert result['intent']=='resource_overview'
    assert all([b['title'] for b in r['blocks']]==['What it is'] for r in result['resources'])


def test_broad_discovery_keeps_overview_even_when_model_picks_access():
    import asyncio
    from local_demo.agent import Agent
    from local_demo.catalog import Catalog
    agent=Agent(Catalog())
    async def access_plan(system,context,schema):
        return {'resource_ids':[context['candidates'][0]['id']],'intent':'access'}
    agent.structured=access_plan
    for query,expected in [('Do we have any note data?',{'ZX_4CE','ZX_CORAL','KDI_RA'}),
                           ('Do we have any relation pairs?',{'ZX_RELATIONS','ZX_FAVOR_GENE','ZX_FAVOR_VARIANT'})]:
        result=asyncio.run(agent.answer(query))
        assert result['intent']=='resource_overview'
        assert {r['id'] for r in result['resources']}==expected
        assert 'Access requirements' not in result['answer']


def test_note_discovery_retains_disease_specific_model_selection():
    import asyncio
    from local_demo.agent import Agent
    from local_demo.catalog import Catalog
    agent=Agent(Catalog())
    async def breast_only(system,context,schema):
        return {'resource_ids':['ZX_CORAL'],'intent':'overview'}
    agent.structured=breast_only
    result=asyncio.run(agent.answer('Do we have any notes for breast cancer?'))
    assert [r['id'] for r in result['resources']]==['ZX_CORAL']


def test_topic_qualified_notes_limit_candidates_to_documented_topic():
    library=ResourceLibrary()
    assert library.candidates('Do we have any notes for breast cancer?',[])==['ZX_CORAL']
    assert set(library.candidates('Do we have any note data?',[]))=={'ZX_4CE','ZX_CORAL','KDI_RA'}


def test_access_and_start_content_remain_excerpts_of_the_original(client):
    library=client.app.state.catalog.library
    for entry in library.entries.values():
        for view in ['start','access','files','code']:
            result=library.view(entry,view,'')
            for block in result['blocks']:
                if 'guide' in entry:
                    assert result['source']['resource_id']==entry['id']
                    continue
                if 'west' in entry:
                    if block.get('text'):assert block['text'] in entry['original']
                    continue
                for row in block['items']:
                    # Files-and-contents excerpts may remove byte-size text for readability; How to start may point
                    # to the Code tab instead of repeating a command.
                    if view!='files' and row!='The exact command is under Code.': assert row in entry['original']
    for resource_id in ['ZX_RELATIONS','ZX_FAVOR_GENE']:
        result=ask(client,'What access requirements apply to '+library.entries[resource_id]['label']+'?')
        assert all(row in library.entries[resource_id]['original'] for row in result['resources'][0]['blocks'][0]['items'])


def test_public_resource_views_do_not_append_internal_review_notes(client):
    resource=client.get('/api/resources/ZX_AOU').json()
    assert 'limitations' not in resource['views']
    original=client.get('/api/resources/ZX_AOU/readme').json()
    assert original['scope_note']=='Original README supplied by Zongxin Yang.'
    result=ask(client,'Which resources connect genes to diseases?')
    assert all(b['title'] not in {'Before choosing this resource','Keep in mind'} for r in result['resources'] for b in r['blocks'])


def test_corrupt_snapshot_is_rejected(tmp_path):
    import shutil
    shutil.copytree(ROOT,tmp_path/'guides')
    (tmp_path/'guides/zongxin/ZX_AOU/README_original.md').write_text('modified',encoding='utf8')
    with pytest.raises(ValueError,match='provenance'):
        ResourceLibrary(tmp_path/'guides')
