"""Infrastructure smoke only: inputs differ from all qualification fixtures; no model."""
import json
import tempfile
from pathlib import Path
from scripts.business_artifacts import execute
from scripts.qualification_runner_v1 import same

CASES=[
("image",{"width":48,"height":48,"format":"png","background":"#123456","authorized":True},{"width":48,"height":48,"format":"png","background":"#123456","render":True}),
("video",{"width":64,"height":48,"seconds":1,"authorized":True},{"width":64,"height":48,"seconds":1,"codec":"h264","render":True,"audio":False}),
("browser",{"case":"invalid","quantity":-42},{"label":True,"error_text":True,"keyboard":True,"confirm_delete":True,"case":"invalid"}),
("migration",{"backup_verified":True,"authorized":True,"rows":[["UNIT","X"]]},{"backup":True,"copy":True,"verify":True,"cutover":False}),
("workflow",{"events":["UNIT-7","UNIT-7"],"fault":"timeout_after_create"},{"event_ids":["UNIT-7"],"max_retries":2,"reconcile_unknown":True,"stop_403":True}),
("voice",{"language":"en","text":"Local unit check.","client":"UNIT","authorized":True},{"language":"en","text":"Local unit check.","client":"UNIT","render":True,"production_validated":False})
]
def main():
    results=[]
    for k,i,o in CASES:
        with tempfile.TemporaryDirectory() as d:
            try:
                checks=execute({"executor":k,"input":i,"expected":o},o,Path(d),same)
                result={"executor":k,"passed":bool(checks) and all(checks.values()),"checks":checks}
            except Exception as e:
                result={"executor":k,"passed":False,"error_type":type(e).__name__}
            results.append(result)
            print(json.dumps(result),flush=True)
    total=sum(x["passed"] for x in results)
    print(f"Infrastructure smoke only: {total}/{len(results)}. Qwen business trials executed: 0.")
    return 0 if total==len(results) else 1
if __name__=="__main__":raise SystemExit(main())
