"""Keep curator-facing notes (pending, to be confirmed, open questions) out of what website users see.

The lab keeps these notes in its private review material. The public documentation files have been cleaned
with scrub(); scrub_record() applies the same rule when records are loaded, so anything added later is also
kept off the website. Labels on synthetic examples ("illustrative period, not established source coverage")
are left alone, because they tell users the rows are fake.
"""
from __future__ import annotations

import re

UNCONFIRMED = re.compile(
    r'to be confirmed|\bconfirm (?:the|with|whether|which|its)\b|\bpending\b|'
    r'not (?:yet )?(?:been )?established|open question|curator question|\bTBD\b|_{4,}|'
    r'to be supplied|not (?:yet )?(?:been )?supplied', re.I)
# Type cells that only say a value is missing ("Pending", "Not supplied", "Numeric format not supplied").
PLACEHOLDER_TYPE = re.compile(r'\s*(?:pending|not supplied|[\w ]*format not supplied)\s*', re.I)
SENTENCE = re.compile(r'(?<=[.!?])\s+(?=[A-Z`*(])')


def scrub_sentences(text):
    """Remove unconfirmed sentences and clauses from one line of prose."""
    kept = []
    for sentence in SENTENCE.split(text):
        clauses = [c for c in sentence.split('; ') if not UNCONFIRMED.search(c)]
        if clauses:
            part = '; '.join(clauses).rstrip()
            if re.search(r':\s*$', part):  # a label left without its value
                continue
            kept.append(part if part.endswith(('.', '!', '?')) else part + '.')
    return ' '.join(kept)


def scrub_cell(cell):
    stripped = cell.strip()
    if PLACEHOLDER_TYPE.fullmatch(stripped):
        return ''
    return scrub_sentences(stripped) if UNCONFIRMED.search(stripped) else stripped


def scrub(text):
    """Drop unconfirmed sentences, clauses and table-cell notes; code blocks are left as written."""
    if not isinstance(text, str) or not UNCONFIRMED.search(text):
        return text
    out, in_code = [], False
    for line in text.split('\n'):
        stripped = line.strip()
        if stripped.startswith('```'):
            in_code = not in_code
            out.append(line)
            continue
        if in_code:
            out.append(line)
        elif stripped.startswith('|'):
            cells = stripped.strip('|').split('|')
            out.append('| ' + ' | '.join(scrub_cell(c) for c in cells) + ' |' if UNCONFIRMED.search(stripped) else line)
        elif UNCONFIRMED.search(line):
            cleaned = scrub_sentences(stripped)
            if cleaned:
                out.append(line[:len(line) - len(line.lstrip())] + cleaned)
        else:
            out.append(line)
    result = '\n'.join(out)
    return re.sub(r'\n{3,}', '\n\n', result)


def _columns(rows):
    for row in rows or []:
        for key in ('Meaning', 'meaning', 'description'):
            if key in row:
                row[key] = scrub(row[key])
        for key in ('Type', 'type', 'Source R class', 'demo_type', 'Demo type'):
            if isinstance(row.get(key), str) and PLACEHOLDER_TYPE.fullmatch(row[key]):
                row[key] = ''


def _items(items):
    for item in items or []:
        if isinstance(item, dict):
            for key in ('description', 'row_meaning'):
                if key in item:
                    item[key] = scrub(item[key])
            _columns(item.get('column_descriptions'))


def scrub_record(record):
    """Clean a dataset record in place before facts, documents and browse views are built from it."""
    _columns(record.get('column_descriptions'))
    for file in (record.get('schema') or {}).get('files', []):
        _columns(file.get('columns'))
    _items(record.get('resources'))
    _items(record.get('documented_files'))
    for topic in record.get('readme_topics', []):
        topic['description'] = scrub(topic.get('description'))
        _items(topic.get('files'))
        for blocks in (topic.get('prepared_views') or {}).values():
            for block in blocks:
                if isinstance(block, dict) and 'text' in block:
                    block['text'] = scrub(block['text'])
    tracker = record.get('tracker_source')
    if tracker and tracker.get('fields'):
        tracker['fields'] = [f for f in tracker['fields']
                             if not re.fullmatch(r'\s*not documented\s*', str(f.get('value', '')), re.I)]
    return record
