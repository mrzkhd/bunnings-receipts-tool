"""Generate the single-file searchable receipts HTML with a barcode modal.

Pure function of a list of receipt dicts:
  {ref, date(YYYY-MM-DD or dd/mm/yyyy str), store, total(float|str),
   barcode(str|None), items: [[code, desc, qty, price], ...]}
No file I/O, no network, no external assets — the output works offline.
"""
import re


def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _fmt_total(total):
    if isinstance(total, (int, float)):
        return "$%.2f" % total
    return _esc(total) if total else ""


def _date_key(d):
    # Accept ISO (YYYY-MM-DD...) or dd/mm/yyyy; return a sortable tuple.
    if re.match(r"\d{4}-\d{2}-\d{2}", str(d)):
        return str(d)[:10]
    m = str(d).split("/")
    if len(m) == 3:
        return f"{m[2]}-{m[1]}-{m[0]}"
    return "0000-00-00"


# Inline JS: Code 128 SVG generator mirroring lib/code128.encode_to_modules.
_JS_BARCODE = r"""
var C128=["212222","222122","222221","121223","121322","131222","122213","122312","132212","221213","221312","231212","112232","122132","122231","113222","123122","123221","223211","221132","221231","213212","223112","312131","311222","321122","321221","312212","322112","322211","212123","212321","232121","111323","131123","131321","112313","132113","132311","211313","231113","231311","112133","112331","132131","113123","113321","133121","313121","211331","231131","213113","213311","213131","311123","311321","331121","312113","312311","332111","314111","221411","431111","111224","111422","121124","121421","141122","141221","112214","112412","122114","122411","142112","142211","241211","221114","413111","241112","134111","111242","121142","121241","114212","124112","124211","411212","421112","421211","212141","214121","412121","111143","111341","131141","114113","114311","411113","411311","113141","114131","311141","411131","211412","211214","211232","2331112"];
function code128svg(data){
  if(!data) return '';
  var s=[],mode;
  function dig(i,n){for(var k=0;k<n;k++){if(i+k>=data.length||data[i+k]<'0'||data[i+k]>'9')return false;}return true;}
  if(dig(0,2)){mode='C';s.push(105);}else{mode='B';s.push(104);}
  var i=0;
  while(i<data.length){
    if(mode=='C'){
      if(dig(i,2)){s.push(parseInt(data.substr(i,2),10));i+=2;}
      else{s.push(100);mode='B';}
    }else{
      if(dig(i,4)){s.push(99);mode='C';}
      else{s.push(data.charCodeAt(i)-32);i++;}
    }
  }
  var chk=s[0];for(var k=1;k<s.length;k++)chk+=k*s[k];chk%=103;s.push(chk);s.push(106);
  var widths='';for(var k=0;k<s.length;k++)widths+=C128[s[k]];
  var M=3,H=90,Q=10*M,x=Q,bars='',bar=true;
  for(var k=0;k<widths.length;k++){var w=parseInt(widths[k],10)*M;
    if(bar)bars+='<rect x="'+x+'" y="0" width="'+w+'" height="'+H+'" fill="#000"/>';
    x+=w;bar=!bar;}
  var W=x+Q;
  return '<svg xmlns="http://www.w3.org/2000/svg" width="'+W+'" height="'+(H+24)+'" viewBox="0 0 '+W+' '+(H+24)+'"><rect width="'+W+'" height="'+(H+24)+'" fill="#fff"/>'+bars+'<text x="'+(W/2)+'" y="'+(H+18)+'" font-family="monospace" font-size="14" text-anchor="middle" fill="#000">'+data+'</text></svg>';
}
"""


