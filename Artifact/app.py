"""NYC TLC trip map: a local web app that colours taxi zones / boroughs by
trip statistics pulled from the project database.

This is the only file you need to run.

PyCharm: open this file and press Run (green triangle). No arguments are
needed: the USE_TEST_DATA setting below picks the data. Set it to False to use
the real database (SSH tunnel must be up), or add `--source db` / `--source test`
under Run > Edit Configurations > Parameters to override it for one run.
The .env file is loaded automatically.

Terminal (from the repo root, the same way as the other scripts):
    uv run Artifact/app.py                          # test data (default)
    uv run --env-file .env Artifact/app.py --source db   # real DB, SSH tunnel must be up

The SQL it runs is in Artifact/sql/*.sql.

Options:
    --source {test,db}   where trips come from (default: from USE_TEST_DATA)
    --port 8050          port for the local web server (default: $PORT if set)
    --host 127.0.0.1     address to listen on (default: 0.0.0.0 if $PORT is set)
    --rebuild-test-db    regenerate the test database before starting
    --test-trips 60000   number of trips when (re)building the test database
    --no-browser         do not open a browser tab automatically
    --warning            show a "this uses test data" pop-up when the site is opened

How the page is put together:
  * Dash (on top of Flask) serves the page and renders the trip filters in the
    left panel: services, boroughs, dates, hours and days. Those are defined in
    filter_panel() below, and a Dash callback hands their values to the map.
  * Flask also serves the JSON data routes (/api/...) that run the SQL.
  * Everything else (the map, the other settings, the stats and animation
    panels) is static/index.html + static/app.js, with Leaflet from a CDN.
"""
import argparse
import datetime as dt
import json
import logging
import os
import socket
import sys
import threading
import traceback
import webbrowser
from pathlib import Path

from dash import Dash, Input, Output, dcc, html
from flask import Flask, Response, request, send_from_directory
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import geo  # noqa: E402
from data import PostgresBackend, TestBackend  # noqa: E402
from make_test_db import DEFAULT_PATH, build as build_test_db  # noqa: E402

STATIC = ROOT / 'static'
BACKEND = None

# ---- Settings ---------------------------------------------------------------
# True  = use the local test data (no SSH needed).
# False = use the real database from DATABASE_URL in .env (SSH tunnel must be up).
# Used whenever no --source argument is given, e.g. when pressing Run in PyCharm.
USE_TEST_DATA = True

DEFAULT_SOURCE = 'test' if USE_TEST_DATA else 'db'

# Hosting services (Render, Railway, Heroku, ...) say which port to use in the
# PORT environment variable and need the app to listen on every address
# (0.0.0.0), not only this computer (127.0.0.1). When PORT is set the app does
# that by itself and does not try to open a browser.
ON_SERVER = bool(os.environ.get('PORT'))
DEFAULT_HOST = os.environ.get('HOST') or ('0.0.0.0' if ON_SERVER else '127.0.0.1')
DEFAULT_PORT = int(os.environ.get('PORT') or 8050)


# ---- Data routes (Flask) ----------------------------------------------------
server = Flask(__name__, static_folder=None)

_meta = None
_meta_lock = threading.Lock()


def get_meta():
    """Zones, boroughs and the date range. Asked once, then kept (the date range
    query scans every trip, so it is not repeated on every page load)."""
    global _meta
    with _meta_lock:
        if _meta is None:
            _meta = BACKEND.meta()
        return _meta


def parse_filters(args):
    """Turn the page's URL parameters into values for the sql/ placeholders."""
    one = lambda k, d=None: args.get(k, d)
    filters = {'point': one('point', 'pickup'), 'days': one('days', 'all')}
    if filters['point'] not in ('pickup', 'dropoff'):
        raise ValueError('point must be pickup or dropoff')
    if filters['days'] not in ('all', 'weekdays', 'weekends'):
        raise ValueError('days must be all, weekdays or weekends')
    for key in ('start_date', 'end_date'):
        if one(key):
            filters[key] = dt.date.fromisoformat(one(key))
    filters['hour_from'] = max(0, min(23, int(one('hour_from', 0))))
    filters['hour_to'] = max(0, min(23, int(one('hour_to', 23))))
    for key in ('pickup_borough', 'dropoff_borough'):
        filters[key] = (one(key) or 'All')[:40]
    return filters


def send_json(body, status=200, content_type='application/json'):
    if isinstance(body, (dict, list)):
        body = json.dumps(body, separators=(',', ':'))
    return Response(body, status=status, content_type=content_type)


def api(build):
    """Run one data request, reporting bad input and DB errors to the page."""
    try:
        return build()
    except ValueError as exc:
        return send_json({'error': str(exc)}, 400)
    except Exception as exc:  # report DB errors to the page instead of hanging
        traceback.print_exc()
        return send_json({'error': f'{type(exc).__name__}: {exc}'}, 500)


@server.get('/api/meta')
def api_meta():
    return api(lambda: send_json(get_meta()))


@server.get('/api/zones.geojson')
def api_zones():
    return api(lambda: send_json(geo.geojson_bytes(), content_type='application/geo+json'))


