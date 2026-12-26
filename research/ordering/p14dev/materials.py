from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from tags import BASE,MODEL,story,require,tokenizer,emit,render,shifted,FORMATS,validate_maps
def build(tok):
    docs=[]
    for n,(obj,name,letters,colors) in enumerate([("fan","David","VZLM","pink blue black green"),("rock","Julia","CGRX","brown white red yellow")]):
        for style in FORMATS:
            for j in (0,1):
                orders=[shifted(letters,j+1+n),shifted(letters[::-1],j*2+n),shifted(letters,2*j+n)]
                pair=[render(tok,obj,name,letters,colors.split(),style,orders,j,v) for v in (0,1)]
                validate_maps(pair)
                docs+=pair
    return dict(seed=251226,revision=story.SNAPSHOT["revision"],split="development-only",docs=docs)
if __name__=="__main__":emit(HERE,build(tokenizer()))
