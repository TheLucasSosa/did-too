"""P32. Build and validate the development split offline with the local tokenizer."""
from pathlib import Path
import json
import os
import sys
from random import Random
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROJECT = ROOT / "did-too"
MODEL = ROOT / ".pilot/qwen"
os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0, str(PROJECT))
import story
from story import require

SEED = 251226
# The first ID is current. The other two IDs are distinct histories.
# Target and distractor trade nouns. Letter banks trade roles.
FAMILIES = [
    ("disk",   "basket", "George", "chose",  "KTV", "WLP", "blue pink gold",    "012", "201", "120"),
    ("basket", "disk",   "Anna",   "picked", "LWP", "KTV", "red green white",   "120", "012", "201"),
    ("frame",  "lock",   "Eric",   "picked", "VKT", "WLP", "brown black orange","201", "120", "012"),
    ("lock",   "frame",  "Sarah",  "chose",  "PLW", "KTV", "gray yellow purple","102", "210", "021"),
]
ARMS = ["dense", "clean", "early", "late", "both", "reuse"]
QUESTIONS = ["id", "current", "a", "b", "chosen"]
OVERLAPS = ["shared", "disjoint"]

def tokenizer():
    from transformers import AutoTokenizer
    story.verify_snapshot(MODEL, tokenizer_only=True)
    return AutoTokenizer.from_pretrained(MODEL, local_files_only=True, trust_remote_code=False)

def build(tok):
    def ids(text):
        return tok.encode(text, add_special_tokens=False)

    def block(noun, keys, mapping=None):
        rows = [f"{noun.title()} {label} is {mapping[label] if mapping else 'available'}.\n"
                for label in keys]
        seq = ids("".join(rows))
        require(len(seq) == 15 and seq == sum([ids(r) for r in rows], []), "Row boundaries")
        for j, label in enumerate(keys):
            value = mapping[label] if mapping else "available"
            parts = [noun.title(), " "+label, " is", " "+value, ".\n"]
            require([ids(x) for x in parts] == [[v] for v in seq[j*5:j*5+5]], "Slot boundaries")
        return seq

    rng = Random(SEED)
    docs = []
    for noun, other, who, verb, keys, bank, palette, dperm, tperm, cperm in FAMILIES:
        colors = palette.split()
        require(len(set(keys+bank)) == 6 and len(set(colors)) == 3, "Bad assignment")
        now, a, b = keys
        source = story.INSTRUCTION + "\n\n" + f"Each {noun} has a unique letter. {who} {verb} {noun}"
        common = ids("<|im_start|>user\n"+source)
        edits = {k:ids(f" {k}.\n\n") for k in keys}
        for k, edit in edits.items():
            require(len(edit) == 2 and edit == ids(" "+k)+ids(".\n\n"), "Selector boundary")
        questions = dict(id=f"What is the letter of the {noun} {who} {verb}?",
                         chosen=f"What is the color of the {noun} {who} {verb}?")
        for field, k in zip(QUESTIONS[1:4], keys, strict=True):
            questions[field] = f"What is the color of {noun} {k}?"
        def reorder(bank, perm):
            return "".join(bank[int(j)] for j in perm)
        target = block(noun, reorder(keys,tperm))
        for order in (0,1):
            perm = dperm if not order else dperm.translate(str.maketrans("12","21"))
            for overlap in OVERLAPS:
                unrelated = block(other, reorder(keys if overlap=="shared" else bank,perm))
                queries, palettes = {}, []
                pre = common+edits[now]+unrelated+target
                body = tok.decode(pre).removeprefix("<|im_start|>user\n")
                for old in keys[1:]:
                    oldseq = common+edits[old]+unrelated+target
                    require(ids(tok.decode(oldseq))==oldseq, "Old IDs")
                    require([i for i,(x,y) in enumerate(zip(pre,oldseq,strict=True)) if x!=y]
                            ==[len(common)], "Nonlocal edit")
                require(not set(palette.split()).intersection(body.lower().split()), "Early colors")
                for r in range(3):
                    mapping = dict(zip(keys,colors[r:]+colors[:r],strict=True))
                    table = block(noun, reorder(keys,cperm), mapping)
                    prompts = {}
                    for q in QUESTIONS:
                        text, seq = story.chat(tok, body+tok.decode(table)+questions[q])
                        tail = queries.setdefault(q,seq[len(pre)+len(table):])
                        require(seq==pre+table+tail and tok.decode(seq)==text, "Prompt drift")
                        prompts[q] = text
                        for word in (keys if q=="id" else colors):
                            for w in (word.lower(),word.title()," "+word.lower()," "+word.title()):
                                require(len(ids(w))==1 and ids(text+w)==seq+ids(w), "Answer boundary")
                    gold = dict(id=now,chosen=mapping[now],current=mapping[now],a=mapping[a],b=mapping[b])
                    palettes.append(dict(mapping=mapping,table=table,prompts=prompts,gold=gold))
                require(sum(i!=j for i,j in zip(queries["id"],queries["chosen"],strict=True))==1,
                        "Query contrast")
                schedule = [[r,arm,q,k] for r in range(3) for arm in ARMS for q in QUESTIONS for k in (a,b)]
                rng.shuffle(schedule)
                docs.append(dict(key=f"{noun}-{order}-{overlap}",family=noun,other=other,keys=keys,
                                 order=order,overlap=overlap,common=common,edits=edits,
                                 unrelated=unrelated,target=target,palettes=palettes,
                                 queries=queries,schedule=schedule))
    require(len(docs)==16 and sum(len(d["schedule"]) for d in docs)==2880, "Design")
    for i in range(0,16,4):
        for j, d in enumerate(docs[i:i+4]):
            ref = docs[i]
            for f in ("common","edits","target","queries"):
                require(d[f]==ref[f], "Changed target")
            for r,p in enumerate(d["palettes"]):
                require(p["table"]==ref["palettes"][r]["table"], "Changed evidence")
            def diff(y):
                return [k for k,(a,b) in enumerate(zip(d["unrelated"],y["unrelated"],strict=True)) if a!=b]
            require(diff(docs[i+(j^1)])==[1,6,11], "Overlap manipulation")
            require(len(diff(docs[i+(j^2)]))==2, "Order manipulation")
    rng.shuffle(docs)
    return dict(seed=SEED,revision=story.SNAPSHOT["revision"],split="development",
                backend="MLX Metal",cap=8,stop=151645,thinking=False,decoding="greedy",docs=docs)

if __name__=="__main__":
    t=perf_counter()
    plan=build(tokenizer())
    with (HERE/"manifest.json").open("x") as fp:
        json.dump(plan,fp,indent=2)
    print(len(plan["docs"]), "blocks", perf_counter()-t, "seconds")
    print(plan["docs"][0]["palettes"][0]["prompts"]["chosen"])
