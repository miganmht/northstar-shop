"""Local frontend server with a same-origin /api proxy to Django (port 8000)."""
import http.client
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
HOP_HEADERS = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
               'te', 'trailer', 'transfer-encoding', 'upgrade'}


class FrontendHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def route(self):
        if not self.path.startswith('/api/'):
            # Serve only public frontend assets, never Python source or hidden files.
            if self.command not in {'GET', 'HEAD'}:
                self.send_error(405)
                return
            if urlsplit(self.path).path not in {'/', '/index.html', '/app.js', '/styles.css', '/favicon.svg'}:
                self.send_error(404)
                return
            if self.command == 'HEAD':
                super().do_HEAD()
            else:
                super().do_GET()
            return
        connection = http.client.HTTPConnection('127.0.0.1', 8000, timeout=15)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 <= size <= 65536:
                self.send_error(413)
                return
            headers = {key: value for key, value in self.headers.items() if key.lower() not in HOP_HEADERS | {'host'}}
            headers['Host'] = '127.0.0.1:8000'
            connection.request(self.command, self.path, body=self.rfile.read(size) if size else None, headers=headers)
            response = connection.getresponse()
            body = response.read()
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() not in HOP_HEADERS | {'content-length', 'server', 'date'}:
                    self.send_header(key, value)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)
        except (OSError, http.client.HTTPException):
            self.send_error(502, 'Django is unavailable. Start the backend on port 8000.')
        finally:
            connection.close()

    do_GET = do_HEAD = do_POST = do_PATCH = do_DELETE = route


if __name__ == '__main__':
    print('Northstar frontend: http://127.0.0.1:8001', flush=True)
    print('API proxy: http://127.0.0.1:8000/api/', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8001), FrontendHandler).serve_forever()
