import asyncio, base64, json, os, sys, tempfile, threading, time, unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from bridge import Collector
from shared_state import store, load, clear, normalize, state_dir, TTL_SECONDS, MAX_TEXT

FIXTURE={"title":"GATE practice","origin":"https://example.org","text":"What is a cache hit?","image":None}
# Valid tiny image for checking data transport, not image decoding.
JPEG="data:image/jpeg;base64,"+base64.b64encode(b"\xff\xd8\xff\xe0\x00\x02\xff\xd9").decode()

class StateTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.path=state_dir(self.t.name)
    def tearDown(self): self.t.cleanup()
    def test_empty(self): self.assertIsNone(load(self.path))
    def test_expiry(self):
        result=store(self.path,FIXTURE)
        self.assertEqual(load(self.path,result["captured_at"])["text"],FIXTURE["text"])
        self.assertIsNone(load(self.path,result["expires_at"]))
        self.assertEqual(result["expires_at"]-result["captured_at"],TTL_SECONDS)
    def test_replace_and_clear(self):
        store(self.path,FIXTURE);store(self.path,{**FIXTURE,"text":"replaced"})
        self.assertEqual(load(self.path)["text"],"replaced")
        self.assertEqual((self.path/"latest.json").stat().st_mode&0o777,0o600)
        self.assertEqual([p.name for p in self.path.iterdir()],["latest.json"])
        clear(self.path); self.assertIsNone(load(self.path))
    def test_validation(self):
        bad=[{**FIXTURE,"extra":1},{**FIXTURE,"text":""},{**FIXTURE,"text":"x"*(MAX_TEXT+1)},
             {**FIXTURE,"origin":"https://example.org?token=secret"},{**FIXTURE,"origin":"file:///etc/test"},
             {**FIXTURE,"image":"data:text/html;base64,PEhUTUw+"},{**FIXTURE,"image":"data:image/jpeg;base64,xxxx"}]
        for payload in bad:
            with self.subTest(payload=str(payload)[:80]),self.assertRaises(ValueError): normalize(payload)
    def test_image(self): self.assertEqual(normalize({**FIXTURE,"image":JPEG})["image"],JPEG)

class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.path=state_dir(self.t.name)
        self.token="a"*43
        self.origin="chrome-extension://"+"a"*32
        self.server=Collector(("127.0.0.1",0),self.path,self.token)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.t.cleanup()
    def call(self,route="/snapshot",payload=FIXTURE,token=None,origin=None,method="POST"):
        headers={"Authorization":"Bearer "+(self.token if token is None else token),
                 "Origin":self.origin if origin is None else origin,"Content-Type":"application/json"}
        r=Request(f"http://127.0.0.1:{self.server.server_port}"+route,
                  data=json.dumps(payload).encode() if method=="POST" else None,headers=headers,method=method)
        try:
            with urlopen(r,timeout=3) as out: return out.status,json.loads(out.read() or b"{}")
        except HTTPError as e: return e.code,json.loads(e.read() or b"{}")
    def test_auth_and_origin(self):
        self.assertEqual(self.call(token="wrong")[0],401)
        self.assertEqual(self.call(origin="https://example.org")[0],403)
        self.assertIsNone(load(self.path))
    def test_valid_share_and_revoke(self):
        self.assertEqual(self.call()[0],200)
        self.assertEqual(load(self.path)["text"],FIXTURE["text"])
        self.assertEqual(self.call("/clear",{})[0],200)
        self.assertIsNone(load(self.path))
    def test_no_http_read(self):
        self.call()
        self.assertEqual(self.call(method="GET")[0],404)
    def test_invalid_update_preserves_snapshot(self):
        self.call()
        self.assertEqual(self.call(payload={**FIXTURE,"origin":"https://example.org/private"})[0],400)
        self.assertEqual(load(self.path)["text"],FIXTURE["text"])
    def test_expiration_cleanup(self):
        self.call()
        p=self.path/"latest.json"
        d=json.loads(p.read_text());d["expires_at"]=time.time()-1;p.write_text(json.dumps(d))
        self.server.expire();self.assertFalse(p.exists())

class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_protocol_and_revoke(self):
        with tempfile.TemporaryDirectory() as directory:
            path=state_dir(directory)
            params=StdioServerParameters(command=sys.executable,args=[str(Path(__file__).parents[1]/"mcp_server.py"),"--state-dir",directory])
            async with stdio_client(params) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    tools=(await session.list_tools()).tools
                    self.assertEqual([t.name for t in tools],["read_shared_page"])
                    self.assertTrue(tools[0].annotations.readOnlyHint)
                    empty=await session.call_tool("read_shared_page",{})
                    self.assertIn("No unexpired page",empty.content[0].text)
                    store(path,{**FIXTURE,"image":JPEG})
                    answer=await session.call_tool("read_shared_page",{})
                    self.assertFalse(answer.isError, answer)
                    self.assertEqual(len(answer.content),1)
                    self.assertEqual(json.loads(answer.content[0].text)["text"],FIXTURE["text"])
                    self.assertTrue(json.loads(answer.content[0].text)["screenshot_available"])
                    image=await session.call_tool("read_shared_page",{"include_screenshot":True})
                    self.assertFalse(image.isError)
                    self.assertEqual(image.content[1].type,"image")
                    self.assertEqual(image.content[1].data,JPEG.split(",",1)[1])
                    clear(path)
                    revoked=await session.call_tool("read_shared_page",{})
                    self.assertIn("No unexpired page",revoked.content[0].text)

if __name__=="__main__":unittest.main()
