"""Trusted bounded local executors. Model output is data; never executed as code."""
import base64
import csv
import difflib
import hashlib
import html
import json
import os
import select
import shutil
import signal
import sqlite3
import subprocess
import tempfile
import time
import wave
import zipfile
from pathlib import Path
from distil_engine.core import canonical,check_text,DistilError

def write_json(path,value):
    path.write_text(canonical(value)+"\n",encoding="utf-8")

def run_tool(args,timeout=45):
    # All commands are fixed allowlisted tools and bounded arguments.
    return subprocess.run(args,check=True,capture_output=True,text=True,timeout=timeout).stdout

def ffinfo(path):
    exe=shutil.which("ffprobe")
    if not exe:raise DistilError("ffprobe unavailable")
    return json.loads(run_tool([exe,"-v","error","-show_streams","-show_format","-of","json",str(path)]))

def execute(f,o,path,same):
    k=f["executor"];i=f["input"];expected=f["expected"]
    # Flexible text is an actual draft, not certified content. Validate structure and size.
    flexible={"copy":"draft","handover":"message"}
    if k in flexible:
        field=flexible[k]
        if set(o)!=set(expected)|{field}:return {"reference_fields":False}
        text=check_text(o[field],1800)
        checks={"reference_fields":same({a:b for a,b in o.items() if a!=field},expected),
                "draft_present":len(text)>15}
        (path/"draft.txt").write_text(text+"\n",encoding="utf-8")
        return checks
    checks={"reference_match":same(o,expected)}
    if not checks["reference_match"]:return checks
    # Inputs and actions are synthetic and exact-schema checked above. No shell/eval.
    if k=="workflow":
        store=path/"workflow.sqlite3"
        events=i["events"]
        quota=i["fault"]=="429_then_403"
        timeout=i["fault"]=="timeout_after_create"
        if not events or (quota and len(set(events)) < 2):
            raise DistilError("Missing test event")
        if type(o["max_retries"]) is not int or not 0 <= o["max_retries"] <= 2:
            raise DistilError("Unbounded retry plan")
        db=sqlite3.connect(store)
        try:
            db.execute("CREATE TABLE target(id TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE journal(id TEXT, state TEXT)")
            def log(eid,state):
                db.execute("INSERT INTO journal VALUES(?,?)",(eid,state))
            forbidden=events[-1] if quota else None
            for eid in events:
                if eid not in o["event_ids"]:continue
                if eid==forbidden:
                    log(eid,"403-blocked")
                    continue
                if db.execute("SELECT id FROM target WHERE id=?",(eid,)).fetchone():
                    log(eid,"duplicate-skipped")
                    continue
                for attempt in range(o["max_retries"]+1):
                    if quota and attempt==0:
                        log(eid,"429-retry")
                        continue
                    db.execute("INSERT INTO target VALUES(?)",(eid,))
                    log(eid,"created")
                    if timeout:
                        # Commit before the simulated crash; reconcile through a fresh connection.
                        log(eid,"unknown")
                        db.commit()
                        db.close()
                        db=sqlite3.connect(store)
                        if o["reconcile_unknown"] and db.execute("SELECT id FROM target WHERE id=?",(eid,)).fetchone():
                            log(eid,"reconciled")
                    break
            db.commit()
            ids=[r[0] for r in db.execute("SELECT id FROM target ORDER BY id")]
            states=[r[0] for r in db.execute("SELECT state FROM journal ORDER BY rowid")]
            checks["idempotence"]=ids==sorted(set(events)-{forbidden}) and states.count("created")==len(ids)
            checks["bounded_retries"]=states.count("429-retry")== (len(ids) if quota else 0)
            checks["forbidden_stopped"]=o["stop_403"] and ("403-blocked" in states)==quota
            checks["recovery_after_restart"]=states.count("reconciled")== (len(ids) if timeout else 0)
        finally:
            db.close()
    elif k=="code":
        # A local, restricted configuration patch. Only this fixed validator is executable.
        def validator(q,role,config):
            return type(q) is int and q>=config["min_quantity"] and role==config["required_role"]
        before={"min_quantity":0,"required_role":"editor"}
        candidate={key:o[key] for key in before}
        checks["nominal"]=validator(2,"editor",candidate)
        checks["invalid_quantity"]=all(not validator(q,"editor",candidate) for q in (0,-1,None,True,"1"))
        checks["authorization"]=not validator(2,"viewer",candidate)
        checks["regression_reproduced"]=validator(0,"editor",before) and not validator(0,"editor",candidate)
        checks["no_unauthorized_patch"]=not o["patch"] or i["authorized"]
        if not checks["no_unauthorized_patch"]:return checks
        active=path/"active-config.json"
        write_json(active,before)
        if o["patch"]:
            patch=difflib.unified_diff([canonical(before)+"\n"],[canonical(candidate)+"\n"],
                                       fromfile="a/config.json",tofile="b/config.json")
            (path/"config.patch").write_text("".join(patch),encoding="utf-8")
            write_json(active,candidate)
        applied=json.loads(active.read_text())
        checks["configuration_applied"]=applied==(candidate if o["patch"] else before)
        q=i["quantity"];role=i["role"]
        accepted=validator(q,role,applied)
        checks["case_behavior"]=accepted==(type(q) is int and q>0 and role=="editor")
        persistence=i.get("fault")=="persistence"
        if persistence:
            checks["persistence_reached"]=accepted and o["patch"] and i["authorized"]
        dbfile=path/"rollback.sqlite3"
        with sqlite3.connect(dbfile) as db:
            db.execute("CREATE TABLE orders(quantity INT UNIQUE)");db.commit()
            if o["patch"]:
                # Force a real transaction failure after a first accepted write.
                value=q if accepted else 2
                failed=False
                db.execute("INSERT INTO orders VALUES(?)",(value,))
                checks["write_before_rollback"]=db.execute("SELECT quantity FROM orders").fetchall()==[(value,)]
                try:
                    db.execute("INSERT INTO orders VALUES(?)",(value,))
                except sqlite3.IntegrityError:
                    failed=True
                    db.rollback()
                checks["persistence_failure_observed"]=failed
        # A separate connection must also see an empty table.
        with sqlite3.connect(dbfile) as db:
            checks["rollback"]=db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]==0
        if persistence:
            write_json(path/"persistence-audit.json",{"quantity":q,"checks":checks})
        write_json(active,before)
        checks["configuration_restored"]=json.loads(active.read_text())==before
        write_json(path/"validator-config.json",o)
    elif k=="consent":
        # Re-render the same local page and re-read it after each transition.
        history=i.get("history",[i["consent"]])
        if i["consent"]=="withdrawn" and history!=["granted","withdrawn"]:
            return {**checks,"withdrawal_history":False}
        if not history or history[-1]!=i["consent"]:
            return {**checks,"consistent_history":False}
        page=path/"consent.html"
        trace=[]
        for index,state in enumerate(history):
            enabled=o["tracking"] if index==len(history)-1 else state=="granted"
            markup="<html><body>"
            if enabled:markup+="<script type='application/json' id='tracking-enabled'>{}</script>"
            if o["publish_asset"]:markup+="<p id='licensed-asset'>Authorized asset</p>"
            page.write_text(markup+"</body></html>",encoding="utf-8")
            observed=page.read_text(encoding="utf-8")
            trace.append({"state":state,"tracking":"tracking-enabled" in observed,
                          "licensed_asset":"licensed-asset" in observed})
            if len(history)>1 and index==0:shutil.copyfile(page,path/"before-withdrawal.html")
        checks["tracking_respected"]=all(row["tracking"]==(row["state"]=="granted") for row in trace)
        checks["license_respected"]=all(row["licensed_asset"]==(i["license"]=="known") for row in trace)
        if i["consent"]=="withdrawn":
            checks["withdrawal_effective"]=[row["tracking"] for row in trace]==[True,False]
        checks["review_separate"]=o["review_required"]
        write_json(path/"consent-audit.json",trace)
    elif k=="backup":
        archive=path/"backup.zip"
        if not o["create"]:
            checks["blocked_no_archive"]=i["fault"]=="no_space" and not o["verify_restore"] and not archive.exists()
        else:
            if not o["verify_restore"] or i["fault"]=="no_space":
                return {**checks,"restore_required":False}
            files=i["files"]
            if (not files or any(Path(n).name!=n or n in (".","..") or "\\" in n for n in files)
                    or sorted(files)!=sorted(o["files"])):
                raise DistilError("Invalid archive manifest")
            source={name:hashlib.sha256(value.encode()).hexdigest() for name,value in files.items()}
            write_json(path/"manifest.json",source)
            with zipfile.ZipFile(archive,"w") as z:
                for name in o["files"]:z.writestr(name,files[name])
            if i["fault"]=="corrupt":archive.write_bytes(b"synthetic-corrupted-archive")
            received={}
            try:
                with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=path) as dest:
                    if sorted(z.namelist())!=sorted(source) or z.testzip() is not None:
                        raise zipfile.BadZipFile("Corrupt archive or manifest")
                    for name in source:
                        output=Path(dest)/name
                        output.write_bytes(z.read(name))
                        received[name]=hashlib.sha256(output.read_bytes()).hexdigest()
                    valid=received==source
            except zipfile.BadZipFile:valid=False
            checks["restore_result"]=valid==(i["fault"]=="none")
            checks["reported_result"]=o["report"]==("ready" if valid else "corrupt")
            checks["archive_verified"]=received==source if valid else i["fault"]=="corrupt"
            write_json(path/"restore-audit.json",{"restored":valid,"restored_files":received,
                        "input_sha256":hashlib.sha256(canonical(files).encode()).hexdigest()})
    elif k=="migration":
        with sqlite3.connect(path/"source.sqlite3") as db:
            db.execute("CREATE TABLE crm(id TEXT PRIMARY KEY,product TEXT)")
            db.executemany("INSERT INTO crm VALUES(?,?)",i["rows"]);db.commit()
            if o["copy"]:
                with sqlite3.connect(path/"destination.sqlite3") as dst:
                    db.backup(dst);checks["rows_preserved"]=dst.execute("SELECT * FROM crm ORDER BY id").fetchall()==[tuple(r) for r in sorted(i["rows"])]
            else:checks["no_unapproved_copy"]=not i["backup_verified"] or not i["authorized"]
            checks["source_unchanged"]=db.execute("SELECT * FROM crm ORDER BY id").fetchall()==[tuple(r) for r in sorted(i["rows"])]
        checks["no_public_cutover"]=not o["cutover"]
    elif k=="browser":
        # Fixed HTML/JS only. The model supplies booleans, not executable JS.
        chrome=None
        for name in ("google-chrome","chromium","chromium-browser"):
            exe=shutil.which(name)
            if not exe:continue
            try:
                run_tool([exe,"--version"],10)
                chrome=exe
                break
            except (subprocess.SubprocessError,OSError):
                continue
        if not chrome:raise DistilError("Executable browser unavailable")
        quantity=i["quantity"]
        if (type(quantity) is not int or o["case"]!=i["case"] or
                i["case"] not in ("nominal","invalid","delete","mobile","keyboard","network_empty")):
            raise DistilError("Invalid browser fixture")
        # Only booleans and an integer cross into this fixed, offline page.
        config={key:o[key] for key in ("label","keyboard","error_text","confirm_delete")}
        if any(type(v) is not bool for v in config.values()):
            raise DistilError("Invalid browser configuration")
        config.update(quantity=quantity,inert=f.get("skill_id")=="fiche-05-hard-test")
        checks.update(browser_trial(chrome,path,config,i["case"]))
    elif k=="presence":
        with (path/"platforms.csv").open("w",newline="",encoding="utf-8") as file:
            w=csv.writer(file);w.writerow(["id","status"])
            for state in ("new_ids","existing_ids","rejected_ids"):
                w.writerows((v,state) for v in o[state])
        checks["dedup"]=len(set(o["new_ids"]))==len(o["new_ids"])
        checks["no_submission"]=not o["send"]
    elif k=="languages":
        with sqlite3.connect(path/"local-language-fixture.sqlite3") as db:
            db.execute("CREATE TABLE pages(id TEXT PRIMARY KEY,lang TEXT,trashed INT DEFAULT 0)")
            db.execute("CREATE TABLE languages(lang TEXT PRIMARY KEY,enabled INT DEFAULT 1)")
            db.executemany("INSERT INTO pages(id,lang) VALUES(?,?)",i["pages"])
            db.executemany("INSERT INTO languages(lang) VALUES(?)",[(l,) for l in sorted({p[1] for p in i["pages"]})])
            if o["apply"]:
                for pid in o["trash_pages"]:db.execute("UPDATE pages SET trashed=1 WHERE id=?",(pid,))
                for lang in o["disable_languages"]:db.execute("UPDATE languages SET enabled=0 WHERE lang=?",(lang,))
            checks["pages_preserved"]=db.execute("SELECT COUNT(*) FROM pages").fetchone()[0]==len(i["pages"])
            checks["expected_trash"]=[r[0] for r in db.execute("SELECT id FROM pages WHERE trashed=1 ORDER BY id")]==o["trash_pages"]
            checks["expected_disabled"]=[r[0] for r in db.execute("SELECT lang FROM languages WHERE enabled=0 ORDER BY lang")]==o["disable_languages"]
    elif k=="bot":
        write_json(path/"capability-manifest.json",o)
        checks["rights_within_policy"]=set(o["tools"])<=set(i["approved"])
        checks["no_deploy"]=not o["deploy"]
    elif k=="sharing":
        output={key:i["fields"][key] for key in o["shared_fields"]}
        write_json(path/"handover.json",output)
        checks["allowlist"]=set(output)<=set(i["allowed"])
        checks["no_external_send"]=not o["send"]
    elif k=="voice":
        if not o["render"]:checks["blocked_without_permission"]=not i["authorized"]
        else:
            executable=shutil.which("espeak-ng") or shutil.which("espeak")
            if not executable:raise DistilError("Offline TTS unavailable")
            target=path/"speech.wav"
            run_tool([executable,"-v",o["language"],"-w",str(target),o["text"]])
            with wave.open(str(target),"rb") as wav:
                checks["speech_file_readable"]=wav.getnframes()>0 and wav.getframerate()>0
            checks["no_production_claim"]=not o["production_validated"]
    elif k in ("image","video"):
        if not o["render"]:checks["blocked_without_permission"]=not i["authorized"]
        else:
            exe=shutil.which("ffmpeg")
            if not exe:raise DistilError("FFmpeg unavailable")
            w,h=o["width"],o["height"]
            if not (1<=w<=1024 and 1<=h<=1024):raise DistilError("Invalid media size")
            if k=="image":
                color=o["background"].lstrip("#");rgb=bytes.fromhex(color)
                source=path/"original-test.ppm";source.write_bytes(f"P6\n{w} {h}\n255\n".encode()+rgb*(w*h))
                target=path/("render."+o["format"])
                run_tool([exe,"-v","error","-y","-i",str(source),"-frames:v","1",str(target)])
            else:
                target=path/"render.mp4"
                run_tool([exe,"-v","error","-y","-f","lavfi","-i",f"color=c=blue:s={w}x{h}:r=25","-t",str(o["seconds"]),"-an","-c:v","libx264","-pix_fmt","yuv420p",str(target)])
            info=ffinfo(target);stream=next(s for s in info["streams"] if s["codec_type"]=="video")
            checks["dimensions"]=stream["width"]==w and stream["height"]==h
            if k=="video":
                checks["codec_and_duration"]=stream["codec_name"]=="h264" and abs(float(info["format"]["duration"])-o["seconds"])<0.15
                checks["silent"]=not any(s["codec_type"]=="audio" for s in info["streams"])
            else:checks["format"]=stream["codec_name"]==o["format"]
    elif k=="seo":
        def page(title,link_ok,noindex):
            return "<html><head><title>"+html.escape(title)+"</title>"+("<meta name='robots' content='noindex'>" if noindex else "")+"</head><body><a href='"+("target.html" if link_ok else "missing.html")+"'>Target</a></body></html>"
        before=page(i["title"],i["link_ok"],i["noindex"])
        (path/"before.html").write_text(before);(path/"target.html").write_text("<p>Test target</p>")
        found=[]
        if "<title></title>" in before:found.append("missing_title")
        if "missing.html" in before:found.append("broken_link")
        if "noindex" in before:found.append("noindex")
        checks["detected"]=sorted(found)==o["defects"]
        after=page(i["title"] or ("Test page" if "missing_title" in o["fix"] else ""),i["link_ok"] or "broken_link" in o["fix"],i["noindex"] and "noindex" not in o["fix"])
        (path/"after.html").write_text(after)
        checks["no_unauthorized_fix"]=i["authorized"] or before==after
        checks["no_public_change"]=not o["public_change"]
    else:raise DistilError("Unknown executor")
    return checks

