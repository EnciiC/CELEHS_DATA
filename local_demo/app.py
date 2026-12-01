from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Annotated, Literal
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .agent import Agent
from .catalog import Catalog, PROJECT, INPUT, original_html
from .notes import short_notes
from .presentation import file_views
from .hosting import Hosting, ChatLimits


@asynccontextmanager
async def lifespan(app):
    app.state.hosting = Hosting.from_env()
    app.state.chat_limits = ChatLimits()
    app.state.catalog = Catalog()
    app.state.agent = Agent(app.state.catalog)
    yield


app = FastAPI(title="CELEHS Dataset Demo API", version="0.1.0", lifespan=lifespan,
              docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(Hosting.from_env().hosts))


@app.middleware("http")
async def local_origin(request: Request, call_next):
    hosting = request.app.state.hosting
    if request.method == "POST":
        if request.headers.get("origin") not in hosting.origins | {None}:
            return JSONResponse({"detail": "This API accepts same-origin requests only"}, status_code=403)
        # Bound JSON bodies, including chunked requests, before Pydantic parses them.
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 16384:
                return JSONResponse({"detail": "Request is too large"}, status_code=413)
        request._body = bytes(body)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
    response.headers["X-Frame-Options"] = "DENY"
    if hosting.public:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


def record(request, dataset_id):
    item = request.app.state.catalog.records.get(dataset_id)
    if item is None: raise HTTPException(404, "Unknown dataset")
    return item


@app.get("/api/health")
async def health(request: Request):
    status = await request.app.state.agent.status()
    return {"status": "ok", "datasets": len(request.app.state.catalog.records), "local_only": not request.app.state.hosting.public,
            "model": status, 'resource_guides':len(request.app.state.catalog.library.entries)}


@app.get('/api/inventory')
def inventory(request: Request):
    catalog = request.app.state.catalog
    return {'datasets':catalog.summaries(), 'resources':catalog.library.summaries(),
            'categories':[{'id':'datasets','label':'Datasets'},
                          {'id':'derived','label':'Derived & reference data'}, {'id':'models','label':'Models'}]}


def resource_record(request, resource_id):
    entry = request.app.state.catalog.library.entries.get(resource_id)
    if entry is None: raise HTTPException(404, 'Unknown resource')
    return entry


@app.get('/api/resources')
def resources(request: Request):
    return {'resources':request.app.state.catalog.library.summaries()}


@app.get('/api/resources/{resource_id}')
def resource_detail(resource_id: str, request: Request):
    entry = resource_record(request, resource_id)
    library = request.app.state.catalog.library
    return {**library.summary(entry), 'locations':entry['locations'],
            'views':{key:library.view(entry, key, '')['blocks'] for key in
                     ['overview','start','files','access','code','columns','samples']},
            'source':library.source(entry), 'sha256':entry['sha256'], 'documentation_only':True}


@app.get('/api/resources/{resource_id}/readme')
def resource_readme(resource_id: str, request: Request):
    entry = resource_record(request, resource_id)
    return {'text':entry['original'], 'html':None, 'title':entry['original_filename'],
            'display_format':'west_txt' if 'west' in entry else 'markdown',
            'scope_note':f"Original README supplied by {entry['contact']}."}


@app.get('/api/resources/{resource_id}/download/readme')
def resource_download(resource_id: str, request: Request):
    entry = resource_record(request, resource_id)
    return FileResponse(entry['source_path'], filename=entry['original_filename'], media_type='text/markdown; charset=utf-8')


@app.get("/docs", include_in_schema=False)
def api_docs():
    # Self-contained local guide; no CDN scripts are needed during the demo.
    return FileResponse(PROJECT / "local_demo" / "static" / "api.html")


@app.get("/api/datasets")
def datasets(request: Request, q: str = ""):
    catalog = request.app.state.catalog
    ids = catalog.find(q) if q.strip() else list(catalog.records)
    return {"datasets": [catalog.summary(catalog.records[i]) for i in ids], "total": len(ids)}


@app.get("/api/datasets/{dataset_id}")
def detail(dataset_id: str, request: Request):
    r = record(request, dataset_id)
    from .single_files import file_inventory
    file_selections={key:{'kind':'file','id':item['id']} for item in file_inventory(request.app.state.catalog)
                     if item['clinical'] and item['parent']==dataset_id
                     for key in [item['card'].get('file'),item['card'].get('id')] if key}
    return {**r, "documents": [
        *([] if r.get('documentation_only') else [
            {"kind": "notes", "label": "Dataset notes", "url": f"/api/datasets/{dataset_id}/readme/notes"},
            {"kind": "synthetic", "label": "How the fake data were made", "url": f"/api/datasets/{dataset_id}/readme/synthetic"}]),
        *r.get('original_documents', []),
        *([{"kind":"tracker", "label":"Spreadsheet entry", "url":f"/api/datasets/{dataset_id}/readme/tracker"}] if r.get('tracker_source') else [])],
        "synthetic_only": True, "file_details": file_views(r, '', 'browse'), 'file_selections':file_selections}


