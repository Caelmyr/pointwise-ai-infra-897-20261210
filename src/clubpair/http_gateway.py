from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from json import dumps, loads
from urllib.parse import parse_qsl, urlsplit


MAX_BODY = 2_000_000


def serve(meet, host, port):
    class DeskHandler(BaseHTTPRequestHandler):
        def emit(self, status, body):
            data = dumps(body, sort_keys=True).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def dispatch(self, write):
            url = urlsplit(self.path)
            try:
                pairs = parse_qsl(url.query, keep_blank_values=True, strict_parsing=True, max_num_fields=12)
                params = dict(pairs)
                if len(params) != len(pairs) or (write and params):
                    raise ValueError('unexpected or duplicate arguments')
                if write:
                    size = int(self.headers.get('Content-Length', '0'))
                    if not 0 < size <= MAX_BODY:
                        self.emit(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {'error': 'invalid payload length'})
                        return
                    output = meet.post(url.path, loads(self.rfile.read(size)))
                else:
                    output = meet.get(url.path, params)
            except KeyError as error:
                self.emit(HTTPStatus.BAD_REQUEST, {'error': f'missing field {error}'})
            except LookupError as error:
                self.emit(HTTPStatus.NOT_FOUND, {'error': str(error)})
            except (TypeError, ValueError) as error:
                self.emit(HTTPStatus.BAD_REQUEST, {'error': str(error)})
            else:
                self.emit(HTTPStatus.OK, output)

        def do_GET(self):
            self.dispatch(False)

        def do_POST(self):
            self.dispatch(True)

    with ThreadingHTTPServer((host, port), DeskHandler) as server:
        server.serve_forever()
