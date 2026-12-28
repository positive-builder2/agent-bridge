#!/usr/bin/env python3
"""Loopback-only writer: no read endpoint, no account access, no background browser capture."""
import argparse, hmac, json, secrets, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from shared_state import MAX_BODY, state_dir, store, load, clear

class Collector(HTTPServer):
    def __init__(self, address, path, token):
        self.state=path; self.token=token; self.deadline=0; self.lock=threading.Lock()
        super().__init__(address, Handler)
    def finish_request(self,request,client_address):
        request.settimeout(5)
        super().finish_request(request,client_address)
    def expire(self):
        with self.lock:
            if load(self.state) is None: clear(self.state)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def acceptable_origin(self):
        origin=self.headers.get("Origin","")
        return origin.startswith("chrome-extension://") and len(origin)==len("chrome-extension://")+32 and all(c in "abcdefghijklmnop" for c in origin.split("://",1)[1])
    def valid_host(self): return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"
    def reply(self,code,body=None):
        self.send_response(code)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        if self.acceptable_origin():
            self.send_header("Access-Control-Allow-Origin",self.headers["Origin"])
            self.send_header("Vary","Origin")
        data=json.dumps(body or {}).encode()
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_OPTIONS(self):
        if not self.valid_host() or not self.acceptable_origin() or self.path not in {"/snapshot","/clear"}:
            return self.reply(403)
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin",self.headers["Origin"])
        self.send_header("Vary","Origin")
        self.send_header("Access-Control-Allow-Methods","POST")
        self.send_header("Access-Control-Allow-Headers","Authorization, Content-Type")
        self.end_headers()
    def do_POST(self):
        if not self.valid_host() or not self.acceptable_origin(): return self.reply(403)
        if self.path not in {"/snapshot","/clear"}: return self.reply(404)
        expected="Bearer "+self.server.token
        if not hmac.compare_digest(self.headers.get("Authorization",""),expected): return self.reply(401)
        if self.headers.get("Content-Type","").split(";")[0]!="application/json": return self.reply(415)
        try: n=int(self.headers.get("Content-Length","-1"))
        except ValueError: return self.reply(400)
        if n<0 or n>MAX_BODY: return self.reply(413)
        try: payload=json.loads(self.rfile.read(n))
        except (ValueError,UnicodeDecodeError): return self.reply(400)
        with self.server.lock:
            if self.path=="/clear":
                clear(self.server.state)
                return self.reply(200,{"cleared":True})
            try: item=store(self.server.state,payload)
            except (ValueError,TypeError,UnicodeError): return self.reply(400)
        return self.reply(200,{"expires_at":item["expires_at"]})
    def do_GET(self): return self.reply(404)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state-dir")
    args=p.parse_args()
    path=state_dir(args.state_dir)
    token=secrets.token_urlsafe(32)
    server=Collector(("127.0.0.1",8765),path,token)
    clear(path)
    server.timeout=1
    print("Study Bridge is running on 127.0.0.1:8765.\nPairing code:",token,flush=True)
    print("Paste the pairing code in your extension, not in ChatGPT. Ctrl+C to stop and revoke.",flush=True)
    try:
        while True:
            server.handle_request()
            server.expire()
    except KeyboardInterrupt: pass
    finally:
        clear(path);server.server_close()
if __name__=="__main__":main()
