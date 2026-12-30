"""Reference Ollobu adapter; not installed in Ollobu. Read-only and loopback."""
import json
import urllib.request
from urllib.parse import urlencode

def approved_skills(query, token, port=8765):
    if not isinstance(port,int) or not 1<=port<=65535:
        raise ValueError("Invalid port")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request(
        "http://127.0.0.1:"+str(port)+"/v1/search?"+urlencode({"query":query}),
        headers={"Authorization":"Bearer "+token})
    with opener.open(req,timeout=10) as result:
        return json.loads(result.read(2_000_000))
