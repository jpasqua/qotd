import base64
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

import app
import dashboard_auth_v1 as auth
from dashboard_auth_v1.__main__ import replace_password


def authorization(password):
    return 'Basic ' + base64.b64encode(('user:' + password).encode()).decode()


def request(query='', path='/', header=None, method='GET', payload=b''):
    environ = {'PATH_INFO': path, 'QUERY_STRING': query, 'REQUEST_METHOD': method,
               'CONTENT_LENGTH': str(len(payload)), 'wsgi.input': io.BytesIO(payload)}
    if header is not None:
        environ['HTTP_AUTHORIZATION'] = header
    response = []
    body = b''.join(app.application(environ, lambda status, headers: response.append((status, dict(headers)))))
    return response[0][0], response[0][1], body


class DashboardAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hash_one = auth.make_hash('first-test-password')
        cls.hash_two = auth.make_hash('second-test-password')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.password_file = self.root / 'password'
        self.password_file.write_text(self.hash_one + '\n')
        self.env = patch.dict(os.environ, {'DASHBOARD_PASSWORD_FILE': str(self.password_file),
                                           'QOTD_STATS_DIR': str(self.root / 'stats')})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_protected_views_credentials_and_queries(self):
        for query in ('view=stats', 'view=stats&period=30', 'view=stats&section=questions',
                      'view=stats&period=30&section=questions',
                      'view=stats&view=other', 'view=stats&period=30&period=invalid',
                      'view=stats&section=questions&section=invalid', 'view=%73tats&bad=%zz'):
            with self.subTest(query=query):
                status, headers, _ = request(query)
                self.assertEqual(status, '401 Unauthorized')
                self.assertIn('Basic', headers['WWW-Authenticate'])
                self.assertEqual(headers['Cache-Control'], 'no-store')
                self.assertEqual(request(query, header=authorization('wrong'))[0], '401 Unauthorized')
                status, headers, _ = request(query, header=authorization('first-test-password'))
                self.assertEqual(status, '200 OK')
                self.assertEqual(headers['Cache-Control'], 'no-store')
        for query in ('view=stats&period=invalid', 'view=stats&section=invalid', 'view=stats&period=&period=30'):
            self.assertEqual(request(query)[0], '401 Unauthorized')
            status, headers, _ = request(query, header=authorization('first-test-password'))
            self.assertEqual(status, '400 Bad Request')
            self.assertEqual(headers['Cache-Control'], 'no-store')
        for header in ('Basic !!!', 'Bearer token', 'Basic', 'Basic ' + base64.b64encode(b':password').decode()):
            self.assertEqual(request('view=stats', header=header)[0], '401 Unauthorized')
        # Dispatch uses the first view value; public routes stay public.
        self.assertEqual(request('view=other&view=stats')[0], '200 OK')

    def test_public_routes_in_failure_cases(self):
        self.password_file.unlink()
        self.assertEqual(request('view=stats')[0], '503 Service Unavailable')
        self.assertEqual(request()[0], '200 OK')
        self.assertEqual(request('class=general', '/api/question')[0], '200 OK')
        self.assertEqual(request(path='/static/app.js')[0], '200 OK')
        payload = json.dumps({'c': 'general', 'q': 'G1A01', 'ok': True, 'fig': False}).encode()
        self.assertEqual(request(path='/api/answer', method='POST', payload=payload)[0], '200 OK')
        with patch.object(app, 'dashboard_auth', None):
            self.assertEqual(request('view=stats')[0], '503 Service Unavailable')
            self.assertEqual(request()[0], '200 OK')
            self.assertEqual(request('class=general', '/api/question')[0], '200 OK')

    def test_bad_configuration_and_default_path(self):
        for override in ('', 'relative', str(self.root), str(self.root / 'missing')):
            with self.subTest(override=override), patch.dict(os.environ, {'DASHBOARD_PASSWORD_FILE': override}):
                status, headers, _ = request('view=stats', header=authorization('first-test-password'))
                self.assertEqual(status, '503 Service Unavailable')
                self.assertEqual(headers['Cache-Control'], 'no-store')
        for content in ('bad hash', 'pbkdf2-sha256-v2$unsupported', self.hash_one.replace('$600000$', '$1$')):
            self.password_file.write_text(content)
            self.assertEqual(request('view=stats')[0], '503 Service Unavailable')
        self.password_file.write_text(self.hash_one)
        original_open = Path.open
        def denied(path, *args, **kwargs):
            if path == self.password_file:
                raise PermissionError('denied')
            return original_open(path, *args, **kwargs)
        with patch.object(Path, 'open', denied):
            self.assertEqual(request('view=stats')[0], '503 Service Unavailable')
        (self.root / '.dashboard_password').write_text(self.hash_one)
        with patch.dict(os.environ, {}, clear=True), patch.object(Path, 'home', return_value=self.root):
            self.assertEqual(request('view=stats', header=authorization('first-test-password'))[0], '200 OK')

    def test_rotation_and_interrupted_replacement(self):
        self.assertEqual(request('view=stats', header=authorization('first-test-password'))[0], '200 OK')
        with patch('dashboard_auth_v1.__main__.os.replace', side_effect=OSError('interrupted')):
            with self.assertRaises(OSError):
                replace_password(self.password_file, 'second-test-password')
        self.assertEqual(request('view=stats', header=authorization('first-test-password'))[0], '200 OK')
        temp = self.root / 'new-hash'
        temp.write_text(self.hash_two)
        os.replace(temp, self.password_file)
        self.assertEqual(request('view=stats', header=authorization('first-test-password'))[0], '401 Unauthorized')
        self.assertEqual(request('view=stats', header=authorization('second-test-password'))[0], '200 OK')

    def test_missing_component_does_not_prevent_import(self):
        import builtins
        original_import = builtins.__import__
        def without_component(name, *args, **kwargs):
            if name == 'dashboard_auth_v1':
                raise ImportError('component unavailable')
            return original_import(name, *args, **kwargs)
        with patch('builtins.__import__', side_effect=without_component):
            isolated = runpy.run_path(str(Path(app.__file__)), run_name='isolated_app')
        self.assertIsNone(isolated['dashboard_auth'])
        response = []
        isolated['application']({'PATH_INFO': '/', 'QUERY_STRING': 'view=stats'}, lambda s, h: response.append(s))
        self.assertEqual(response[0], '503 Service Unavailable')
        isolated['application']({'PATH_INFO': '/', 'QUERY_STRING': ''}, lambda s, h: response.append(s))
        self.assertEqual(response[-1], '200 OK')


if __name__ == '__main__':
    unittest.main()
