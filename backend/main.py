"""Single-worker FastAPI service. Each application has immutable source documents."""
from contextlib import asynccontextmanager
from datetime import date, datetime
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import os
from pathlib import Path
from secrets import compare_digest
from tempfile import NamedTemporaryFile
from threading import RLock
from typing import Literal
from uuid import UUID, uuid4

import pymupdf
from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse

from llm_extraction.extraction import extract_statement
from parsing.parsing import parse_documents
from . import dashboard
from .review_io import parse_date
from .reviews import Form, describe, validate

ROOT = Path(__file__).resolve().parents[1]
Kind = Literal['bs', 'pl', 'cf']
KINDS = ('bs', 'pl', 'cf')
MAX_BYTES = 25 * 1024 * 1024
log = logging.getLogger('creditpilot')


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(data, bytes):
        data = json.dumps(data, indent=2).encode()
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        file.write(data)
    Path(file.name).replace(path)


def status(root):
    return json.loads((root / 'status.json').read_bytes())


def markdown_ready(root, kind):
    path = root / 'parsed_md' / f'{kind}.md'
    return path.is_file() and path.stat().st_size > 0


def extraction_file(root, kind):
    return root / 'extracted_json' / f'{kind}.json'


def job(root, kind):
    path = root / 'jobs' / f'{kind}.json'
    state = json.loads(path.read_bytes()) if path.exists() else {'stage': 'idle'}
    state['available'] = extraction_file(root, kind).is_file()
    state['markdown'] = markdown_ready(root, kind)
    return state


def process(root, data):
    try:
        write(root / 'status.json', {'stage': 'parsing'})
        parse_documents(data, root)
        if not all(markdown_ready(root, k) for k in KINDS):
            raise ValueError('Missing Markdown')
        write(root / 'status.json', {'stage': 'review'})
    except Exception as exc:
        log.error('Application %s failed parsing (%s)', root.name, type(exc).__name__)
        write(root / 'status.json', {'stage': 'failed', 'error': 'Markdown conversion failed. Check the PDFs and retry.'})


def run_extraction(root, kind):
    path = root / 'jobs' / f'{kind}.json'
    write(path, {'stage': 'running'})
    try:
        extract_statement(root, kind)
        describe(root, kind)
    except Exception as exc:
        # Avoid logging model output or financial data.
        code = getattr(exc, 'status_code', None)
        detail = f'HTTP {code}' if code else type(exc).__name__
        log.error('Application %s failed extracting %s (%s)', root.name, kind, detail)
        write(path, {'stage': 'failed', 'error': f'{kind.upper()} extraction failed ({detail}).'})
    else:
        write(path, {'stage': 'complete'})


def application_summary(root, data):
    """Prefer reviewer-confirmed metadata, then fall back to partial extractions."""
    source = data / root.name / 'bs.pdf'
    uploaded = datetime.fromtimestamp((source if source.exists() else root).stat().st_mtime).astimezone()
    name = None
    dates = []
    for folder in ('verified_json', 'extracted_json'):
        for kind in KINDS:
            path = root / folder / f'{kind}.json'
            if not path.is_file():
                continue
            try:
                doc = json.loads(path.read_bytes())
                name = name or (doc.get('entity_name') or '').strip()
                for period in doc.get('periods', []):
                    end = (date.fromisoformat(period['date']) if folder == 'verified_json'
                           else parse_date(period['period_label']))
                    if end:
                        dates.append(end)
            except (ValueError, KeyError, TypeError, AttributeError, OSError):
                continue
        if dates and name:
            break
    return dict(id=root.name, entity_name=name or 'Company pending',
                reporting_date=max(dates, default=None), uploaded_at=uploaded,
                stage=status(root)['stage'])


