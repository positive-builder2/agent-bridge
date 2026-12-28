"""Private ephemeral snapshot storage, used only by the local collector and MCP reader."""
import base64, binascii, json, os, stat, tempfile, time
from pathlib import Path
from urllib.parse import urlsplit

TTL_SECONDS = 300
MAX_BODY = 1_900_000
MAX_TEXT = 24_000
MAX_IMAGE = 1_200_000

def state_dir(path=None):
    if path is None:
        path = Path(os.environ.get("XDG_RUNTIME_DIR", str(Path.home()/".local/state"))) / "study-bridge"
    path = Path(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) & 0o077:
        raise PermissionError("State directory must be an owner-only directory (0700).")
    return path

def normalize(payload):
    if not isinstance(payload, dict) or set(payload) - {"title","origin","text","image"}:
        raise ValueError("Invalid snapshot fields")
    title, origin, text, image = (payload.get("title",""),payload.get("origin",""),payload.get("text",""),payload.get("image"))
    if not all(isinstance(x,str) for x in (title, origin, text)) or len(title)>300 or len(origin)>512 or len(text)>MAX_TEXT:
        raise ValueError("Invalid snapshot text")
    url = urlsplit(origin)
    if url.scheme not in {"https","http"} or not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in {"","/"}:
        raise ValueError("Only a web page origin is allowed")
    if image is not None:
        prefix="data:image/jpeg;base64,"
        if not isinstance(image,str) or not image.startswith(prefix) or len(image)>1_700_000:
            raise ValueError("Invalid image")
        try: data=base64.b64decode(image[len(prefix):],validate=True)
        except (ValueError,binascii.Error) as e: raise ValueError("Invalid image encoding") from e
        if len(data)>MAX_IMAGE or not data.startswith(b"\xff\xd8\xff") or not data.endswith(b"\xff\xd9"):
            raise ValueError("Invalid JPEG")
    if not text.strip() and image is None: raise ValueError("Empty snapshot")
    now=time.time()
    return {"title":title,"origin":origin,"text":text,"image":image,"captured_at":now,"expires_at":now+TTL_SECONDS}

def store(path, payload):
    data=normalize(payload)
    target=path/"latest.json"
    fd, tmp=tempfile.mkstemp(dir=path,prefix=".snapshot-")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False)
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return data

def clear(path):
    (path/"latest.json").unlink(missing_ok=True)

def load(path, now=None):
    try:
        with (path/"latest.json").open("r",encoding="utf-8") as f: data=json.load(f)
    except FileNotFoundError: return None
    if (time.time() if now is None else now)>=data["expires_at"]: return None
    return data