def render_page(receipts):
    order = sorted(receipts, key=lambda r: _date_key(r.get("date", "")), reverse=True)
    total_units = sum(it[2] for r in receipts for it in r.get("items", []))
    total_items = sum(len(r.get("items", [])) for r in receipts)

    cards = []
    for r in order:
        ref = r["ref"]; date = r.get("date", ""); store = r.get("store", "")
        tot = _fmt_total(r.get("total", ""))
        barcode = r.get("barcode") or ""
        its = r.get("items", [])
        units = sum(it[2] for it in its)
        rows = []
        for code, desc, qty, price in its:
            srch = (str(code) + " " + str(desc)).lower()
            rows.append(
                '<tr data-it="{s}"><td class=num>{code}</td><td class=it>{desc}</td>'
                '<td class=q>{qty}</td><td class=p>{price}</td></tr>'.format(
                    s=_esc(srch), code=_esc(code), desc=_esc(desc),
                    qty=qty, price=_esc(price)))
        itemblob = re.sub(r"\s+", "", " ".join(str(c) + str(d) for c, d, _q, _p in its)).lower()
        headblob = re.sub(r"\s+", "", (str(date) + str(store) + str(ref))).lower()
        cards.append(
            '<div class=rc data-n="{n}" data-u="{u}" data-head="{head}" '
            'data-items="{items}" data-barcode="{bc}" data-ref="{ref}" '
            'data-date="{date}" data-store="{store}" data-total="{tot}">'
            '<div class=rh><span class=dt>{date}</span><span class=st>{store}</span>'
            '<span class=tt>{tot}</span>'
            '<span class=ct data-n="{n}" data-u="{u}">{n} item{s} · {u} unit{us}</span>'
            '<span class=rid>#{ref}</span></div>'
            '<table class=itab>'
            '<thead><tr><th class=num>Item #</th><th>Item</th>'
            '<th class=q>Qty</th><th class=p>Price</th></tr></thead>'
            '<tbody>{rows}</tbody></table></div>'.format(
                n=len(its), u=units, head=_esc(headblob), items=_esc(itemblob),
                bc=_esc(barcode), ref=_esc(ref), date=_esc(date), store=_esc(store),
                tot=tot, s=("" if len(its) == 1 else "s"),
                us=("" if units == 1 else "s"), rows="\n".join(rows)))

    doc = _TEMPLATE.format(
        tr=len(order), ti=total_items, tu=total_units,
        cards="\n".join(cards), js_barcode=_JS_BARCODE)
    return doc


