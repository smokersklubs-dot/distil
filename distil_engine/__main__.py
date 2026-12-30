import argparse
import json
import os
from pathlib import Path
from .core import Registry, DistilError, import_markdown, check_text, scan, validate_skill
from .benchmark import LocalModel, propose, run_benchmark, improve
from .interfaces import serve, mcp

def main():
    p=argparse.ArgumentParser(prog="distil")
    p.add_argument("--db",default=os.getenv("DISTIL_DB","distil.sqlite3"))
    sub=p.add_subparsers(dest="command",required=True)
    def cmd(name,*args):
        c=sub.add_parser(name)
        for arg in args: c.add_argument(arg)
        return c
    cmd("import-fiches","directory")
    cmd("add","file")
    cmd("import-candidates","directory")
    cmd("list")
    cmd("stats")
    cmd("search","query")
    cmd("similar","id")
    cmd("scan","file")
    extract=cmd("extract","file"); extract.add_argument("--model",required=True); extract.add_argument("--public",action="store_true"); extract.add_argument("--authorized",action="store_true")
    bench=cmd("benchmark","id","cases");bench.add_argument("--model",required=True);bench.add_argument("--trials",type=int,default=3);bench.add_argument("--version",type=int)
    imp=cmd("improve","id","benchmark");imp.add_argument("--version",required=True,type=int);imp.add_argument("--model",required=True)
    rev=cmd("review","id");rev.add_argument("--version",required=True,type=int); rev.add_argument("--decision",choices=["approve","reject","revoke"],required=True);rev.add_argument("--reviewer",required=True);rev.add_argument("--note",required=True);rev.add_argument("--benchmark")
    api=cmd("serve");api.add_argument("--port",type=int,default=8765)
    api.add_argument("--include-private",action="store_true")
    mc=cmd("mcp");mc.add_argument("--include-private",action="store_true")
    a=p.parse_args()
    reg=None
    try:
        if a.command=="serve": serve(a.db,a.port,os.getenv("DISTIL_TOKEN"),a.include_private); return
        if a.command=="mcp": mcp(a.db,a.include_private); return
        if a.command=="scan":
            findings=scan(Path(a.file).read_text(encoding="utf-8"))
            print(json.dumps({"findings":findings}));raise SystemExit(2 if findings else 0)
        reg=Registry(a.db)
        if a.command=="import-fiches":
            out=[]
            for path in sorted(Path(a.directory).glob("fiche-*.md")):
                try: item=reg.add(import_markdown(path));out.append({"id":item["id"],"version":item["version"],"status":item["status"]})
                except DistilError as e: out.append({"file":path.name,"status":"blocked","reason":str(e)})
        elif a.command=="import-candidates":
            files=sorted(Path(a.directory).glob("*.json"))
            if not files: raise DistilError("No candidates found")
            drafts=[validate_skill(json.loads(f.read_text(encoding="utf-8"))) for f in files]
            if any(d.get("qualification")!="external" or d["scope"]!="private" for d in drafts):
                raise DistilError("Imported drafts must be private and require external qualification")
            out=[{k:item[k] for k in ("id","version","status","qualification")} for item in map(reg.add,drafts)]
        elif a.command=="add": out=reg.add(json.loads(Path(a.file).read_text(encoding="utf-8")))
        elif a.command=="list": out=reg.list()
        elif a.command=="stats": out=reg.stats()
        elif a.command=="search": out=reg.search(a.query,approved_only=False)
        elif a.command=="similar": out=reg.similar(a.id)
        elif a.command=="extract":
            if not a.authorized: raise DistilError("Pass --authorized only for explicitly authorized sanitized sessions")
            data=propose(Path(a.file).read_text(encoding="utf-8"),LocalModel(a.model),"public" if a.public else "private")
            out=reg.add(data)
        elif a.command=="benchmark":
            item=reg.get(a.id,a.version)
            cases=json.loads(Path(a.cases).read_text(encoding="utf-8"))
            report=run_benchmark(item,cases,LocalModel(a.model),a.model,a.trials,"local-model")
            out={"benchmark_id":reg.record_benchmark(a.id,item["version"],report),**report}
        elif a.command=="improve":
            item=reg.get(a.id,a.version)
            out=reg.add(improve(item,reg.benchmark_report(a.benchmark),LocalModel(a.model)))
        elif a.command=="review": out=reg.review(a.id,a.version,a.decision,a.reviewer,a.note,a.benchmark)
        print(json.dumps(out,ensure_ascii=False,indent=2))
    except (DistilError,OSError,KeyError,TypeError,ValueError):
        # Do not echo raw inputs or exception payloads, which may contain secrets.
        p.exit(2,"DISTIL: operation rejected or unavailable; verify inputs and local configuration.\n")
    finally:
        if reg is not None: reg.close()

if __name__=="__main__": main()