@server.get('/api/stats')
def api_stats():
    return api(lambda: send_json(BACKEND.stats(**parse_filters(request.args))))


@server.get('/api/top')
def api_top():
    a = request.args
    return api(lambda: send_json(BACKEND.top_trips(
        metric=a.get('metric', 'total'), sort_order=a.get('sort_order', 'top'),
        row_limit=max(1, min(5000, int(a.get('row_limit', 10)))),
        services=(a.get('services') or '').split(','),
        **parse_filters(a))))


@server.get('/api/percentiles')
def api_percentiles():
    a = request.args
    return api(lambda: send_json(BACKEND.percentiles(
        metric=a.get('metric', 'total'), within=a.get('within', 'city'),
        min_trips=max(1, min(10000, int(a.get('min_trips', 10)))),
        services=(a.get('services') or '').split(','),
        **parse_filters(a))))


@server.get('/api/flows')
def api_flows():
    return api(lambda: send_json(BACKEND.flows(**parse_filters(request.args))))


@server.get('/app.js')
@server.get('/style.css')
def static_file():
    return send_from_directory(STATIC, request.path.lstrip('/'))


@server.after_request
def no_store(resp):
    # Dash versions its own files; ours always reload so edits show up at once.
    if not request.path.startswith('/_dash'):
        resp.headers['Cache-Control'] = 'no-store'
    if request.path.startswith('/api/'):
        sys.stderr.write(f'  GET {request.full_path.rstrip("?")} -> {resp.status_code}\n')
    return resp


# ---- Trip filters (Dash) ----------------------------------------------------
SERVICES = [('yellow', 'Yellow taxi'), ('green', 'Green taxi'),
            ('fhv', 'For-hire vehicle'), ('hvfhv', 'High-volume FHV')]
KEEP = {'persistence': True, 'persistence_type': 'local'}  # remember choices between visits


def hour_options(ending):
    """00:00 ... 23:00 for "Hour from", 00:00–00:59 ... for "Hour to"."""
    fmt = lambda h: f'{h:02d}:00' + (f'–{h:02d}:59' if ending else '')
    return [{'label': fmt(h), 'value': h} for h in range(24)]


def select(id_, options, value):
    return dcc.Dropdown(id=id_, options=options, value=value, clearable=False,
                        searchable=False, className='dash-select', **KEEP)


def date_picker(id_, value, lo, hi):
    return dcc.DatePickerSingle(id=id_, date=value, min_date_allowed=lo, max_date_allowed=hi,
                                initial_visible_month=value, display_format='MM/DD/YYYY',
                                className='dash-date', **KEEP)


def filter_panel():
    """The Services and Filter trips sections of the left panel. Called on every
    page load, so the borough list and date range come from the database."""
    meta = {}
    if BACKEND is not None:  # Dash also builds the layout once at import time
        try:
            meta = get_meta()
        except Exception:  # app.js reports the startup error on the page
            traceback.print_exc()
    boroughs = meta.get('boroughs', [])
    lo, hi = meta.get('date_min'), meta.get('date_max')
    borough_options = [{'label': 'All boroughs', 'value': 'All'}] + [{'label': b, 'value': b} for b in boroughs]
    field = lambda label, control: html.Div([label, control], className='field')
    return html.Div([
        html.Section([
            html.H2('Services'),
            dcc.Checklist(
                id='services', className='services',
                options=[{'value': key, 'label': html.Span(
                    [html.Span(className=f'dot {key}'), name, html.Span(className='count', **{'data-count': key})],
                    className='svc-text')} for key, name in SERVICES],
                value=[key for key, _ in SERVICES], **KEEP),
        ]),
        html.Section([
            html.H2('Filter trips'),
            html.Div([field('Only trips from', select('pickupBorough', borough_options, 'All')),
                      field('Only trips to', select('dropoffBorough', borough_options, 'All'))], className='row2'),
            html.Div([field('From', date_picker('dateStart', lo, lo, hi)),
                      field('To', date_picker('dateEnd', hi, lo, hi))], className='row2'),
            html.Div([field('Hour from', select('hourFrom', hour_options(False), 0)),
                      field('Hour to', select('hourTo', hour_options(True), 23))], className='row2'),
            dcc.RadioItems(id='days', className='segmented three',
                           options=[{'label': 'All days', 'value': 'all'},
                                    {'label': 'Weekdays', 'value': 'weekdays'},
                                    {'label': 'Weekends', 'value': 'weekends'}],
                           value='all', **KEEP),
        ]),
        dcc.Store(id='filters'),
    ], className='dash-filters')


REPO_URL = 'https://github.com/UY-scuti73/cop5725fa26-project'
WARNING_MARKER = '<!-- test-data-warning: app.py --warning puts the pop-up here -->'

