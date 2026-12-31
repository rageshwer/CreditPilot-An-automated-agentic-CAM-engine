"""Only the Streamlit server talks to FastAPI. Credentials stay off the browser."""
import os
import ssl
from urllib.parse import urlsplit
from uuid import UUID

import httpx


class APIError(Exception):
    pass


class Client:
    def __init__(self, transport=None):
        if transport is not None:
            self.http = transport
            return
        url = os.getenv('CREDITPILOT_API_URL', 'https://localhost:8000')
        key = os.getenv('CREDITPILOT_API_KEY')
        if not key or urlsplit(url).scheme != 'https':
            raise APIError('Configure the HTTPS API address and shared service key.')
        try:
            context = ssl.create_default_context(cafile=os.getenv('CREDITPILOT_CA'))
        except OSError as exc:
            raise APIError('Check the API certificate path.') from exc
        self.http = httpx.Client(base_url=url, headers={'Authorization': f'Bearer {key}'},
                                 verify=context, timeout=60, trust_env=False)

    def request(self, method, path, binary=False, **kwargs):
        try:
            response = self.http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise APIError('Cannot reach CreditPilot. Check the API and HTTPS certificate, then retry.') from exc
        if response.is_error:
            try:
                detail = response.json().get('detail')
            except ValueError:
                detail = None
            raise APIError(detail if isinstance(detail, str) else f'Request failed ({response.status_code}).')
        return response.content if binary else response.json()

    def applications(self):
        return self.request('GET', '/applications')

    def upload(self, files):
        return self.request('POST', '/applications', files=files)['id']

    def get(self, case, path='', binary=False):
        return self.request('GET', f'/applications/{UUID(str(case))}{path}', binary=binary)

    def post(self, case, path, body=None):
        return self.request('POST', f'/applications/{UUID(str(case))}{path}', json=body)
