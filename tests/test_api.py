from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
import pymupdf

from backend.main import create_app, write
from frontend.api_client import Client
from tests.test_review import GOOD


def sample_files():
    with pymupdf.open() as doc:
        doc.new_page().insert_text((20, 40), 'Synthetic statement')
        pdf = doc.tobytes()
    return {k: (k+'.pdf', pdf, 'application/pdf') for k in GOOD}


def parse(data, artifacts):
    for k in GOOD:
        assert (data / f'{k}.pdf').is_file()
        write(artifacts / 'parsed_md' / f'{k}.md', b'test')


def extract(artifacts, kind):
    assert (artifacts / 'parsed_md' / f'{kind}.md').exists()
    write(artifacts / 'extracted_json' / f'{kind}.json',
          dict(entity_name='Test', currency='INR', unit='LAKHS',
               periods=[dict(period_label='31.03.2017', **GOOD[kind])]))


def wait_job(client, case, kind):
    until = monotonic() + 10
    while monotonic() < until:
        job = client.get(case)['statements'][kind]
        if job['stage'] in ('failed', 'complete'):
            return job['stage']
        sleep(.02)
    raise AssertionError('Statement extraction timed out')


def wait(client, case):
    until = monotonic() + 10
    while monotonic() < until:
        state = client.get(case)
        if state['stage'] in ('failed', 'review'):
            return state['stage']
        sleep(.02)
    raise AssertionError('Job timed out')


