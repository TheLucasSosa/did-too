"""Create a temporary DOM self-test for the offline viewer."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
out=here.parents[1]/".pilot"/"p11-browser.html"
html=(here/sys.argv[1]).read_text()
test="""<script>
let count=0;
for (const [name,doc] of Object.entries(stories)){
  el('story').value=name;
  el('story').dispatchEvent(new Event('change'));
  for(const version of ['0','1'])for(const list of ['same','other']){
    for(const id of ['version','variant']){
      el(id).value=id==='version'?version:list;
      el(id).dispatchEvent(new Event('change'));
    }
    for(let n=0;n<6;n++){
      el('swap').selectedIndex=n;
      el('swap').dispatchEvent(new Event('change'));
      const view=doc.versions[version].variants[list];
      const expected=view.cases[el('swap').value];
      const observed=Array.from(document.querySelectorAll('#answers .value')).map(e=>e.textContent);
      const target=['clean','table','question','both'].flatMap(t=>t==='clean'?[...expected[t],'—']:expected[t]);
      if(observed.length!==12||target.some((v,k)=>observed[k]!==v)||el('list').textContent!==view.first)throw Error('Readout');
      if(document.documentElement.scrollWidth>innerWidth)throw Error('Overflow '+name+innerWidth);
      count++;
    }
  }
}
document.title='Passed '+count+' cases at '+innerWidth;
</script>"""
out.write_text(html.replace("</html>",test+"</html>"))
