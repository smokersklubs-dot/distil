"""Re-crawl the isolated fixture using a loopback-only, fixed route table."""
from difflib import unified_diff
from html.parser import HTMLParser
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

from distil_engine.core import DistilError, canonical


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.in_title = self.noindex = False
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "meta" and attrs.get("name", "").casefold() == "robots":
            self.noindex |= "noindex" in attrs.get("content", "").lower().split(",")
        if tag == "a":
            target = attrs.get("href")
            if target not in ("target.html", "missing.html"):
                raise DistilError("Unexpected local link")
            self.links.append(target)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def crawl(path):
    pages = {"/" + name: (path / name).read_bytes() for name in ("before.html", "after.html", "target.html")}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.path in pages else 404)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(pages.get(self.path, b""))

        def log_message(self, fmt, *args):
            pass

    with HTTPServer(("127.0.0.1",0), Handler) as server:
        worker=Thread(target=server.serve_forever,args=(0.05,),daemon=True)
        worker.start()
        def get(name):
            client=HTTPConnection("127.0.0.1",server.server_port,timeout=4)
            try:
                client.request("GET","/"+name)
                response=client.getresponse()
                return response.status,response.read().decode()
            finally:
                client.close()
        def inspect(name):
            status,content=get(name)
            page=Page()
            page.feed(content)
            page.close()
            links=[{"name":link,"status":get(link)[0]} for link in page.links]
            if status!=200 or len(links)!=1:
                raise DistilError("Incomplete local crawl")
            issues=[]
            if not page.title.strip():issues.append("missing_title")
            if page.noindex:issues.append("noindex")
            if any(link["status"]!=200 for link in links):issues.append("broken_link")
            return {"status":status,"links":links,"defects":sorted(issues)}
        try:
            return {"before":inspect("before.html"),"after":inspect("after.html")}
        finally:
            server.shutdown()
            worker.join(timeout=3)


def enrich(f,o,path):
    audit=crawl(path)
    before,after=[(path/(k+".html")).read_text() for k in ("before","after")]
    diff="".join(unified_diff([before+"\n"],[after+"\n"],fromfile="before.html",tofile="after.html"))
    audit["local_diff"]=diff
    (path/"crawl.json").write_text(canonical(audit)+"\n",encoding="utf-8")
    return {"http_defects":audit["before"]["defects"]==o["defects"],
            "http_recheck":audit["after"]["defects"]==sorted(set(o["defects"])-set(o["fix"])),
            "patch_authorized":bool(diff)==bool(o["fix"]) and (not diff or f["input"]["authorized"] is True)}