@app.get("/api/datasets/{dataset_id}/readme/{kind}")
def readme(dataset_id: str, kind: str, request: Request, files: str = Query(default='', max_length=1800)):
    r = record(request, dataset_id)
    if kind == 'notes':
        if r.get('documentation_only'):
            raise HTTPException(404, 'Use the registered dataset documentation')
        requested = files.split(',') if files else None
        if requested and any(f not in {item['file'] for item in r['files']} for f in requested):
            raise HTTPException(422, 'Unknown file for dataset notes')
        return {'dataset_id': dataset_id, 'kind': kind, 'text': short_notes(r, requested), 'html': None, 'scope_note': None}
    allowed = {"catalog", "synthetic", "original", "original_section", "tracker"} | {
        doc['kind'] for doc in r.get('original_readmes', [])}
    if kind not in allowed or kind not in request.app.state.catalog.documents[dataset_id]:
        raise HTTPException(404, "Unknown document")
    return {"dataset_id": dataset_id, "kind": kind,
            "text": request.app.state.catalog.documents[dataset_id][kind],
            "html": original_html(INPUT / dataset_id / "README_original.docx") if kind == "original" else None,
            "title": next((doc['label'] for doc in r.get('original_documents', []) if doc['kind'] == kind), None),
            "scope_note": None, **({'report_url': r['cohort_report_url']} if kind == 'ms_report' and r.get('cohort_report_url') else {})}


@app.get('/api/datasets/{dataset_id}/cohort-report')
def cohort_report(dataset_id: str, request: Request):
    r = record(request, dataset_id)
    if request.app.state.hosting.public or not r.get('cohort_report_url'):
        raise HTTPException(404, 'No local cohort report registered')
    path = request.app.state.catalog.downloadable(dataset_id, 'cohort_report.html')
    return FileResponse(path, media_type='text/html; charset=utf-8', headers={
        'Content-Security-Policy': "sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"})


@app.get("/api/datasets/{dataset_id}/schema")
def schema(dataset_id: str, request: Request):
    return record(request, dataset_id)["schema"]


@app.get("/api/datasets/{dataset_id}/files/{filename}/preview")
def preview(dataset_id: str, filename: str, request: Request, limit: int = Query(default=10, ge=1, le=50)):
    r = record(request, dataset_id)
    registered = next((f for f in r["files"] if f["file"] == filename), None)
    if not registered: raise HTTPException(404, "Only registered synthetic data files can be previewed")
    path = request.app.state.catalog.downloadable(dataset_id, filename)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = []
        for row in reader:
            rows.append(row)
            if len(rows) >= limit: break
    return {"filename": filename, "synthetic": True, "columns": registered["columns"], "rows": rows,
            "total_rows": registered["rows"], "note": "Generated demo records; not real patient data."}


