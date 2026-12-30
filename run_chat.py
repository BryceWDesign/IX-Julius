"""Local Julius chat. Start from the release root with python -B -m julius chat."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sqlite3
import webbrowser

from julius.conversation import Conversations
from julius.core import canonical, require

ASSETS = Path(__file__).resolve().parent/'chat_ui'


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, data, mime='application/json', status=200):
        self.send_response(status)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',
                         "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                         "img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get('Host') != self.server.authority:
            return self.respond(b'{}',status=403)
        if self.path=='/':
            return self.respond((ASSETS/'index.html').read_bytes().replace(
                b'__TOKEN__',self.server.token.encode()),'text/html')
        for path,mime in (('/app.js','text/javascript'),('/style.css','text/css'),('/mark.svg','image/svg+xml')):
            if self.path==path:
                return self.respond((ASSETS/path[1:]).read_bytes(),mime)
        self.respond(b'{}',status=404)

    def do_POST(self):
        if (self.path!='/api' or self.headers.get('Host')!=self.server.authority or
                self.headers.get('Origin')!='http://'+self.server.authority or
                self.headers.get('X-Julius')!=self.server.token or
                self.headers.get_content_type()!='application/json'):
            return self.respond(b'{}',status=403)
        try:
            size = int(self.headers.get('Content-Length','0'))
            require(0 < size <= 8192,'size')
            result = self.server.store.call(json.loads(self.rfile.read(size).decode('utf8')))
            payload = canonical(result)
        except (ValueError,TypeError,RecursionError,sqlite3.Error,OverflowError):
            return self.respond(b'{"error":"Request rejected. Refresh this page or check your message and chat limits."}',status=400)
        self.respond(payload)


def server(database, port=0, knowledge=None, capabilities=None, classic=False, unified=None, *, internet=True):
    store = Conversations(database, knowledge, capabilities, classic, unified, semantic=not classic, internet=internet)
    srv = ThreadingHTTPServer(('127.0.0.1',port),Handler)
    srv.token = secrets.token_hex(32)
    srv.authority = '127.0.0.1:'+str(srv.server_port)
    srv.store = store
    return srv


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,default=Path.home()/'.ix-julius'/'conversations.sqlite3')
    p.add_argument('--knowledge-db',type=Path,help='explicit read-only acquired knowledge checkpoint')
    p.add_argument('--capabilities-db',type=Path,help='explicit read-only learned capability checkpoint')
    p.add_argument('--unified-db',type=Path,help='read-only coherent unified cognition checkpoint')
    p.add_argument('--classic',action='store_true',help='use the earlier conversation pipeline')
    p.add_argument('--port',type=int,default=0)
    p.add_argument('--no-browser',action='store_true')
    p.add_argument('--offline',action='store_true',help='disable public internet research; cached/local definitions remain available')
    args = p.parse_args()
    with server(args.database,args.port,args.knowledge_db,args.capabilities_db,args.classic,args.unified_db,internet=not args.offline) as srv:
        url = 'http://'+srv.authority+'/'
        print(url,flush=True)
        print('Local memory',args.database,' | Public web:', 'off' if args.offline or args.classic else 'on (read-only)', ' | Ctrl+C to stop',flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
