"""Embeddable amateur radio questions, implemented as a dependency-free WSGI app."""
import datetime as dt
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

import stats_dashboard
from scripts import stats_store

# Authentication failures must not prevent the public app from loading.
try:
    import dashboard_auth_v1 as dashboard_auth
except Exception:
    dashboard_auth = None

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
CLASSES = ('technician', 'general', 'extra')
POOL_DIRECTORY = re.compile(r'^(technician|general|extra)_(\d{4}-\d{2}-\d{2})$')


def record_answer(environ):
    try:
        length = int(environ.get('CONTENT_LENGTH', '0'))
        if not 0 < length <= 1024:
            raise ValueError('Invalid answer.')
        answer = json.loads(environ['wsgi.input'].read(length))
        if (not isinstance(answer, dict) or answer.get('c') not in CLASSES
                or not isinstance(answer.get('q'), str)
                or not re.fullmatch(r'[A-Za-z0-9]{1,20}', answer['q'])
                or type(answer.get('ok')) is not bool or type(answer.get('fig')) is not bool):
            raise ValueError('Invalid answer.')
        now = dt.datetime.now(dt.timezone.utc)
        event = {'v': 1, 'at': now.isoformat(timespec='seconds'), 'c': {'technician': 'T', 'general': 'G', 'extra': 'E'}[answer['c']], **{k: answer[k] for k in ('q', 'ok', 'fig')}}
        directory = Path(os.environ.get('QOTD_STATS_DIR', str(ROOT / 'stats')))
        stats_store.append(directory, event)
    except (json.JSONDecodeError, UnicodeDecodeError, KeyError, TypeError):
        raise ValueError('Invalid answer.')


def active_pool(license_class, today=None):
    today = today or dt.datetime.now(ZoneInfo('America/Los_Angeles')).date()
    candidates = []
    for directory in DATA.glob(f'{license_class}_*'):
        match = POOL_DIRECTORY.fullmatch(directory.name)
        if not match:
            continue
        try:
            expires = dt.date.fromisoformat(match.group(2))
        except ValueError:
            continue
        path = directory / f'{license_class}.json'
        if expires >= today and path.is_file():
            candidates.append((expires, path))
    if not candidates:
        raise ValueError(f'No current {license_class} question pool is available.')
    return min(candidates)[1]


def figure_for(question, pool_directory):
    name = question.get('figure', '')
    if not isinstance(name, str) or not name:
        return False, None
    # The pool's explicit figure field is authoritative. Figure names are local
    # filenames, never paths supplied by a question file.
    if Path(name).name != name or not re.fullmatch(r'[\w.-]+\.(?:png|jpe?g|gif|webp)', name, re.I):
        return True, None
    path = pool_directory / name
    return True, name if path.is_file() else None


def choose_question(license_class, allow_figures=True, previous=None, figure_only=False):
    pool_path = active_pool(license_class)
    with pool_path.open(encoding='utf-8') as f:
        pool = json.load(f)
    eligible = []
    for q in pool:
        requires_figure, figure = figure_for(q, pool_path.parent)
        if requires_figure and (not allow_figures or not figure):
            continue
        if figure_only and not figure:
            continue
        if (not isinstance(q.get('id'), str) or not isinstance(q.get('question'), str)
                or not isinstance(q.get('answers'), list) or len(q['answers']) != 4
                or not all(isinstance(a, str) for a in q['answers'])
                or type(q.get('correct')) is not int or not 0 <= q['correct'] < 4):
            continue
        eligible.append((q, figure))
    if not eligible:
        raise ValueError(f'No usable {license_class} questions are available.')
    alternatives = [item for item in eligible if item[0]['id'] != previous]
    q, figure = secrets.choice(alternatives or eligible)
    return {k: q[k] for k in ('id', 'question', 'answers', 'correct')} | {'figure': figure}


def dashboard_authorization(environ):
    unavailable = ('503 Service Unavailable', [('Cache-Control', 'no-store')],
                   b'Dashboard authentication is unavailable.\n')
    try:
        if dashboard_auth is None:
            return unavailable
        password_file = os.environ.get('DASHBOARD_PASSWORD_FILE')
        if password_file is None:
            password_file = str(Path.home() / '.dashboard_password')
        elif not password_file or not Path(password_file).is_absolute():
            return unavailable
        return dashboard_auth.check(environ, password_file)
    except Exception:
        return unavailable