class APITests(TestCase):
    def test_flow(self):
        with TemporaryDirectory() as tmp, patch('backend.main.parse_documents', parse), \
             patch('backend.main.extract_statement', extract), TestClient(create_app(tmp, 'test')) as http:
            self.assertEqual(http.post('/applications', files=sample_files()).status_code, 401)
            http.headers.update({'Authorization': 'Bearer test'})
            api = Client(http)
            bad = sample_files()
            bad['pl'] = ('file.pdf', b'not a PDF', 'application/pdf')
            self.assertEqual(http.post('/applications', files=bad).status_code, 422)
            a, b = api.upload(sample_files()), api.upload(sample_files())
            self.assertNotEqual(a, b)
            self.assertEqual(wait(api, a), 'review')
            self.assertEqual(wait(api, b), 'review')
            url = '/applications/' + a
            self.assertEqual(http.post(url+'/submit').status_code, 409)
            for k in GOOD:
                api.post(a, '/extractions/' + k)
                self.assertEqual(wait_job(api, a, k), 'complete')
                path = '/reviews/' + k
                form = api.get(a, path)['form']
                if k == 'bs':
                    form['periods'][0]['entries']['share_capital'] = '0'
                    self.assertFalse(api.post(a, path+'/validate', form)['valid'])
                    self.assertEqual(http.post(url+path+'/approve', json=form).status_code, 422)
                    form['periods'][0]['entries']['share_capital'] = '100'
                api.post(a, path+'/approve', form)
                self.assertEqual(http.post(url+path+'/approve', json=form).status_code, 409)
                fresh = api.get(a, path)['form']
                self.assertEqual(fresh['periods'], form['periods'])
                api.post(a, path+'/approve', fresh)
            self.assertEqual(api.get(b)['approved'], [])
            run = api.post(a, '/submit')
            self.assertEqual(api.post(a, '/submit'), run)
            self.assertEqual(api.get(a, '/dashboard')['run_id'], run['run_id'])
            self.assertEqual(http.post(url+path+'/approve', json=form).status_code, 409)
            self.assertEqual(http.get(url+'/verified/bs').json()['periods'][0]['total_assets'], 13000000)
            self.assertEqual(http.get(url+'/report').status_code, 404)

    def test_retry_one_without_repeating_other_calls(self):
        with TemporaryDirectory() as tmp, patch('backend.main.parse_documents', wraps=parse) as parser, \
             patch('backend.main.extract_statement', wraps=extract) as llm, \
             TestClient(create_app(tmp, 'test'), headers={'Authorization':'Bearer test'}) as http:
            api = Client(http)
            case = api.upload(sample_files())
            url = '/applications/' + case
            self.assertEqual(wait(api, case), 'review')
            llm.assert_not_called()
            for kind in GOOD:
                self.assertEqual(api.get(case, '/markdown/'+kind, binary=True), b'test')
                self.assertEqual(http.get(url+'/reviews/'+kind).status_code, 409)
            api.post(case, '/extractions/bs')
            self.assertEqual(wait_job(api, case, 'bs'), 'complete')
            saved = api.get(case, '/reviews/bs')
            self.assertEqual(http.post(url+'/extractions/bs').status_code, 409)
            llm.side_effect = RuntimeError('private error')
            api.post(case, '/extractions/cf')
            self.assertEqual(wait_job(api, case, 'cf'), 'failed')
            self.assertNotIn('private error', str(api.get(case)))
            self.assertEqual(api.get(case, '/reviews/bs'), saved)
            llm.side_effect = None
            api.post(case, '/extractions/cf')
            self.assertEqual(wait_job(api, case, 'cf'), 'complete')
            self.assertEqual([call.args[1] for call in llm.call_args_list], ['bs', 'cf', 'cf'])
            self.assertEqual(parser.call_count, 1)
            self.assertFalse(api.get(case)['statements']['pl']['available'])
            llm.side_effect = RuntimeError()
            api.post(case, '/extractions/bs?replace=true')
            self.assertEqual(wait_job(api, case, 'bs'), 'failed')
            self.assertEqual(api.get(case, '/reviews/bs'), saved)

    def test_resume_old_failed_application(self):
        from uuid import uuid4
        with TemporaryDirectory() as tmp, patch('backend.main.extract_statement') as llm:
            case = str(uuid4())
            root = Path(tmp) / 'artifacts/applications' / case
            write(root / 'status.json', {'stage':'failed'})
            for k in GOOD:
                write(root / 'parsed_md' / (k+'.md'), b'sample')
            for k in ('bs', 'pl'):
                extract(root, k)
            with TestClient(create_app(tmp, 'test'), headers={'Authorization':'Bearer test'}) as http:
                api = Client(http)
                self.assertEqual(api.get(case)['stage'], 'review')
                for k in ('bs', 'pl'):
                    self.assertTrue(api.get(case, '/reviews/'+k)['form'])
                self.assertFalse(api.get(case)['statements']['cf']['available'])
                llm.assert_not_called()

    def test_frontend_navigation(self):
        from streamlit.testing.v1 import AppTest
        with TemporaryDirectory() as tmp, patch('backend.main.parse_documents', parse), \
             patch('backend.main.extract_statement', extract), \
             TestClient(create_app(tmp, 'test'), headers={'Authorization':'Bearer test'}) as http:
            api = Client(http)
            case = api.upload(sample_files())
            self.assertEqual(wait(api, case), 'review')
            page = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'frontend/app.py'), default_timeout=20)
            page.session_state.client = api
            page.run()
            self.assertFalse(page.exception)
            page.button[0].click().run()
            self.assertEqual(len(page.file_uploader), 3)
            page.query_params.update(page='verify', id=case)
            page.run()
            self.assertTrue(next(x for x in page.button if x.label == 'Submit').disabled)
            for k in GOOD:
                page.button(key='extract_'+k).click().run()
                self.assertEqual(wait_job(api, case, k), 'complete')
                page.run()
                page.button(key=k).click().run()
                self.assertFalse(page.exception)
                next(x for x in page.button if x.label == 'Approve and save').click().run()
                self.assertFalse(page.exception)
            next(x for x in page.button if x.label == 'Submit').click().run()
            self.assertFalse(page.exception)
            self.assertEqual(page.title[0].value, 'CAM dashboard')
            self.assertTrue(any('not connected' in message.value for message in page.info))

    def test_pipeline_modules(self):
        from llm_extraction.extraction import extract_documents
        from parsing.parsing import parse_documents
        from backend.review_rules import SCHEMAS
        from types import SimpleNamespace
        import sys

        def fake_call(text, prompt, schema):
            self.assertTrue(prompt)
            self.assertIs(schema, SCHEMAS[text][0])
            return schema.model_validate({'periods': [{'period_label':'31.03.2025', **GOOD[text]}]})

        modules = {'parsing.parsing_helper': SimpleNamespace(convert_to_md=lambda p: p.stem),
                   'llm_extraction.llm_setup': SimpleNamespace(call_llm=fake_call)}
        with TemporaryDirectory() as tmp, patch.dict(sys.modules, modules):
            root = Path(tmp)
            parse_documents(root, root)
            extract_documents(root)
            for kind in GOOD:
                self.assertTrue((root / 'extracted_json' / f'{kind}.json').exists())

    def test_resume_dropdown(self):
        from streamlit.testing.v1 import AppTest
        from uuid import uuid4
        with TemporaryDirectory() as tmp:
            cases = Path(tmp) / 'artifacts/applications'
            case = str(uuid4())
            pending = str(uuid4())
            write(cases / pending / 'status.json', {'stage':'review'})
            root = cases / case
            write(root / 'status.json', {'stage':'review'})
            write(root / 'parsed_md/bs.md', b'test')
            extract(root, 'bs')
            with TestClient(create_app(tmp, 'test')) as http:
                self.assertEqual(http.get('/applications').status_code, 401)
                http.headers.update({'Authorization':'Bearer test'})
                api = Client(http)
                items = {item['id']:item for item in api.applications()}
                self.assertEqual(items[case]['reporting_date'], '2017-03-31')
                self.assertEqual(items[pending]['entity_name'], 'Company pending')
                write(root/'verified_json/bs.json', {'entity_name':'Corrected Co', 'periods':[{'date':'2018-03-31'}]})
                page = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'frontend/app.py'), default_timeout=20)
                page.session_state.client = api
                page.run()
                self.assertFalse(page.exception)
                self.assertTrue(any('Corrected Co · Reporting 31 Mar 2018' in x for x in page.selectbox[0].options))
                page.selectbox[0].set_value(case).run()
                next(b for b in page.button if b.label=='Open application').click().run()
                self.assertFalse(page.exception)
                self.assertEqual(page.query_params['id'], case)
                self.assertEqual(page.title[0].value, 'Extract and verify statements')
