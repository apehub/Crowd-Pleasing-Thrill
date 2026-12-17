#!/usr/bin/env python3
"""The local server of the browser preview: http://127.0.0.1:8765/ shows web/index.html.

It hands out the preview folder and the generated outputs only (SHARED), nothing else of the
workspace, and lists no directories. Byte ranges are served, so that the audio elements can seek.
It listens on 127.0.0.1 only.

Usage: python -I serve.py [--port 8765] [--open]     (--open: the default browser once it listens)
"""
import http.server
import os
import re
import sys
import threading
import urllib.parse
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARED = ('web', 'gltf_out', 'gltf_anim_v2', 'assets_png', 'audio', 'flipbooks', 'text_utf8')
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json', '.glb': 'model/gltf-binary',
         '.ogg': 'audio/ogg', '.wav': 'audio/wav', '.png': 'image/png', '.webp': 'image/webp', '.css': 'text/css; charset=utf-8',
         '.tsv': 'text/plain; charset=utf-8', '.csv': 'text/plain; charset=utf-8', '.txt': 'text/plain; charset=utf-8'}
RANGE = re.compile(r'bytes=(\d*)-(\d*)$')


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = 'ReaPreview/1'

    def resolve(self):
        """(file, mime type) of the request path; None, None when it is not handed out."""
        parts = [p for p in urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).split('/') if p not in ('', '.')]
        if not parts:
            return None, 'redirect'
        if parts[0] not in SHARED or '..' in parts:
            return None, None
        full = os.path.join(ROOT, *parts)
        if not os.path.isfile(full):
            return None, None
        return full, TYPES.get(os.path.splitext(full)[1].lower(), 'application/octet-stream')

    def send_head(self):
        file, kind = self.resolve()
        if file is None:
            if kind == 'redirect':   # the page's own URLs are relative to /web/
                self.send_response(302)
                self.send_header('Location', '/web/index.html')
                self.end_headers()
            else:
                self.send_error(404, 'not a file of the preview')
            return None
        size, first, last = os.path.getsize(file), 0, None
        m = RANGE.match((self.headers.get('Range') or '').strip())
        if m:
            if m.group(1):
                first = int(m.group(1))
                last = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            else:
                first, last = max(size - int(m.group(2)), 0), size - 1
            if first > last:
                self.send_response(416)
                self.send_header('Content-Range', 'bytes */%d' % size)
                self.end_headers()
                return None
        if last is None:
            last = size - 1
        self.send_response(206 if m else 200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(last - first + 1))
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Accept-Ranges', 'bytes')
        if m:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (first, last, size))
        self.end_headers()
        fh = open(file, 'rb')
        fh.seek(first)
        self.remaining = last - first + 1
        return fh

    def copy(self):
        fh = self.send_head()
        if fh is None:
            return
        try:
            while self.remaining > 0:
                chunk = fh.read(min(1 << 16, self.remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.remaining -= len(chunk)
        finally:
            fh.close()

    def do_GET(self):
        self.copy()

    def do_HEAD(self):
        fh = self.send_head()
        if fh is not None:
            fh.close()

    def log_request(self, code='-', size='-'):
        if str(code)[:1] in '45':   # only failures: a texture page asks for thousands of files
            super().log_request(code, size)


def main():
    args = sys.argv[1:]
    port = int(args[args.index('--port') + 1]) if '--port' in args else 8765
    try:
        server = http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler)
    except OSError as e:
        sys.exit('port %d is taken (%s): is the preview already running?  Then just open '
                 'http://127.0.0.1:%d/ again.' % (port, e.strerror, port))
    page = 'http://127.0.0.1:%d/' % port
    print('preview: %s   (close this window or Ctrl+C to stop)' % page, flush=True)
    if '--open' in args:
        threading.Timer(0.3, webbrowser.open, [page]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