def application(environ, start_response):
    path = environ.get('PATH_INFO', '/')
    if path == '' and environ.get('SCRIPT_NAME'):
        location = environ['SCRIPT_NAME'] + '/'
        if environ.get('QUERY_STRING'):
            location += '?' + environ['QUERY_STRING']
        start_response('302 Found', [('Location', location), ('Content-Length', '0')])
        return [b'']
    query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
    status, content_type = '200 OK', 'text/html; charset=utf-8'
    headers = [('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff')]
    try:
        if path == '/api/answer':
            if environ.get('REQUEST_METHOD') != 'POST':
                raise ValueError('POST required.')
            record_answer(environ)
            content_type = 'application/json; charset=utf-8'
            body = b'{}'
        elif path in ('', '/'):
            if query.get('view', [''])[0] == 'stats':
                denial = dashboard_authorization(environ)
                if denial is not None:
                    denial_status, denial_headers, denial_body = denial
                    start_response(denial_status, denial_headers + [
                        ('Content-Type', 'text/plain; charset=utf-8'),
                        ('Content-Length', str(len(denial_body))),
                        ('X-Content-Type-Options', 'nosniff'),
                    ])
                    return [denial_body]
                directory = Path(os.environ.get('QOTD_STATS_DIR', str(ROOT / 'stats')))
                body = stats_dashboard.render(directory, query.get('period', ['all'])[0],
                                              section=query.get('section', [None])[0])
            else:
                body = (ROOT / 'templates' / 'index.html').read_bytes()
        elif path == '/api/question':
            content_type = 'application/json; charset=utf-8'
            license_class = query.get('class', ['technician'])[0]
            allow = query.get('allowfigs', ['true'])[0].lower()
            figure_only = query.get('figureonly', ['false'])[0].lower()
            if license_class not in CLASSES or allow not in ('true', 'false') or figure_only not in ('true', 'false'):
                raise ValueError('Invalid class, allowfigs, or figureonly parameter.')
            if figure_only == 'true' and allow == 'false':
                raise ValueError('figureonly=true requires allowfigs=true.')
            body = json.dumps(choose_question(license_class, allow == 'true', query.get('previous', [None])[0], figure_only == 'true')).encode()
        elif path == '/figure-view':
            body = (ROOT / 'templates' / 'figure-view.html').read_bytes()
        elif path in ('/static/app.js', '/static/style.css', '/static/figure-view.js'):
            body = (ROOT / path.lstrip('/')).read_bytes()
            content_type = 'text/javascript; charset=utf-8' if path.endswith('.js') else 'text/css; charset=utf-8'
        elif path.startswith('/figures/'):
            parts = path.split('/')
            if len(parts) != 4 or parts[2] not in CLASSES:
                raise FileNotFoundError
            license_class, name = parts[2], parts[3]
            if Path(name).name != name or not re.fullmatch(r'[\w.-]+\.(?:png|jpe?g|gif|webp)', name, re.I):
                raise FileNotFoundError
            body = (active_pool(license_class).parent / name).read_bytes()
            content_type = mimetypes.guess_type(name)[0] or 'application/octet-stream'
        else:
            raise FileNotFoundError
    except ValueError as exc:
        status, content_type = '400 Bad Request', 'application/json; charset=utf-8'
        body = json.dumps({'error': str(exc)}).encode()
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        status, content_type = '404 Not Found', 'text/plain; charset=utf-8'
        body = b'Resource unavailable.'
    headers += [('Content-Type', content_type), ('Content-Length', str(len(body)))]
    start_response(status, headers)
    return [body]


if __name__ == '__main__':
    from wsgiref.simple_server import make_server
    port = int(os.environ.get('PORT', '8000'))
    with make_server('127.0.0.1', port, application) as server:
        print(f'QOTD running at http://127.0.0.1:{port}/', flush=True)
        server.serve_forever()
