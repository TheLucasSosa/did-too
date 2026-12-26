"""Four ordered layouts per object. Keep both alternative maps paired."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from tags import BASE,MODEL,story,require,tokenizer,render,shifted,emit,validate_maps
SCREEN=HERE.parent/"p14dev/attempt-01.summary.json"
ITEMS=[("key","Sophie","RKVD","blue white gold pink"),
       ("seat","Matt","XSTN","black brown orange green"),
       ("badge","Emma","LHPQ","gray red purple yellow"),
       ("file","Jack","JMCZ","orange pink blue green")]
def build(tok):
    dev=json.loads(SCREEN.read_text())
    require(dev["selected"]=="key" and not dev["pass"],"Development changed")
    docs=[]
    for n,(obj,name,letters,colors) in enumerate(ITEMS):
        layouts=[]
        for layout in range(4):
            orders=[shifted(letters,layout+n),shifted(letters[::-1],layout+2*n+1),shifted(letters,layout)]
            layouts.append(orders)
            pair=[render(tok,obj,name,letters,colors.split(),dev["selected"],orders,layout,v) for v in (0,1)]
            validate_maps(pair)
            docs+=pair
        assert all(len({o[q].index(k) for o in layouts})==4 for k in letters for q in range(3))
    return dict(seed=251226,revision=story.SNAPSHOT["revision"],screen=story.digest(SCREEN),
                split="exploratory diagnostic",docs=docs)

if __name__=="__main__":emit(HERE,build(tokenizer()))
