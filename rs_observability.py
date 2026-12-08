import logging
import time
import uuid
from logging.handlers import RotatingFileHandler

from flask import g, request


def configure(app, directory):
    directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(directory / 'system.log', maxBytes=10 * 1024 * 1024,
                                  backupCount=5, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s'))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    logging.getLogger('engineio').setLevel(logging.WARNING)
    logging.getLogger('socketio').setLevel(logging.WARNING)
    logging.getLogger('fontTools').setLevel(logging.WARNING)

    @app.before_request
    def timing_start():
        g.rs_started = time.perf_counter()
        controls = (request.get_json(silent=True) or {}) if request.is_json else request.form
        try:
            g.rs_request_id = str(uuid.UUID(str(controls.get('request_id') or request.headers.get('X-Request-ID'))))
        except (ValueError, TypeError, AttributeError):
            g.rs_request_id = str(uuid.uuid4())

    @app.after_request
    def timing_finish(response):
        elapsed = round((time.perf_counter() - getattr(g, 'rs_started', time.perf_counter())) * 1000, 2)
        response.headers['X-Request-ID'] = getattr(g, 'rs_request_id', '')
        response.headers['Server-Timing'] = 'app;dur=' + str(elapsed)
        # The route pattern excludes names/CPF from log paths.
        route = request.url_rule.rule if request.url_rule else 'unmatched'
        if not route.startswith('/static/') and not route.startswith('/socket.io'):
            app.logger.info('request method=%s route=%s status=%s duration_ms=%s operation=%s',
                            request.method, route, response.status_code, elapsed, g.rs_request_id)
        if route.startswith('/view_') or route.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.teardown_request
    def close_abandoned_connections(error=None):
        for db in getattr(g, 'rs_connections', []):
            try:
                db.close()
            except Exception:
                pass


def tracked_connection(connect, secondary=False):
    from flask import has_request_context
    db = connect(secondary=secondary)
    if has_request_context():
        if not hasattr(g, 'rs_connections'):
            g.rs_connections = []
        g.rs_connections.append(db)
    return db