# Shown with --warning: a pop-up when the site is opened, closed with the
# button or Esc. It appears once per browser tab (reloading doesn't repeat it).
WARNING_POPUP = f'''<dialog class="data-warning" id="dataWarning" aria-labelledby="dataWarningTitle">
  <h2 id="dataWarningTitle">This site uses test data</h2>
  <p>The trips shown here are generated test data, not real NYC trip records.</p>
  <p>If you want to import your own data, follow the instructions and use the code in this repo:
     <a href="{REPO_URL}" target="_blank" rel="noopener">{REPO_URL}</a></p>
  <form method="dialog"><button autofocus>Close</button></form>
</dialog>
<script>
(() => {{
  const dlg = document.getElementById('dataWarning');
  if (sessionStorage.getItem('dataWarningSeen')) return;
  dlg.addEventListener('close', () => sessionStorage.setItem('dataWarningSeen', '1'));
  dlg.showModal();
}})();
</script>'''


def page_template(warning=False):
    """static/index.html with Dash's placeholders; {%app_entry%} marks where the
    filter panel goes. With warning=True the test-data pop-up is added."""
    page = (STATIC / 'index.html').read_text(encoding='utf-8')
    return page.replace(WARNING_MARKER, WARNING_POPUP if warning else '')


dash_app = Dash(__name__, server=server, url_base_pathname='/', title='NYC Trip Map', update_title=None,
                assets_folder=str(ROOT / 'assets'), include_assets_files=False)
dash_app.index_string = page_template()
dash_app.layout = filter_panel

# Runs in the browser whenever a filter changes: swaps the dates if they are
# the wrong way round, then hands the filters to the map (static/app.js).
dash_app.clientside_callback(
    """
    function (services, pickup, dropoff, start, end, hourFrom, hourTo, days) {
        const skip = window.dash_clientside.no_update;
        let swapped = false;
        if (start && end && start > end) { [start, end] = [end, start]; swapped = true; }
        const filters = {
            services: services || [],
            pickupBorough: pickup || 'All', dropoffBorough: dropoff || 'All',
            start: start || '', end: end || '',
            hourFrom: hourFrom == null ? 0 : Number(hourFrom),
            hourTo: hourTo == null ? 23 : Number(hourTo),
            days: days || 'all',
        };
        if (window.tripMapFilters) window.tripMapFilters(filters);
        return [filters, swapped ? start : skip, swapped ? end : skip];
    }
    """,
    Output('filters', 'data'), Output('dateStart', 'date'), Output('dateEnd', 'date'),
    Input('services', 'value'), Input('pickupBorough', 'value'), Input('dropoffBorough', 'value'),
    Input('dateStart', 'date'), Input('dateEnd', 'date'),
    Input('hourFrom', 'value'), Input('hourTo', 'value'), Input('days', 'value'),
)


# ---- Start-up ---------------------------------------------------------------
def port_in_use(host, port):
    """True if another program (e.g. a second copy of this app) holds the port.
    On Windows a plain bind could silently share the port with an old copy, so
    the browser might talk to stale code: ask for exclusive use instead."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if os.name == 'nt':
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind((host, port))
        except OSError:
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', choices=('test', 'db'), default=DEFAULT_SOURCE,
                        help=f'test = local DuckDB test data; db = DATABASE_URL from .env (default: {DEFAULT_SOURCE})')
    parser.add_argument('--port', type=int, default=DEFAULT_PORT,
                        help='web server port (default: $PORT if set, else 8050)')
    parser.add_argument('--host', default=DEFAULT_HOST,
                        help='address to listen on (default: 0.0.0.0 when $PORT is set, else 127.0.0.1)')
    parser.add_argument('--rebuild-test-db', action='store_true', help='regenerate the test database first')
    parser.add_argument('--test-trips', type=int, default=60000, help='trips to generate for the test database')
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--warning', action='store_true',
                        help='show a pop-up saying the site uses test data, with a link to the data-loading repo')
    args = parser.parse_args()
    if args.warning:
        dash_app.index_string = page_template(warning=True)

    global BACKEND
    if args.source == 'test':
        if args.rebuild_test_db or not DEFAULT_PATH.exists():
            print(f'Building test database ({args.test_trips:,} trips)...', flush=True)
            for service, count in build_test_db(DEFAULT_PATH, args.test_trips):
                print(f'  {service:<6} {count:>8,} trips')
        BACKEND = TestBackend(DEFAULT_PATH)
    else:
        print('Connecting to DATABASE_URL...', flush=True)
        BACKEND = PostgresBackend()

    print('Preparing zone shapes...', flush=True)
    geo.geojson_bytes()

    if port_in_use(args.host, args.port):
        raise SystemExit(f'Port {args.port} is already in use - is the app already running '
                         f'(e.g. in PyCharm or another terminal)? Stop it, or use --port {args.port + 1}.')
    logging.getLogger('werkzeug').setLevel(logging.ERROR)  # only /api/ requests are logged, below
    http = make_server(args.host, args.port, server, threaded=True)
    url = f'http://{args.host}:{args.port}/'
    print(f'Serving {BACKEND.label} at {url}  (listening on {args.host}:{args.port}; Ctrl+C to stop)', flush=True)
    if not args.no_browser and not ON_SERVER:
        threading.Timer(0.8, webbrowser.open, args=(url,)).start()
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')
    finally:
        http.server_close()


if __name__ == '__main__':
    main()