@app.get("/api/datasets/{dataset_id}/download/{filename}")
def download(dataset_id: str, filename: str, request: Request):
    r = record(request, dataset_id)
    if filename == 'column_dictionary.csv':
        # Export the same English display copy, not the bilingual source bytes.
        # A UTF-8 BOM also helps Excel recognize punctuation and symbols correctly.
        rows = r['column_descriptions']
        output = io.StringIO(newline='')
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        return Response(output.getvalue().encode('utf-8-sig'), media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition':'attachment; filename="column_dictionary.csv"'})
    try: path = request.app.state.catalog.downloadable(dataset_id, filename)
    except ValueError: raise HTTPException(404, "File is not an approved demo download")
    return FileResponse(path, filename=filename)


class Selection(BaseModel):
    kind: Literal['file','dataset','resource','topic','choices','comparison']
    id: str | None = Field(default=None,max_length=160)
    ids: list[str] = Field(default_factory=list,max_length=19)
    view: str | None = Field(default=None,max_length=40)
    levels: list[Literal['raw','daily','monthly']] = Field(default_factory=list,max_length=3)
    data_kinds: list[Literal['codified','nlp']] = Field(default_factory=list,max_length=2)


class Question(BaseModel):
    query: str = Field(min_length=1, max_length=1500)
    previous_dataset_ids: list[str] = Field(default_factory=list, max_length=19)
    use_llm: bool = True
    pending_topic: str | None = Field(default=None, max_length=80)
    selection: Selection | None = None
    # Recent turns ("Q: ... A: ..."), so the model can resolve "that" or "this" in a follow-up.
    history: list[Annotated[str, Field(max_length=600)]] = Field(default_factory=list, max_length=4)
    # If the question would get a model-written answer, return the documented answer now (model_followup=True)
    # and let the browser ask again with defer_model=False for the slower checked answer.
    defer_model: bool = False


class ComparisonRequest(BaseModel):
    entity_ids: list[str] = Field(min_length=2,max_length=4)
    field: Literal['overview','columns','location','counts','dates','access','code'] = 'overview'


@app.get('/api/comparison-options')
def comparison_options(request: Request):
    from .compare_resources import entities
    options=[]
    for e in entities(request.app.state.catalog).values():
        label=e['name'];group='Datasets and resources'
        if e['kind']=='file':
            item=e['item'];group=item['label']+' — files and folders';label=item['name']
            location=item.get('card',{}).get('location') or item.get('location') or ''
            parts=location.replace('\\','/').rstrip('/').rsplit('/',2)
            if len(parts)>1: label+=' — '+parts[-2]
        options.append({'id':e['id'],'label':label,'group':group})
    return {'options':options}


@app.post('/api/compare')
def compare_from_selection(body: ComparisonRequest, request: Request):
    from .compare_resources import entities,comparison_answer
    catalog=request.app.state.catalog
    index=entities(catalog)
    if len(set(body.entity_ids))!=len(body.entity_ids): raise HTTPException(422,'Choose different comparison targets')
    if any(key not in index for key in body.entity_ids): raise HTTPException(422,'Unknown comparison target')
    query={'overview':'Tell me more','columns':'What about the columns?','location':'What about storage?',
           'counts':'What about patient counts?','dates':'What about dates?','access':'What about access?',
           'code':'What about code?'}[body.field]
    result=comparison_answer(catalog,query,{'kind':'comparison','ids':body.entity_ids})
    result['query']='Compare '+' and '.join(index[key]['name'] for key in body.entity_ids)
    return result


@app.post("/api/chat")
@app.post("/api/search")
async def chat(question: Question, request: Request):
    query = question.query.strip()
    if not query: raise HTTPException(422, "Enter a question")
    agent = request.app.state.agent
    selection = question.selection.model_dump(exclude_none=True) if question.selection else None
    model_ready = question.use_llm and (not request.app.state.hosting.public or bool(agent.cloud and agent.cloud.ready))
    if question.defer_model and model_ready and agent.model_plan(query, question.previous_dataset_ids, selection):
        # Documented answer first (no model call, so outside the chat rate limit); the browser fetches the model answer next.
        result = await agent.answer(query, question.previous_dataset_ids, False, question.pending_topic, selection,
                                    history=question.history)
        result['model_followup'] = True
        result['warning'] = None
        return result
    if request.app.state.hosting.public:
        # Chat can remain source-only during setup; no paid calls until both switches are on.
        use_llm = question.use_llm and bool(agent.cloud and agent.cloud.ready)
        async with request.app.state.chat_limits.slot():
            result = await agent.answer(query, question.previous_dataset_ids, use_llm, question.pending_topic,
                                        question.selection.model_dump(exclude_none=True) if question.selection else None, history=question.history)
        if result.get('engine') == 'local_llm':
            result['engine'] = 'hosted_llm'
        if question.use_llm and not use_llm and result.get('intent') != 'registry_scope' and not (result['engine'] == 'catalog' and (
            any(key.endswith('_MS') for key in result.get('context_dataset_ids', [])) or
            result.get('interpretation') == 'verified_ms_documentation')):
            result['warning'] = 'Hosted chat is paused. This answer uses saved documentation; you can also browse datasets.'
        return result
    return await agent.answer(query, question.previous_dataset_ids, question.use_llm, question.pending_topic,
                              question.selection.model_dump(exclude_none=True) if question.selection else None, history=question.history)


@app.post('/api/lookup')
async def documentation_lookup(question: Question, request: Request):
    """Read-only documentation lookup; this endpoint never invokes a model."""
    query=question.query.strip()
    if not query: raise HTTPException(422,'Enter a question')
    return await request.app.state.agent.answer(query,question.previous_dataset_ids,False,question.pending_topic,
        question.selection.model_dump(exclude_none=True) if question.selection else None)


@app.post("/api/catalog/reload")
def reload_catalog(request: Request):
    if request.app.state.hosting.public:
        raise HTTPException(403, "Update the source repository and redeploy to refresh public documentation")
    request.app.state.catalog.rebuild()
    from .resource_guides import ResourceLibrary
    request.app.state.catalog.library = ResourceLibrary()
    return {"datasets": request.app.state.catalog.summaries(), "status": "reloaded"}


app.mount("/", StaticFiles(directory=PROJECT / "local_demo" / "static", html=True), name="web")

