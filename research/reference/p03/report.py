"""Recount the primary events from decoded IDs. Build a standalone, offline case browser."""
from collections import Counter
from html import escape
import csv, hashlib, json, sys
from materials import HERE, tokenizer, story, require

def validate(p):
    tok=tokenizer()
    raw=list(map(json.loads,p.read_text().splitlines()))
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    report=json.loads(p.with_suffix(".summary.json").read_text())
    require(report["sha256"]==digest,"Changed trace")
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    reads={}
    invalid=Counter()
    for r in raw:
        if r["event"]!="read":
            continue
        ids=r["output"]
        text=tok.decode(ids[:-1] if ids[-1]==story.STOP else ids)
        require(text==r["text"],"Decoding failed")
        k,c,d,i,a=(r[key] for key in ("key","condition","donor","person","attr"))
        options=docs[k]["mapping"]
        permitted=options if a=="letter" else options.values()
        matches=[s for s in permitted if text.strip().lower() in (s.lower(),s.lower()+".") and ids[-1]==story.STOP]
        if not matches:
            invalid[c+"_"+a+"_invalid"]+=1
        reads[k,c,d,i,a]=(matches[0] if matches else "!",text)
    require(len(reads)==1728 and invalid==report["quality"],"Quality mismatch")
    cases=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
    require(len({(r["key"],r["donor"],r["person"]) for r in cases})==len(cases)==192,"Missing cases")
    for r in cases:
        doc=docs[r["key"]]
        old=r["source"]
        alt=r["donor"]
        m=doc["mapping"]
        require(old==doc["label"] and m[alt]==r["donor_color"] and m[old]==r["source_color"],"Mapping")
        other=next(d for d in docs.values() if d["family"]==doc["family"] and d["form"]==doc["form"]
                   and d["legend"]==doc["legend"] and d["label"]==alt)
        require(tok.decode(doc["legend"])==tok.decode(other["legend"]),"Legend")
        expected=dict(clean=(old,m[old]),full=(alt,m[alt]),write=(old,m[alt]),read=(alt,m[old]),both=(alt,m[alt]))
        ok={}
        for condition,want in expected.items():
            key,arm,d=doc["key"],condition,alt
            if condition in ("clean","full"):
                key=doc["key"] if condition=="clean" else other["key"]
                arm,d="clean",None
            pair=[reads[key,arm,d,int(r["person"]),a] for a in ("letter","color")]
            actual=tuple(a[0] for a in pair)
            require(actual==(r[condition+"_letter"],r[condition+"_color"]),"Answer mismatch")
            r[condition+"_raw"]=" / ".join(a[1] for a in pair)
            ok[condition]=want==actual
        require(int(r["strict"])==all(ok.values()) and int(r["reversal"])==(ok["read"] and ok["write"]),
                "Reversal mismatch")
    for name,group in [("all",cases)]+[(k,[r for r in cases if r["family"]==k]) for k in report["family"]]:
        reference=report["all"] if name=="all" else report["family"][name]
        for field in ("strict","reversal","write_split","read_split"):
            require(sum(int(r[field]) for r in group)==reference[field],"Totals")
    return cases,docs,report,tok

