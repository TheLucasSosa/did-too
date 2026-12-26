"""Frozen engineering fixtures. No model imports or inference required."""
import json
import os
from pathlib import Path
import sys
from itertools import combinations

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(BASE / "did-too"))
os.environ["HF_HUB_OFFLINE"] = "1"
import story
from story import require

MODEL = BASE / ".pilot/qwen"
FAMILIES = [
    ("bus", "Grace", "Ben", "chose", "choose", "KMT", "black white pink", "The sky", "was clear and bright", "at noon"),
    ("boat", "David", "Alice", "selected", "select", "DFG", "blue red brown", "The lake", "was calm and still", "after lunch"),
    ("flag", "Kate", "Luke", "picked", "pick", "PSV", "yellow purple green", "The room", "was warm and quiet", "that morning"),
    ("desk", "James", "Emma", "chose", "choose", "HNR", "orange gray white", "The floor", "was smooth and flat", "on Friday"),
]
# Columns: patch when reading legend, patch when answering.
CONDITIONS = {
    "clean":(None,None), "identity":("self","self"),
    "write":("phrase",None), "read":(None,"phrase"), "both":("phrase","phrase"),
    "neutral":("neutral",None), "cue":("cue",None), "source":("source","source"),
}
FORMS = ("ellipsis", "overt")


def build(tok):
    def ids(s):
        return tok.encode(s, add_special_tokens=False)

    docs = []
    for f, (obj, x, y, past, verb, labels, colors, subject, neutral, time) in enumerate(FAMILIES):
        palette = colors.split()
        for form in FORMS:
            overt = f"{past} the same {obj}"
            pred = "did too" if form == "ellipsis" else overt
            cue = pred if form == "ellipsis" else f"same {obj}"
            variants = {}
            for label in labels:
                body = (f"Each {obj} has a unique letter. {x} {past} {obj} {label}, and "
                        f"{y} {pred} {time}. {subject} {neutral}.\n\n")
                require(all(c not in body.lower().split() for c in palette), "Color in prefix")
                content = story.INSTRUCTION + "\n\n" + body
                prefix = ids("<|im_start|>user\n"+content)

                def locate(fragment, size):
                    seq = ids(" "+fragment)
                    hits = [i for i in range(len(prefix)) if prefix[i:i+len(seq)] == seq]
                    require(len(hits)==1 and (size is None or len(seq)==size),
                            f"Bad span {fragment!r}, IDs {seq}, starts {hits}")
                    return [hits[0], hits[0]+len(seq)]

                spans = dict(source=locate(label,1), cue=locate(cue,2),
                             phrase=locate("did too "+time if form=="ellipsis" else overt,4),
                             neutral=locate(neutral,4))
                name = locate(y,None)
                require(spans["source"][1] < name[0] and name[1]==spans["phrase"][0]
                        <=spans["cue"][0]<spans["cue"][1]<=spans["phrase"][1]
                        <spans["neutral"][0]<spans["neutral"][1]<=len(prefix), "Overlap")
                variants[label] = (content,prefix,spans)
            for a,b in combinations(labels,2):
                _,left,spans=variants[a]
                _,right,ref=variants[b]
                require(spans==ref and [i for i,(p,q) in enumerate(zip(left,right,strict=True))
                                         if p!=q]==[spans["source"][0]], "Misaligned donor")
            for n,label in enumerate(labels):
                content,prefix,spans=variants[label]
                donors=[k for k in labels if k!=label]
                # Source appears in each row once per family. Other order flips by family.
                order=donors[::1 if f%2==0 else -1]
                order.insert((n+f)%3,label)
                gold=palette[(n+2*f)%3]
                others=[c for c in palette if c!=gold]
                for j in (0,1):
                    mapping={label:gold, **dict(zip(donors,others[::1 if j==0 else -1]))}
                    legend=" ".join(f"{obj.title()} {k} is {mapping[k]}." for k in order)+"\n\n"
                    queries={}
                    colors_ids={}
                    for person in (x,y):
                        question=f"What color {obj} did {person} {verb}?"
                        prompt,full=story.chat(tok,content+legend+question)
                        left=ids(prompt[:prompt.index(question)])
                        require(left[:len(prefix)]==prefix and full[:len(left)]==left,"Boundary merge")
                        tail=left[len(prefix):]
                        require(tok.decode(tail)==legend and len(left)<200, "Legend decode")
                        queries[person]=dict(question=question,ids=full[len(left):],prompt=prompt)
                        for c in palette:
                            require(legend.count(" "+c+".")==1,"Missing color")
                            for variant in (c,c.title()," "+c," "+c.title()):
                                out=ids(prompt+variant)
                                require(out[:len(full)]==full and len(out)==len(full)+1,
                                        f"Answer boundary {variant!r} {out[len(full):]}")
                                require(colors_ids.setdefault(variant,out[-1])==out[-1],"Changed ID")
                    docs.append(dict(key=f"{obj}-{form}-{label}-{j}",family=obj,form=form,
                                     names=[x,y],label=label,legend_number=j,donors=donors,
                                     mapping=mapping,gold=gold,prefix=prefix,spans=spans,legend=tail,
                                     queries=queries,colors=colors_ids))
    require(len({doc["key"] for doc in docs})==48,"Missing branch")
    return dict(split="exploratory-only",revision=story.SNAPSHOT["revision"],seed=251226,
                conditions=CONDITIONS,docs=docs)


def tokenizer():
    from transformers import AutoTokenizer
    story.verify_snapshot(MODEL, tokenizer_only=True)
    return AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)


if __name__=="__main__":
    tok=tokenizer()
    plan=build(tok)
    with (HERE/"manifest.json").open("x") as fp:
        json.dump(plan,fp,indent=2)
    print(len(plan["docs"]),"documents")
    for doc in plan["docs"][::6]:
        print(doc["key"],doc["spans"],tok.decode(doc["prefix"]+doc["legend"]))