_TEMPLATE = r"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Bunnings Receipts</title>
<style>
:root{{--bg:#0f1115;--card:#181b22;--ink:#e8eaed;--mut:#9aa0a6;--accent:#0d7d3f;--line:#2a2f3a}}
*{{box-sizing:border-box}}
body{{margin:0;font:14px/1.45 -apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}}
header{{position:sticky;top:0;background:var(--card);border-bottom:1px solid var(--line);padding:14px 18px;z-index:5}}
h1{{margin:0 0 8px;font-size:17px}} h1 span{{color:var(--accent)}}
.bar{{display:flex;gap:10px;flex-wrap:wrap;align-items:center}}
#q{{flex:1;min-width:220px;padding:10px 12px;border-radius:8px;border:1px solid var(--line);background:#0c0e12;color:var(--ink);font-size:15px}}
.count{{color:var(--mut);font-size:13px;white-space:nowrap}}
.note{{color:var(--mut);font-size:12px;margin-top:6px}}
.wrap{{padding:14px 18px;max-width:900px;margin:0 auto}}
.rc{{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:0 0 12px;overflow:hidden}}
.rh{{display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:10px 14px;border-bottom:1px solid var(--line);background:#10131a;cursor:pointer}}
.rh .dt{{font-weight:600}} .rh .st{{color:var(--accent);font-weight:600}}
.rh .tt{{color:#7fd6a0}} .rh .ct{{color:var(--mut);font-size:12px}}
.rh .rid{{color:var(--mut);font-size:11px;margin-left:auto;font-family:ui-monospace,monospace}}
.itab{{width:100%;border-collapse:collapse}}
.itab th{{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#6b7280;text-align:left;font-weight:600;padding:6px 14px;border-bottom:1px solid var(--line)}}
.itab th.q,.itab th.p{{text-align:right}}
.itab td{{padding:6px 14px;border-bottom:1px solid #20242e;vertical-align:top;cursor:pointer}}
.itab tr:last-child td{{border-bottom:0}}
.itab td.num{{font-family:ui-monospace,monospace;color:var(--mut);font-size:12px;white-space:nowrap;width:120px}}
.itab td.q{{text-align:right;width:48px;color:#cdd2d8}}
.itab td.p{{text-align:right;white-space:nowrap;color:#7fd6a0;width:90px}}
tr.hit td{{background:#332b05}} tr.hit td.it{{color:#ffe98a}}
.hidden{{display:none}}
#ov{{position:fixed;inset:0;background:rgba(0,0,0,.7);display:none;align-items:center;justify-content:center;z-index:10}}
#ov.on{{display:flex}}
#mb{{background:#fff;color:#000;border-radius:12px;padding:20px;max-width:90vw;text-align:center;overflow:hidden}}
#mbbc svg{{max-width:100%;height:auto;display:block;margin:0 auto}}
#mb .meta{{margin:0 0 12px;font:13px/1.4 -apple-system,sans-serif;color:#222}}
#mb .pay{{font-family:ui-monospace,monospace;font-size:13px;color:#444;margin-top:8px;word-break:break-all}}
#mb .none{{color:#a00;font-weight:600}}
</style></head><body>
<header>
<h1>Bunnings — <span>{tr}</span> receipts · {ti} line items · {tu} units purchased</h1>
<div class=bar>
<input id=q placeholder="Search item name or item number. Add a leading/trailing space for whole-word match." autofocus>
<span class=count id=count></span>
</div>
<div class=note>Click any receipt or item row to show its scannable barcode. Item search shows only matching item(s); store/date search shows the full receipt.</div>
</header>
<div class=wrap id=list>
{cards}
</div>
<div id=ov><div id=mb>
<div class=meta id=mbmeta></div>
<div id=mbbc></div>
<div class=pay id=mbpay></div>
</div></div>
<script>
{js_barcode}
var q=document.getElementById('q'),cnt=document.getElementById('count');
var cards=[].slice.call(document.querySelectorAll('.rc'));
function norm(s){{return ' '+s.toLowerCase().replace(/\s+/g,' ').trim()+' ';}}
function makeMatcher(raw){{
  var lead=/^\s/.test(raw),trail=/\s$/.test(raw);
  var core=raw.trim().toLowerCase();
  if(!core)return null;
  if(lead||trail)return {{mode:'space',q:(lead?' ':'')+core.replace(/\s+/g,' ')+(trail?' ':'')}};
  return {{mode:'flat',q:core.replace(/\s+/g,'')}};
}}
function hits(text,m){{
  return m.mode=='space'?norm(text).indexOf(m.q)>=0
                        :text.toLowerCase().replace(/\s+/g,'').indexOf(m.q)>=0;
}}
function upd(){{
  var m=makeMatcher(q.value);var vr=0,vi=0;
  cards.forEach(function(c){{
    var rows=[].slice.call(c.querySelectorAll('tbody tr'));
    var ct=c.querySelector('.ct');var n=c.dataset.n,u=c.dataset.u;
    var full=n+' item'+(n=='1'?'':'s')+' · '+u+' unit'+(u=='1'?'':'s');
    if(!m){{c.classList.remove('hidden');rows.forEach(function(tr){{tr.classList.remove('hidden','hit');}});ct.textContent=full;vr++;vi+=rows.length;return;}}
    var matched=rows.filter(function(tr){{return hits(tr.dataset.it,m);}});
    var headMatch=m.mode=='space'?hits(c.querySelector('.rh').textContent,m):c.dataset.head.indexOf(m.q)>=0;
    if(matched.length){{
      rows.forEach(function(tr){{var hit=matched.indexOf(tr)>=0;tr.classList.toggle('hidden',!hit);tr.classList.toggle('hit',hit);}});
      c.classList.remove('hidden');vr++;vi+=matched.length;
      ct.textContent=matched.length+' of '+n+' match'+(matched.length==1?'':'es');
    }}else if(headMatch){{rows.forEach(function(tr){{tr.classList.remove('hidden','hit');}});c.classList.remove('hidden');vr++;vi+=rows.length;ct.textContent=full;}}
    else{{c.classList.add('hidden');}}
  }});
  cnt.textContent=m?(vi+' item'+(vi==1?'':'s')+' in '+vr+' receipt'+(vr==1?'':'s')):(vr+' / '+cards.length+' receipts');
}}
q.addEventListener('input',upd);upd();

var ov=document.getElementById('ov');
function showModal(c){{
  document.getElementById('mbmeta').innerHTML=
    '<b>'+c.dataset.date+'</b> · '+c.dataset.store+' · '+(c.dataset.total||'')+'<br>#'+c.dataset.ref;
  var bc=c.dataset.barcode;
  if(bc){{document.getElementById('mbbc').innerHTML=code128svg(bc);
         document.getElementById('mbpay').textContent=bc;}}
  else{{document.getElementById('mbbc').innerHTML='<div class=none>Barcode unavailable for this receipt</div>';
        document.getElementById('mbpay').textContent='';}}
  ov.classList.add('on');
}}
cards.forEach(function(c){{
  c.querySelector('.rh').addEventListener('click',function(){{showModal(c);}});
  [].slice.call(c.querySelectorAll('tbody tr')).forEach(function(tr){{
    tr.addEventListener('click',function(e){{e.stopPropagation();showModal(c);}});
  }});
}});
ov.addEventListener('click',function(e){{if(e.target===ov)ov.classList.remove('on');}});
document.addEventListener('keydown',function(e){{if(e.key=='Escape')ov.classList.remove('on');}});
</script></body></html>"""
