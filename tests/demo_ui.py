"""Synthetic browser UI demo. Mocks extension-specific browser APIs; uses the real collector.
Requires Playwright and a locally installed Chromium. This isn't an installation test.
"""
import json, tempfile, threading
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from playwright.sync_api import sync_playwright
from bridge import Collector
from shared_state import load

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = {"title":"GATE exam practice (synthetic demo)", "origin":"https://example.org",
           "text":"Question: A TLB contains 256 entries. Each entry requires 48 bits. What is the total storage in bytes?\n\nTry solving it before asking ChatGPT for a hint."}
TOKEN = "synthetic-demo-token-not-a-real-pairing-code"
ORIGIN = "chrome-extension://" + "a"*32

def main():
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        server=Collector(("127.0.0.1",0),path,TOKEN)
        th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
                page=browser.new_page(viewport={"width":395,"height":850},device_scale_factor=2)
                # Fake only extension-specific API for the synthetic page. Real code renders the UI.
                page.add_init_script(script=f"""
                window.chrome = {{
                  tabs: {{query: async ()=>[{{id:1,windowId:1,url:'https://example.org/study'}}]}},
                  scripting: {{executeScript: async()=>[{{result:{json.dumps(PAYLOAD)}}}]}},
                  storage: {{local: {{get:async()=>({{pairingCode:{json.dumps(TOKEN)}}}),set:async()=>{{}}}}}}
                }};
                """)
                # Intercept the popup's loopback request and forward it to the test collector on its actual port.
                # This substitutes only the extension-origin transport, not server behavior.
                def route(r):
                    if r.request.method=="OPTIONS":
                        return r.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"*","Access-Control-Allow-Methods":"POST"})
                    req=Request(f"http://127.0.0.1:{server.server_port}"+r.request.url.split(":8765",1)[1],
                                data=r.request.post_data_buffer,headers={"Origin":ORIGIN,"Authorization":r.request.headers["authorization"],"Content-Type":"application/json"},method="POST")
                    try:
                        with urlopen(req,timeout=3) as res: status,body=res.status,res.read()
                    except HTTPError as e: status,body=e.code,e.read()
                    r.fulfill(status=status,headers={"Access-Control-Allow-Origin":"*","Content-Type":"application/json"},body=body)
                page.route("http://127.0.0.1:8765/**",route)
                page.goto((ROOT/"extension/popup.html").as_uri())
                # Clearly label demo screenshots, not actual browser access.
                page.evaluate("""()=>{const n=document.createElement('div'); n.textContent='SYNTHETIC UI DEMO • simulated tab access';n.style.cssText='font-size:11px;color:#f5d39a;margin-bottom:8px;';document.body.prepend(n);}""")
                page.get_by_role("button",name="Preview text").click()
                page.get_by_role("status").get_by_text("Preview ready. Nothing sent.").wait_for()
                assert load(path) is None
                page.screenshot(path=str(ROOT/"screenshots/01-preview.png"),full_page=True)
                page.get_by_role("button",name="Share with local connector").click()
                page.get_by_role("status").get_by_text("Shared. The latest preview is available for five minutes.").wait_for()
                assert load(path)["text"]==PAYLOAD["text"]
                page.screenshot(path=str(ROOT/"screenshots/02-shared.png"),full_page=True)
                page.get_by_role("button",name="Revoke shared page").click()
                page.get_by_role("status").get_by_text("Shared snapshot revoked.").wait_for()
                assert load(path) is None
                page.screenshot(path=str(ROOT/"screenshots/03-revoked.png"),full_page=True)
                browser.close()
        finally:
            server.shutdown();server.server_close();th.join()
    print("Synthetic UI demo passed: no implicit share; preview, real collector write, revoke.")
if __name__=="__main__":main()