def create_app(base=ROOT, api_key=None):
    base = Path(base)
    cases = base / 'artifacts' / 'applications'
    lock = RLock()
    secret = api_key or os.getenv('CREDITPILOT_API_KEY')

    @asynccontextmanager
    async def lifespan(app):
        if not secret:
            raise RuntimeError('Set CREDITPILOT_API_KEY before starting FastAPI.')
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='extraction') as pool:
            app.state.pool = pool
            for file in cases.glob('*/status.json'):
                root = file.parent
                stage = status(root)['stage']
                # Older batch runs could fail on CF after all Markdown was ready.
                if stage in ('failed', 'queued', 'parsing', 'extracting'):
                    if all(markdown_ready(root, k) for k in KINDS):
                        write(file, {'stage': 'review'})
                    elif stage != 'failed':
                        write(file, {'stage': 'failed', 'error': 'Parsing interrupted. Retry Markdown conversion.'})
                for kind in KINDS:
                    if job(root, kind)['stage'] in ('running', 'queued'):
                        write(root / 'jobs' / f'{kind}.json',
                              {'stage': 'failed', 'error': 'Extraction interrupted. Retry this statement.'})
            yield

    def auth(authorization: str = Header(default='')):
        if not secret or not compare_digest(authorization.encode(), f'Bearer {secret}'.encode()):
            raise HTTPException(401, 'API authentication required.')

    app = FastAPI(title='CreditPilot', lifespan=lifespan, dependencies=[Depends(auth)])

    def case(application_id: UUID):
        root = cases / str(application_id)
        if not (root / 'status.json').exists():
            raise HTTPException(404, 'Application not found.')
        return root

    def editable(root):
        if status(root)['stage'] != 'review':
            raise HTTPException(409, 'This application is not open for review.')

    def reviewable(root, kind):
        editable(root)
        state = job(root, kind)
        if state['stage'] in ('queued', 'running') or not state['available']:
            raise HTTPException(409, 'Wait for this extraction or select Extract values.')

    def approved(root):
        return [k for k in KINDS if (root / 'approved' / f'{k}.json').exists()]

    def queue(root):
        write(root / 'status.json', {'stage': 'queued'})
        app.state.pool.submit(process, root, base / 'data' / root.name)

    @app.get('/applications')
    def list_applications():
        summaries = []
        for file in cases.glob('*/status.json'):
            root = file.parent
            if root.is_symlink():
                continue
            try:
                UUID(root.name)
                summaries.append(application_summary(root, base / 'data'))
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return sorted(summaries, key=lambda item: item['uploaded_at'], reverse=True)

    @app.post('/applications', status_code=202)
    def upload(bs: UploadFile, pl: UploadFile, cf: UploadFile):
        files = {}
        for kind, source in zip(KINDS, (bs, pl, cf)):
            content = source.file.read(MAX_BYTES + 1)
            if len(content) > MAX_BYTES:
                raise HTTPException(413, f'{kind.upper()} exceeds 25 MB.')
            try:
                with pymupdf.open(stream=content, filetype='pdf') as pdf:
                    if not pdf.is_pdf or pdf.needs_pass or not pdf.page_count:
                        raise ValueError
            except (ValueError, RuntimeError, pymupdf.FileDataError):
                raise HTTPException(422, f'Upload a readable, unlocked {kind.upper()} PDF.') from None
            files[kind] = content
        root = cases / str(uuid4())
        for kind, content in files.items():
            write(base / 'data' / root.name / f'{kind}.pdf', content)
        queue(root)
        return {'id': root.name}

    prefix = '/applications/{application_id}'

    @app.get(prefix)
    def progress(root=Depends(case)):
        with lock:
            return dict(status(root), id=root.name, approved=approved(root),
                        statements={k: job(root, k) for k in KINDS})

    @app.post(prefix + '/retry', status_code=202)
    def retry(root=Depends(case)):
        with lock:
            if status(root)['stage'] != 'failed':
                raise HTTPException(409, 'Only failed applications can be retried.')
            queue(root)
            return {'id': root.name}

    @app.get(prefix + '/markdown/{kind}')
    def markdown(kind: Kind, root=Depends(case)):
        if not markdown_ready(root, kind):
            raise HTTPException(404, 'Markdown is not ready.')
        return FileResponse(root / 'parsed_md' / f'{kind}.md', media_type='text/markdown')

    @app.post(prefix + '/extractions/{kind}', status_code=202)
    def extract(kind: Kind, replace: bool = False, root=Depends(case)):
        with lock:
            editable(root)
            state = job(root, kind)
            if not state['markdown']:
                raise HTTPException(409, 'Markdown is missing.')
            if kind in approved(root):
                raise HTTPException(409, 'Reopen the approved review to make corrections.')
            if state['stage'] in ('queued', 'running'):
                return state
            if state['available'] and not replace:
                raise HTTPException(409, 'An extraction exists. Fetch it or explicitly request replacement.')
            write(root / 'jobs' / f'{kind}.json', {'stage': 'queued'})
            app.state.pool.submit(run_extraction, root, kind)
            return {'stage': 'queued'}

    @app.get(prefix + '/documents/{kind}')
    def document(kind: Kind, root=Depends(case)):
        return FileResponse(base / 'data' / root.name / f'{kind}.pdf', media_type='application/pdf')

    @app.get(prefix + '/reviews/{kind}')
    def review(kind: Kind, root=Depends(case)):
        with lock:
            reviewable(root, kind)
            try:
                info = describe(root, kind)
            except ValueError as exc:
                raise HTTPException(422, 'Invalid saved JSON. Return to verification and extract again.') from exc
            draft = root / 'approved' / f'{kind}.json'
            if draft.exists():
                raw = draft.read_bytes()
                info['form'] = json.loads(raw)
                info['form']['revision'] = sha256(raw).hexdigest()
            return info

    def evaluate_form(root, kind, form):
        reviewable(root, kind)
        try:
            return validate(root, kind, form)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post(prefix + '/reviews/{kind}/validate')
    def checks(kind: Kind, form: Form, root=Depends(case)):
        return evaluate_form(root, kind, form)[0]

    @app.post(prefix + '/reviews/{kind}/approve')
    def approve_statement(kind: Kind, form: Form, root=Depends(case)):
        with lock:
            draft = root / 'approved' / f'{kind}.json'
            revision = sha256(draft.read_bytes()).hexdigest() if draft.exists() else None
            if revision != form.revision:
                raise HTTPException(409, 'A newer approval exists. Return to verification and reopen the statement.')
            result, payload = evaluate_form(root, kind, form)
            if not result['valid']:
                raise HTTPException(422, 'Resolve every failed check before approval.')
            write(root / 'verified_json' / f'{kind}.json', payload)
            write(draft, form.model_dump(mode='json', exclude={'revision'}))
            return {'approved': approved(root)}

    @app.get(prefix + '/verified/{kind}')
    def verified(kind: Kind, root=Depends(case)):
        with lock:
            if kind not in approved(root):
                raise HTTPException(409, 'Statement is not approved.')
            return FileResponse(root / 'verified_json' / f'{kind}.json', media_type='application/json')

    @app.post(prefix + '/submit')
    def submit(root=Depends(case)):
        with lock:
            if status(root)['stage'] == 'submitted':
                return status(root)
            editable(root)
            if set(approved(root)) != set(KINDS):
                raise HTTPException(409, 'Approve all three statements before submitting.')
            for kind in KINDS:
                form = Form.model_validate_json((root / 'approved' / f'{kind}.json').read_bytes())
                _, payload = evaluate_form(root, kind, form)
                if payload is None:
                    raise HTTPException(422, f'Review {kind.upper()} again.')
                write(root / 'verified_json' / f'{kind}.json', payload)
            run = {'stage': 'submitted', 'run_id': str(uuid4())}
            write(root / 'dashboard.json', dashboard.pending(run['run_id']))
            write(root / 'status.json', run)
            return run

    @app.get(prefix + '/dashboard')
    def metrics(root=Depends(case)):
        if status(root)['stage'] != 'submitted':
            raise HTTPException(409, 'Submit the application first.')
        return dashboard.snapshot(root)

    @app.get(prefix + '/report')
    def report(root=Depends(case)):
        path = root / 'cam.md'
        if status(root)['stage'] != 'submitted' or not path.exists():
            raise HTTPException(404, 'No CAM is available yet.')
        return FileResponse(path, media_type='text/markdown')

    return app


app = create_app()
