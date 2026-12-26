"""Preserve earlier assistant generation IDs on an append-only cache."""
import importlib.util,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
P03=HERE.parent/"p03"
spec=importlib.util.spec_from_file_location("original",P03/"materials.py")
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
BASE,MODEL,story,tokenizer,require=(getattr(base,k) for k in ("BASE","MODEL","story","tokenizer","require"))
ATTR=("letter","color")
ARMS=("clean","write","read")

def build(tok):
    manifest=json.loads((P03/"manifest.json").read_text())
    require(json.loads(json.dumps(base.build(tok)))==manifest,"Changed P03")
    rows=[r for r in map(json.loads,(P03/"attempt-01.jsonl").open()) if r["event"]=="read"]
    original={(r["key"],r["condition"],r["donor"],r["person"],r["attr"]):r for r in rows}
    docs=[d for d in manifest["docs"] if d["legend_number"]==0]
    def ids(s):
        return tok.encode(s,add_special_tokens=False)
    for d in docs:
        ordered=re.findall(r" ([A-Z]) is ",tok.decode(d["legend"]))
        require(len(ordered)==3 and set(ordered)==set(d["mapping"]),"Display order")
        d["ordered"]=ordered
        d["alternate"]=ordered[(ordered.index(d["label"])+1)%3]
        for i,q in enumerate(d["queries"]):
            q2=d["queries"][i^1]
            require(q2["person"]==q["person"] and q2["attr"]!=q["attr"],"Wrong objective")
            content=q["prompt"].split("<|im_start|>user\n")[1].split("<|im_end|>")[0]
            next_turn="<|im_end|>\n<|im_start|>user\n"+q2["question"]+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
            q["follow"]=ids(next_turn)
            require(q["follow"][0]==story.STOP,"EOS")
            q["canonical"]={}
            for k in ordered:
                text=(k if q["attr"]=="letter" else d["mapping"][k].title())+"."
                seq=ids(text)
                require(len(seq)==2 and seq[-1]==13 and tok.decode(seq)==text,"Forced ID")
                q["canonical"][k]=seq
            require(len({seq[0] for seq in q["canonical"].values()})==3,"Degenerate")
            q["expected"]={}
            for arm in ARMS:
                alt=d["alternate"] if arm!="clean" else None
                r=original[d["key"],arm,alt,q["person"],q["attr"]]
                require(r["stopped"] and r["output"][-1]==story.STOP,"Unstopped first response")
                q["expected"][arm]={field:r[field] for field in ("output","scores","argmax","text")}
                native=tok.apply_chat_template([dict(role="user",content=content),
                        dict(role="assistant",content=r["text"]),dict(role="user",content=q2["question"])],
                        tokenize=False,add_generation_prompt=True,enable_thinking=False)
                require(native==q["prompt"].removesuffix("<think>\n\n</think>\n\n")+r["text"]+next_turn,
                        "Native chat suffix mismatch")
            stem=d["prefix"]+d["legend"]+q["ids"]
            for sequence in [*q["canonical"].values(),*[r["output"][:-1] for r in q["expected"].values()]]:
                all_ids=stem+sequence+q["follow"]
                require(tok.decode(all_ids)==q["prompt"]+tok.decode(sequence)+next_turn
                        and ids(tok.decode(all_ids))==all_ids,"Transcript merge")
    require(len(docs)==24,"Missing cases")
    return dict(revision=story.SNAPSHOT["revision"],docs=docs,seed=251226,split="exploratory-only",arms=ARMS)

if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:
        json.dump(m,fp,sort_keys=True,indent=2)
    for d in m["docs"][::3]:
        print(d["key"],d["ordered"],d["alternate"])
    d=m["docs"][0]
    q=d["queries"][0]
    print(t.decode(d["prefix"]+d["legend"]+q["ids"]+q["expected"]["write"]["output"][:-1]+q["follow"]))