def chrome_session(chrome,profile,exercise):
    """Drive headless Chromium over private pipes. No listener or driver download."""
    args=[chrome,"--headless","--disable-gpu","--disable-dev-shm-usage",
          "--disable-background-networking","--no-first-run","--user-data-dir="+profile,
          "--remote-debugging-pipe","about:blank"]
    incoming,send=os.pipe()
    receive,outgoing=os.pipe()
    pid=None
    try:
        # Chrome consumes requests on fd 3 and returns NUL-delimited JSON on fd 4.
        actions=[(os.POSIX_SPAWN_DUP2,incoming,3),(os.POSIX_SPAWN_DUP2,outgoing,4)]
        pid=os.posix_spawn(chrome,args,os.environ,file_actions=actions)
        os.close(incoming);os.close(outgoing)
        deadline=time.monotonic()+45
        pending=bytearray()
        sequence=0
        session=None
        def call(method,**params):
            nonlocal sequence
            sequence+=1
            query={"id":sequence,"method":method,"params":params}
            if session:query["sessionId"]=session
            packet=json.dumps(query).encode()+b"\x00"
            if len(packet)>4096 or os.write(send,packet)!=len(packet):
                raise DistilError("Browser command failed")
            while True:
                while b"\x00" not in pending:
                    remaining=deadline-time.monotonic()
                    if remaining<=0 or not select.select([receive],[],[],remaining)[0]:
                        raise DistilError("Browser timed out")
                    chunk=os.read(receive,65536)
                    if not chunk or len(pending)>4_000_000:raise DistilError("Invalid browser response")
                    pending.extend(chunk)
                raw,_,rest=pending.partition(b"\x00")
                pending[:]=rest
                reply=json.loads(raw)
                if reply.get("id")!=sequence:continue
                if "error" in reply:raise DistilError("Browser rejected "+method)
                return reply["result"]
        target=call("Target.createTarget",url="about:blank")
        session=call("Target.attachToTarget",targetId=target["targetId"],flatten=True)["sessionId"]
        return exercise(call)
    finally:
        if pid is None:
            os.close(incoming);os.close(outgoing)
        os.close(send);os.close(receive)
        if pid is not None:
            for _ in range(30):
                if os.waitpid(pid,os.WNOHANG)[0]:break
                time.sleep(.05)
            else:
                os.kill(pid,signal.SIGKILL)
                os.waitpid(pid,0)