def page(p):
    cases,docs,r,tok=validate(p)
    s=r["all"]
    print("Independent recount",s["strict"],"strict of",s["n"],"and",s["reversal"],"raw reversals")
    html=['''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Which letter, which color? · P03</title>
<style>
:root{--ink:#172f37;--teal:#096557;--rule:#c6d3d0;--coral:#a33a23}
*{box-sizing:border-box}body{margin:0 auto;padding:40px 24px 56px;max-width:1080px;font:16px/1.55 system-ui,sans-serif;color:var(--ink);background:#fbfaf6}
h1,h2,h3{font-family:Georgia,serif;font-weight:500;line-height:1.1;letter-spacing:-.025em}
h1{font-size:clamp(40px,6vw,72px);margin:18px 0}h2{font-size:34px;margin:44px 0 12px}p{max-width:78ch}
header{display:flex;flex-wrap:wrap;gap:12px;justify-content:space-between;padding-bottom:12px;border-bottom:2px solid}
header,small,th,.tag{font:bold 12px/1.4 ui-monospace,monospace;letter-spacing:.04em}small{color:#485f65}
.grid{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));margin:28px 0}
.stat{background:#e1eee9;padding:16px;color:var(--teal)}.stat b{font-size:40px;display:block;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;text-align:left;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:10px;border-bottom:1px solid var(--rule)}th{color:#2f545b;background:#eef1ee}
div.scroll{overflow:auto}td{white-space:nowrap}
details{border-top:1px solid var(--rule)}summary{cursor:pointer;padding:15px 0;font-weight:650}
summary:hover,summary:focus-visible{color:var(--teal);text-decoration:underline}blockquote{margin:0 0 15px;padding:15px 20px;white-space:pre-wrap;background:white;border-left:4px solid var(--teal)}
.tag{color:var(--teal)}.miss{color:var(--coral)}.highlight{background:#e9f4f0}
footer{margin-top:40px;padding:15px 0;border-top:1px solid;overflow-wrap:anywhere;color:#486068;font-size:13px}a{color:var(--teal)}
</style></head><body>
<header><span>DID TOO &nbsp; / &nbsp; EXPERIMENT 03</span><span>QWEN3–4B · 4 BIT &nbsp; / &nbsp; EXPLORATORY</span></header>
<h1>Which letter, which color?</h1>
<p>We changed the model’s memory of one letter at two different times. We then gave separate copies of the same cache two questions, one asking for the letter and one for the color. Could the answers contradict the color key in both directions?</p>
<div class="grid">''']
    for n,label in [(s["write_split"],"Original letter, alternate color"),(s["read_split"],"Alternate letter, original color"),
                    (s["reversal"],"Both on the same case"),(s["strict"],"Both with all controls correct")]:
        html.append(f'<div class="stat"><b>{n}<small> / {s["n"]}</small></b>{label}</div>')
    html.append('''</div><p>Each case fixes the story, wording, letter, alternate letter, color key and person. These 192 cases reuse four story families. The model never saw one answer while producing another. A reversal requires exactly the two predicted pairs. The stricter count also requires the expected answers from the intact story, the intact alternative and a swap active throughout.</p>
<h2>Across the four families</h2><div class="scroll"><table><thead><tr><th>Family</th><th>Cases</th><th>Key only</th><th>Questions only</th><th>Reversals</th><th>Strict</th></tr></thead><tbody>''')
    for k,v in r["family"].items():
        html.append('<tr><td>'+escape(k.title())+'</td>'+''.join(f'<td>{v[field]}</td>' for field in
                    ("n","write_split","read_split","reversal","strict"))+'</tr>')
    html.append('''</tbody></table></div><h2>Inspect every answer</h2>
<p>Open a record to see its visible text. Each cell shows the raw letter answer followed by the raw color answer. <b>Key only</b> restores the original letter before either question. <b>Questions only</b> keeps the original color key and swaps the letter immediately before each question. <b>Throughout</b> keeps the one-letter swap active in both phases. <b>Full alternate</b> recomputes a coherent story with the alternate letter.</p>''')
    for idx,(key,doc) in enumerate(docs.items()):
        group=[x for x in cases if x["key"]==key]
        n=sum(int(x["strict"]) for x in group)
        fulltext=tok.decode(doc["prefix"]+doc["legend"]).split(story.INSTRUCTION+"\n\n")[1].strip()
        html.append('<details'+(' open' if idx==0 else '')+'><summary>'+escape(key.replace("-"," · "))+
                    f' &nbsp; <small>{n}/4 strict</small></summary><blockquote>'+escape(fulltext)+'</blockquote>')
        html.append('<p>'+escape(doc["queries"][0]["question"])+'<br>'+escape(doc["queries"][1]["question"])+'</p>')
        html.append('<div class="scroll"><table><thead><tr><th>Person</th><th>Swap</th><th>Clean</th><th>Key only</th><th>Questions only</th><th>Throughout</th><th>Full alternate</th><th>Strict</th></tr></thead><tbody>')
        for row in group:
            style="tag" if int(row["strict"]) else "tag miss"
            verdict="Yes" if int(row["strict"]) else "No"
            cells=[f'<tr><td>{escape(row["name"])}</td><td>{row["source"]} → {row["donor"]}</td>']
            for c in ("clean","write","read","both","full"):
                prefix='<td class="highlight">' if c in ("write","read") else '<td>'
                cells.append(prefix+escape(row[c+"_raw"])+'</td>')
            html.append(''.join(cells)+f'<td class="{style}">{verdict}</td></tr>')
        html.append('</tbody></table></div><p><small>Both people received the same two questions with their own names.</small></p></details>')
    html.append('''<footer>These artificial cache interventions test a route for information to affect generation. They do not measure natural error rates, inference speedups or human behavior. Results include all attempted responses in the completed run.<br>''')
    html.append(f'<a href="{p.name}">Raw trace</a> · <a href="{p.with_suffix(".pairs.csv").name}">Paired values</a> · <a href="manifest.json">Prompts</a><br>SHA-256 {r["sha256"]}</footer></body></html>')
    return "\n".join(html)

if __name__=="__main__":
    p=HERE/sys.argv[1]
    result=page(p)
    with (HERE/"results.html").open("x") as fp:
        fp.write(result)
