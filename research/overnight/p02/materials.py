"""Reuse the exact P01 fixtures. Only intervention arms change."""
import importlib.util
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
P01=HERE.parent/"p01"
spec=importlib.util.spec_from_file_location("p01materials",P01/"materials.py")
previous=importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
BASE,MODEL,tokenizer,story,require,FORMS=(getattr(previous,x) for x in
    ("BASE","MODEL","tokenizer","story","require","FORMS"))
CONDITIONS={
    "clean":(None,None),"identity":("self","self"),
    "stale":("tail","tail"),"fresh_phrase":("tail-phrase","tail-phrase"),
    "fresh_neutral":("tail-neutral","tail-neutral"),"both":("phrase","phrase"),
    "source_write":("source",None),"source_read":(None,"source"),"source":("source","source"),
}
def build(tok):
    plan=json.loads(json.dumps(previous.build(tok)))
    require(plan==json.loads((P01/"manifest.json").read_text()),"Prompt mismatch")
    plan["conditions"]=CONDITIONS
    for d in plan["docs"]:
        spans=d["spans"]
        spans["tail"]=[spans["source"][1],len(d["prefix"])]
        require(spans["tail"][0]<spans["phrase"][0] and
                spans["neutral"][1]<spans["tail"][1],"Bad range")
    return plan

if __name__=="__main__":
    tok=tokenizer()
    plan=build(tok)
    with (HERE/"manifest.json").open("x") as fp:
        json.dump(plan,fp,indent=2)
    for d in plan["docs"][::6]:
        a,b=d["spans"]["tail"]
        print(d["key"],a,b,repr(tok.decode(d["prefix"][a:b])))
