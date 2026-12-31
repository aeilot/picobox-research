# minimal stand-in for `requests` so the official verifiers run on a bare python image
import json as _j, urllib.request as _u, urllib.error as _e
class ConnectionError(Exception): pass
class Timeout(Exception): pass
class R:
    def __init__(s,c,b): s.status_code=c; s.content=b; s.text=b.decode('utf8','replace'); s.ok=c<400
    def json(s): return _j.loads(s.content)
    def raise_for_status(s):
        if s.status_code>=400: raise Exception(s.status_code)
def _r(m,url,json=None,timeout=10,**k):
    d=None if json is None else _j.dumps(json).encode()
    try:
        with _u.urlopen(_u.Request(url,data=d,method=m,headers={'Content-Type':'application/json'}),timeout=timeout) as r: return R(r.status,r.read())
    except _e.HTTPError as e: return R(e.code,e.read())
def get(u,**k): return _r('GET',u,**k)
def put(u,**k): return _r('PUT',u,**k)
def post(u,**k): return _r('POST',u,**k)
