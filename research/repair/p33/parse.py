"""Output grammar and a deterministic lookup for the ID-only question."""
import re

def parse(text,stopped,q,mapping):
    # Allow case, ASCII whitespace around fields and a single final full stop.
    if not stopped:
        return None,None
    s=text.strip(" \t\r\n").removesuffix(".").strip(" \t")
    if not s.isascii():
        return None,None
    if q in ("id_first","city_first"):
        found=re.fullmatch(r"([A-Za-z]+)[ \t]*\|[ \t]*([A-Za-z]+)",s)
        if not found:
            return None,None
        x,y=found.groups()
        if q=="city_first":
            x,y=y,x
    elif q=="id":
        x,y=s,""
    else:
        x,y="",s
    key=x.upper()
    city=y.title()
    if q=="id":
        return (key,None) if key in mapping else (None,None)
    if q not in ("id_first","city_first"):
        return (None,city) if city in mapping.values() else (None,None)
    if key in mapping and city in mapping.values():
        return key,city
    return None,None

def software(key,mapping):
    return f"{key} | {mapping[key]}" if key in mapping else None
