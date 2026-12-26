"""Shared clean and intervention materials. Each assignment is simultaneous."""
from itertools import chain
from pathlib import Path
import json,sys,os
BASE=Path(__file__).resolve().parents[1]
MODEL=BASE/".pilot/qwen"
sys.path.insert(0,str(BASE/"did-too"))
os.environ["HF_HUB_OFFLINE"]="1"
import story
from story import require

FIELDS=("old","new","color","named")
FORMATS=("prose","tag","key")
def tokenizer():
    from transformers import AutoTokenizer
    story.verify_snapshot(MODEL,tokenizer_only=True)
    return AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)

def shifted(s,n):
    n=n%len(s)
    return s[n:]+s[:n]

def render(tok,obj,who,alphabet,colors,style,orders,layout,version):
    def ids(s):return tok.encode(s,add_special_tokens=False)
    a,b,c,d=alphabet
    require(len(set(alphabet))==len(set(colors))==4,"Four distinct answers")
    reassign=dict(zip(alphabet,(c+d if not version else d+c)+a+b))
    palette=dict(zip(alphabet,colors,strict=True))
    list_order,map_order,color_order=orders
    require(all(sorted(o)==sorted(alphabet) for o in orders),"Layout")
    header=story.INSTRUCTION+"\n\n"
    first="".join(f"{obj.title()} {l} is available.\n" for l in list_order)
    qs=dict(old=f"What was the original letter of the {obj} {who} chose?",
            new=f"What is the new letter of the {obj} {who} chose?",
            color=f"What is the color of the {obj} {who} chose?")
    if style=="prose":
        header+=f"Each {obj} has a letter. The shop will change all the letters at once.\n"
        prefix=f"{who} chose {obj} "
        rename="Here are the changes.\n"
        row=lambda l:f"{obj.title()} {l} is now {obj} {reassign[l]}.\n"
        intro="Here are the colors using the new letters.\n"
        entry=lambda l:f"{obj.title()} {l} is {palette[l]}.\n"
        direct=lambda j:f"What is the color of {obj} {j} using the new letters?"
    elif style=="tag":
        header+=f"Each {obj} gets a new letter. Follow the old letter to the new letter to find its color.\n"
        prefix=f"{who} chose the {obj} with old letter "
        rename="The letters change simultaneously.\n"
        row=lambda l:f"Old letter {l} becomes new letter {reassign[l]}.\n"
        intro="Colors by new letter\n"
        entry=lambda l:f"New letter {l} is {palette[l]}.\n"
        direct=lambda j:f"What is the color of the {obj} with new letter {j}?"
    else:
        require(style=="key","Style")
        header+=f"Look up the old ID in the first table, then use its new ID in the second table. Each {obj} keeps its color.\n"
        prefix=f"{who} picked the {obj} with old ID "
        rename="Old ID -> New ID\n"
        row=lambda l:f"{l} -> {reassign[l]}\n"
        intro="New ID -> Color\n"
        entry=lambda l:f"{l} -> {palette[l]}\n"
        qs=dict(old=f"Which old ID did {who} pick?",new=f"Which new ID does {who}'s {obj} have?",
                color=f"What color is {who}'s {obj}?")
        direct=lambda j:f"What color has new ID {j}?"
    # The availability rows name the old identifiers in all three formats.
    def column(order,line,head):
        parts=[ids(line(l)) for l in order]
        text=head+"".join(line(l) for l in order)
        require(len(set(map(len,parts)))==1 and ids(text)==ids(head)+list(chain(*parts)),"Row boundary "+style)
        return text
    mapping=column(map_order,row,rename)
    table=column(color_order,entry,intro)
    parts=[ids(x) for x in (first,mapping,table)]
    require(len(parts[0])==20 and len(set(parts[0][4::5]))==1,"Availability")
    prefixes,queries={},{}
    for k in (a,b):
        choice=header+prefix+k+".\n\n"
        pre=ids("<|im_start|>user\n"+choice)
        require(pre[-2:-1]==ids(" "+k) and pre[-1:]==ids(".\n\n") and len(ids(" "+k))==1,"Choice boundary")
        prefixes[k]=pre
        queries[k]={}
        for t,q in {**qs,"named":direct(reassign[k])}.items():
            prompt,seq=story.chat(tok,choice+first+mapping+table+q)
            earlier=pre+list(chain(*parts))
            require(seq[:len(earlier)]==earlier,"Prefill drift")
            queries[k][t]=dict(ids=seq[len(earlier):],text=q)
            for v in (alphabet if t in ("old","new") else colors):
                for alt in [v.lower(),v.title()," "+v.title()," "+v.lower()]:
                    require(len(ids(alt))==1 and ids(prompt+alt)==seq+ids(alt),"Answer boundary "+v)
    require(prefixes[a][:-2]==prefixes[b][:-2] and prefixes[a][-2]!=prefixes[b][-2],"Prefix")
    require(all(queries[a][t]==queries[b][t] for t in ("old","new","color")),"Leak")
    return dict(key=f"{obj}-{style}-{layout}-{version}",family=obj,person=who,style=style,layout=layout,
                version=version,alphabet=alphabet,orders=orders,prefixes=prefixes,queries=queries,
                assign=reassign,palette=palette,availability=parts[0],rename=parts[1],table=parts[2],
                body=header+prefix+"{choice}.\n\n"+first+mapping+table)

def validate_maps(pair):
    left,right=pair
    for key in ("prefixes","availability","table","orders","alphabet","palette"):
        require(left[key]==right[key],"Map drift "+key)
    require(sum(x!=y for x,y in zip(left["rename"],right["rename"],strict=True))==2,"Two targets")
    for k in left["alphabet"][:2]:
        for t in FIELDS:
            require(sum(x!=y for x,y in zip(left["queries"][k][t]["ids"],right["queries"][k][t]["ids"],strict=True))
                    ==int(t=="named"),"Query drift")

def gold(d,k):
    new=d["assign"][k]
    return dict(old=k,new=new,color=d["palette"][new],named=d["palette"][new])

def emit(here,plan):
    with (here/"manifest.json").open("x") as file:json.dump(plan,file,indent=2)
    for d in plan["docs"]:
        if not d["layout"]:
            k=d["alphabet"][0]
            print(d["key"],d["body"].format(choice=k),[v["text"] for v in d["queries"][k].values()])
