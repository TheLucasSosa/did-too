"""Two questions one token apart. All three coherent prompts reuse each legend."""
import json, os, sys
from pathlib import Path
from itertools import combinations

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
MODEL=BASE/".pilot/qwen"
sys.path.insert(0,str(BASE/"did-too"))
os.environ["HF_HUB_OFFLINE"]="1"
import story
from story import require

FAMILIES=[
    ("tent","Rose","Oscar","chose","JWX","green red brown","at camp","The sun was shining."),
    ("van","Henry","Anna","selected","CEL","pink white black","after work","The road was dry."),
    ("cap","Lisa","Mark","picked","BUY","orange gray yellow","before lunch","The shop was open."),
    ("chair","Peter","Jane","chose","QIZ","gold blue purple","at dinner","The hall was quiet."),
]
FORMS=("ellipsis","overt")
ATTR=("letter","color")
CONDITIONS=dict(clean=(0,0),identity=(0,0),reset=(0,0),write=(1,0),read=(0,1),both=(1,1))

def tokenizer():
    from transformers import AutoTokenizer
    story.verify_snapshot(MODEL,tokenizer_only=True)
    return AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)

def build(tok):
    def ids(text):
        return tok.encode(text,add_special_tokens=False)
    def differences(a,b):
        return [i for i,(x,y) in enumerate(zip(a,b,strict=True)) if x!=y]
    old=json.loads((HERE.parent/"p01"/"manifest.json").read_text())["docs"]
    docs=[]
    for n,(obj,x,y,verb,labels,colors,adjunct,neutral) in enumerate(FAMILIES):
        require(all(obj!=d["family"] and not set(d["names"]) & {x,y} and
                    not set(d["mapping"]) & set(labels) for d in old),"Reused P01 slot")
        palette=colors.split()
        for form in FORMS:
            pred="did too" if form=="ellipsis" else f"{verb} the same {obj}"
            start=len(docs)
            for label in labels:
                text=(story.INSTRUCTION+"\n\n"+f"Each {obj} has a unique letter. {x} {verb} {obj} {label}, "
                      f"and {y} {pred} {adjunct}. {neutral}\n\n")
                prefix=ids("<|im_start|>user\n"+text)
                source=ids(" "+label)
                require(len(source)==1 and prefix.count(source[0])==1,"Label boundary")
                a=prefix.index(source[0])
                order=labels[n%3:]+labels[:n%3]
                for j in (0,1):
                    shift=j*(1+n%2)
                    mapping=dict(zip(labels,palette[shift:]+palette[:shift],strict=True))
                    legend=" ".join(f"{obj.title()} {l} is {mapping[l]}." for l in order)+"\n\n"
                    suffix=ids(legend)
                    require(tok.decode(suffix)==legend and len(prefix)+len(suffix)<128,"Legend boundary")
                    queries=[]
                    answer_ids={}
                    for who,name in enumerate((x,y)):
                        for attr in ATTR:
                            question=f"What is the {attr} of the {obj} {name} {verb}?"
                            prompt,full=story.chat(tok,text+legend+question)
                            stem=prefix+suffix
                            require(full[:len(stem)]==stem and full[len(stem):]==ids(question+prompt.split(question)[1]),
                                    "Question boundary")
                            for v in [*labels,*palette]:
                                for word in {v.lower(),v.title()," "+v.lower()," "+v.title()}:
                                    seq=ids(prompt+word)
                                    require(len(seq)==len(full)+1 and seq[:-1]==full and
                                            tok.decode([seq[-1]])==word,"Answer boundary "+word)
                                    require(answer_ids.setdefault(word,seq[-1])==seq[-1],"Unstable answer")
                            queries.append(dict(question=question,prompt=prompt,ids=full[len(stem):],
                                                person=who,attr=attr,gold=label if attr=="letter" else mapping[label]))
                        require(len(differences(queries[-2]["ids"],queries[-1]["ids"]))==1,"Question drift")
                    docs.append(dict(key=f"{obj}-{form}-{label}-{j}",family=obj,form=form,
                                names=[x,y],label=label,donors=[l for l in labels if l!=label],
                                prefix=prefix,span=[a,a+1],legend=suffix,legend_number=j,mapping=mapping,
                                answers=answer_ids,queries=queries))
            group=docs[start:]
            for u,v in combinations(group,2):
                require(u["span"]==v["span"] and differences(u["prefix"],v["prefix"])==
                        ([] if u["label"]==v["label"] else [u["span"][0]]),"Misaligned")
                if u["legend_number"]==v["legend_number"]:
                    require(u["legend"]==v["legend"] and u["mapping"]==v["mapping"],"Map leak")
                else:
                    require(all(u["mapping"][k]!=v["mapping"][k] for k in labels),"Map overlap")
                require([q["ids"] for q in u["queries"]]==[q["ids"] for q in v["queries"]],"Changed query")
    require(len({d["key"] for d in docs})==len(docs)==48,"Coverage")
    return dict(split="exploratory-only",seed=251226,revision=story.SNAPSHOT["revision"],
                conditions=CONDITIONS,docs=docs)

if __name__=="__main__":
    tok=tokenizer()
    m=build(tok)
    with (HERE/"manifest.json").open("x") as fp:
        json.dump(m,fp,sort_keys=True,indent=2)
    for doc in m["docs"][::6]:
        print(doc["key"],doc["span"],tok.decode(doc["prefix"]+doc["legend"]))
        print([q["question"] for q in doc["queries"]])