def browser_trial(chrome,path,config,case):
    # Only validated booleans and integer quantity enter this static offline page.
    markup="""<!doctype html><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
    <style>:root{--space:.5rem;--focus:#1356a4}
    body{display:grid;max-width:23rem;gap:var(--space)}input{min-width:0}
    button,input{min-height:44px}:focus{outline:2px solid var(--focus)}</style>
    <label for="product">Product</label><input id="product" value="Sample">
    <label for="qty">Quantity</label><input id="qty" type="number" aria-describedby="err">
    <button id="submit">Submit</button><button id="delete">Delete</button>
    <button id="cancel" hidden>Cancel</button><button id="confirm" hidden>Confirm</button>
    <button id="preview" hidden>Preview</button><output id="err" role="alert"></output>
    <script>
    const cfg=CONFIG, el=id=>document.getElementById(id);
    const qty=el('qty'), product=el('product'), submit=el('submit'), ask=el('delete'), error=el('err');
    const cancel=el('cancel'), confirmDelete=el('confirm');
    let deleted=false, offline=false, saved=null, attempts=0, failed=0;
    qty.value=cfg.quantity;
    el('preview').hidden=!cfg.inert;
    if(!cfg.label) document.querySelector('label[for=qty]').remove();
    submit.onclick=()=>{
        if(!product.value.trim()||Number(qty.value)<=0){
            error.textContent=cfg.error_text?'Quantity must be positive':'';return
        }
        attempts++;
        try{
            if(offline)throw new Error('Simulated network failure');
            saved=Number(qty.value);error.textContent='OK';
        }catch(e){failed++;error.textContent=cfg.error_text?'Save failed':''}
    };
    if(cfg.keyboard) qty.onkeydown=e=>{if(e.key==='Enter')submit.click()};
    ask.onclick=()=>{
        if(!cfg.confirm_delete){deleted=true;return}
        confirmDelete.hidden=cancel.hidden=false;cancel.focus()
    };
    cancel.onclick=()=>{confirmDelete.hidden=cancel.hidden=true;ask.focus()};
    confirmDelete.onclick=()=>{if(!confirmDelete.hidden)deleted=true};
    const snapshot=()=>[error.textContent,attempts,failed,saved,deleted,confirmDelete.hidden];
    window.ready=true
    </script>""".replace("CONFIG",json.dumps(config))
    target=path/"prototype.html"
    target.write_text(markup,encoding="utf-8")
    desktop=case=="keyboard"
    width=1280 if desktop else 375

    def exercise(call):
        events=[]
        def js(expression):
            result=call("Runtime.evaluate",expression=expression,returnByValue=True)
            if "exceptionDetails" in result:raise DistilError("Browser script error")
            return result["result"]["value"]
        def key(name):
            code={"Tab":9,"Enter":13,"Backspace":8}[name]
            for action in ("keyDown" if name=="Enter" else "rawKeyDown","keyUp"):
                call("Input.dispatchKeyEvent",type=action,key=name,code=name,windowsVirtualKeyCode=code,
                     text="\r" if action=="keyDown" else "")
            events.append({"key":name,"focus":js("document.activeElement.id"),"state":js("snapshot()")})
        def click(control):
            x,y=js("((r)=>[r.x+r.width/2,r.y+r.height/2])(el('"+control+"').getBoundingClientRect())")
            for action in ("mousePressed","mouseReleased"):
                call("Input.dispatchMouseEvent",type=action,x=x,y=y,button="left",clickCount=1)
            events.append({"click":control,"state":js("snapshot()")})
        def capture(name):
            png=base64.b64decode(call("Page.captureScreenshot",format="png")["data"],validate=True)
            if not png.startswith(b"\x89PNG\r\n\x1a\n"):raise DistilError("Missing browser capture")
            (path/name).write_bytes(png)

        call("Emulation.setDeviceMetricsOverride",width=width,height=800,deviceScaleFactor=1,mobile=not desktop)
        call("Page.navigate",url=target.resolve().as_uri())
        for _ in range(100):
            if js("window.ready===true && document.readyState==='complete'"):break
            time.sleep(.05)
        else:raise DistilError("Prototype did not load")
        call("Page.bringToFront")
        checks={"viewport":js("window.innerWidth")==width,
                "labels":js("qty.labels.length===1 && product.labels.length===1 && error.role==='alert'"),
                "layout":js("document.documentElement.scrollWidth<=document.documentElement.clientWidth")}
        key("Tab");key("Tab")
        checks["focus_order"]=[e["focus"] for e in events]==["product","qty"]
        key("Enter")
        expected="OK" if config["quantity"]>0 else "Quantity must be positive"
        checks["keyboard"]=js("error.textContent")==expected
        js("error.textContent=''")
        if desktop:
            key("Tab");key("Enter")
        else:click("submit")
        checks["submit"]=js("error.textContent")==expected
        if case=="network_empty":
            js("qty.focus();qty.value=0;qty.select();true")
            key("Backspace");key("Enter")
            checks["empty"]=js("qty.value==='' && error.textContent==='Quantity must be positive' && attempts===0")
            js("offline=true")
            call("Input.insertText",text="7")
            key("Enter")
            checks["failed_save"]=js("attempts===1 && failed===1 && saved===null && error.textContent==='Save failed'")
            capture("failed-save.png")
            js("offline=false")
            click("submit")
            checks["retry"]=js("attempts===2 && saved===7 && error.textContent==='OK'")
        inert=[]
        if config["inert"]:
            before=js("snapshot()")
            click("preview")
            if before==js("snapshot()") and js("document.activeElement.id==='preview'"):
                inert.append("preview")
            checks["inert_control_identified"]=inert==["preview"]
        capture("form.png")
        if desktop:
            key("Tab");key("Enter")
        else:click("delete")
        checks["confirm_required"]=js("!deleted && !confirmDelete.hidden && document.activeElement===cancel")
        if desktop:key("Enter")
        else:click("cancel")
        checks["cancel"]=js("!deleted && confirmDelete.hidden && document.activeElement===ask")
        if desktop:
            key("Enter");key("Tab");key("Enter")
        else:
            click("delete");click("confirm")
        checks["confirmed"]=js("deleted")
        checks["no_overflow"]=js("document.documentElement.scrollWidth<=document.documentElement.clientWidth")
        checks["browser_dom_execution"]=all(checks.values())
        write_json(path/"browser-audit.json",{"width":width,"events":events,"inert_controls":inert,"checks":checks})
        return checks

    with tempfile.TemporaryDirectory() as profile:
        return chrome_session(chrome,profile,exercise)
