from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import json,base64,threading,webbrowser,argparse
from engine import extract_pdf,parse_manuscript,audit
ROOT=Path(__file__).resolve().parent
MODEL=None; LOCK=threading.Lock()
def decode(doc):
    if 'text' in doc:return {'pages':doc['text'].split('\f'),'title':doc.get('name',''),'name':doc.get('name','Pasted text')}
    raw=base64.b64decode(doc['data'],validate=True)
    if len(raw)>20*1024*1024:raise ValueError('Each PDF must be under 20 MB.')
    return dict(extract_pdf(raw),name=str(doc.get('name','PDF'))[:200])
class Handler(BaseHTTPRequestHandler):
    def send(self,obj,status=200):
        data=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path in ('/','/index.html'):
            data=(ROOT/'static/index.html').read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        elif self.path=='/api/status': self.send({'ready':True,'neural_files':all((ROOT/'models'/p/'config.json').is_file() for p in ('minilm','deberta')),'version':'1.0'})
        elif self.path=='/api/example':
            data=json.loads((ROOT/'examples/example.json').read_text());self.send(data)
        else:self.send({'error':'Not found'},404)
    def do_POST(self):
        global MODEL
        if self.path not in ('/api/extract','/api/audit'):return self.send({'error':'Not found'},404)
        try:
            if self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):return self.send({'error':'Local requests only'},403)
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=80*1024*1024:raise ValueError('Request too large or empty (80 MB limit).')
            body=json.loads(self.rfile.read(size));m=decode(body['manuscript']); claims,refs=parse_manuscript(m['pages'])
            if self.path=='/api/extract':return self.send({'claims':claims,'references':refs,'pages':len(m['pages'])})
            if len(claims)>300:raise ValueError('First version supports at most 300 claim/reference pairs.')
            sources={int(k):decode(v) for k,v in body.get('sources',{}).items()};threshold=float(body.get('threshold',.8))
            if not .5<=threshold<=.99:raise ValueError('Threshold must be between 0.5 and 0.99.')
            mode=body.get('mode','hybrid')
            if mode not in ('hybrid','bm25','similarity'):raise ValueError('Unknown retrieval mode.')
            neural=None
            if body.get('neural'):
                with LOCK:
                    if MODEL is None:
                        try:
                            from neural import Neural
                            MODEL=Neural()
                        except Exception as ex:raise ValueError('Neural mode unavailable. Install optional dependencies and run setup_models.py. Offline mode is ready. Details: '+str(ex)[:300])
                    neural=MODEL
                    result=audit(m,sources,neural,threshold,mode)
            else:result=audit(m,sources,None,threshold,mode)
            self.send(result)
        except (ValueError,KeyError,TypeError,RuntimeError) as ex:self.send({'error':str(ex)},400)
        except Exception as ex:self.send({'error':f'Processing failed: {type(ex).__name__}: {str(ex)[:300]}'},500)
if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--host', default='127.0.0.1')
    p.add_argument('--port', type=int, default=8765)
    p.add_argument('--no-browser', action='store_true')
    a = p.parse_args()

    srv = ThreadingHTTPServer((a.host, a.port), Handler)

    url = f'http://127.0.0.1:{a.port}'
    print('CitationGuard: ' + url, flush=True)

    if not a.no_browser:
        threading.Timer(
            0.6, lambda: webbrowser.open(url)
        ).start()

    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
