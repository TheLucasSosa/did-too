"""Build a local test page for both wide and narrow widths. The replay is unchanged."""
from pathlib import Path
from html import escape
import sys
here=Path(__file__).resolve().parent
target=here.parents[1]/".pilot"/"p13-browser.html"
page=(here/sys.argv[1]).read_text()
test="""<script>
let n=0;
const assert=(value,msg)=>{if(!value)throw Error(msg)};
for(let j=0;j<48;j++){
  pick.selectedIndex=j;
  pick.dispatchEvent(new Event('change'));
  const c=D.cases[j];
  assert(get('orders').children.length===2,'layout');
  assert(document.documentElement.scrollWidth<=innerWidth,'overflow '+innerWidth);
  assert(get('q').textContent===c.question.color,'question');
  const colors=Array.from(get('rows').querySelectorAll('b')).map(x=>x.textContent);
  const expected=Object.keys(arms).flatMap(k=>c.trials.map(v=>v[k][0]));
  assert(colors.length===10 && expected.every((x,z)=>x===colors[z]),'answer');
  assert(get('orders').children[0].children[2].classList.contains('temp'),'middle');
  assert(get('orders').children[1].children[4-c.fixed].classList.contains('temp'),'edge');
  n++;
}
get('next').click();assert(pick.selectedIndex===0,'next');
get('prev').click();assert(pick.selectedIndex===47,'previous');
parent.document.title+=' '+n+'@'+innerWidth;
</script>"""
doc=escape(page.replace("</html>",test+"</html>"),quote=True)
target.write_text('<!doctype html><html><title>Passed</title><body>'+''.join(
 f'<iframe style="border:0;width:{w}px;height:1800px" srcdoc="{doc}"></iframe>' for w in (390,1080))+'</body></html>')
