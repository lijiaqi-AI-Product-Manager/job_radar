"""Offline shortlist. No dynamic script or stylesheet interpolation from query data."""

STYLE = """
:root{--ink:#112f42;--muted:#476275;--line:#d6e2e3;--teal:#006955;--pale:#ddf6ec;--paper:#f5f7f5}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
main{max-width:1160px;margin:auto;padding:0 clamp(16px,4vw,52px) 48px}
header,nav,.bar,.brand,footer,.state{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
header,.bar,footer{justify-content:space-between}
header{padding:24px 0 18px;border-bottom:1px solid var(--line);color:var(--muted);font-size:14px}
.brand{font-size:20px;letter-spacing:-.5px;color:var(--ink)}
svg{width:32px;height:32px;flex-shrink:0}
h1{font-size:clamp(28px,4vw,42px);margin:0;letter-spacing:-.03em}
h2{font-size:20px;margin:16px 0 4px;line-height:1.4}
p{margin:4px 0}
.bar{margin:22px 0 4px}
.count{font-size:18px;font-weight:650;font-variant-numeric:tabular-nums}
small,.muted,dt{color:var(--muted);font-size:14px}
nav{padding:14px 0 8px}
button,input,a,summary{font:inherit;color:inherit;min-height:42px}
button,input,a{border:1px solid #b9cdcf;border-radius:11px;padding:8px 14px;background:white}
button,summary,a{cursor:pointer;font-weight:600;font-size:14px}
button:hover:enabled,a:hover{border-color:var(--teal);color:var(--teal)}
button:disabled{opacity:.58;cursor:default}
button[aria-pressed=true],a{background:var(--ink);color:white;border-color:var(--ink)}
a{display:inline-flex;align-items:center;gap:10px;text-decoration:none}
a:hover,button[aria-pressed=true]:hover:enabled{color:white;background:var(--teal)}
input{min-width:0;flex:1 1 270px}
input::placeholder{color:var(--muted)}
:focus-visible{outline:3px solid #0872d3;outline-offset:3px}
#board{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:16px}
article,.empty{padding:clamp(16px,2.2vw,26px);border-radius:19px;background:#fff;border:1px solid var(--line)}
article{display:flex;flex-direction:column;box-shadow:0 4px 12px #183a4210}
article.selected{border-color:#218b77;box-shadow:inset 0 0 0 1px #218b77}
article .bar{margin:0}
.state{font-size:13px;font-weight:650}
.tag{padding:4px 10px;border-radius:16px;background:#fff1d9;color:#774913}
.recent{color:var(--teal);background:var(--pale)}
.company{font-size:15px;color:var(--muted)}
dl{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin:16px 0;padding:13px 0;gap:10px;border-block:1px solid var(--line)}
dd{margin:2px 0 0;font-weight:650;font-size:15px}
.caution{font-size:14px;color:#774913;background:#fff3de;padding:10px 14px;border-radius:10px;margin:9px 0}
footer{margin-top:auto;padding-top:16px;align-items:flex-end}
footer small{max-width:100%}
details{font-size:14px;color:var(--muted);margin-top:6px}
summary{display:list-item;min-height:32px;line-height:32px;color:var(--teal)}
.empty{margin-top:16px}
#comparison{overflow-x:auto;margin-top:18px}
table{border-spacing:0;background:white;min-width:100%;border:1px solid var(--line);border-radius:13px}
th,td{text-align:left;min-width:210px;max-width:350px;vertical-align:top;border-bottom:1px solid var(--line);padding:14px 16px}
th:first-child{position:sticky;left:0;background:#edf3f2;min-width:105px;width:135px;max-width:155px}
tr:last-child>*{border-bottom:0}
@media(max-width:760px){#board{grid-template-columns:1fr}nav{gap:6px}button{padding:8px 10px}header{padding:16px 0}.bar{margin-top:15px}}
@media(max-width:470px){dl{grid-template-columns:repeat(2,minmax(0,1fr))}input{flex-basis:100%}}
@media print{body{background:white}main{padding:0}nav,button,#notice,summary{display:none!important}
#comparison{overflow:visible}#comparison table{table-layout:fixed;width:100%;min-width:0}
#comparison :is(td,th){min-width:0;width:auto;overflow-wrap:anywhere;padding:6px;font-size:10pt}
#board:not([hidden]){display:block!important}
#comparison:has(tr>:nth-child(5)){display:none!important}
#comparison:not([hidden]):has(tr>:nth-child(5))~#board{display:block!important}
article{box-shadow:none;break-inside:avoid;margin-bottom:12px}
a{display:block;background:white;color:var(--ink);border:none;padding:0}a:after{display:block;content:attr(href);font-weight:400;font-size:12px}}
"""

SCRIPT = r"""
const $ = id => document.getElementById(id);
const cards = Array.from(document.querySelectorAll("article"));
const saved = new Set();
const mode = $("saved"), compare = $("compare"), input = $("filter");
const active = button => button.getAttribute("aria-pressed") === "true";
const press = (button, enabled) => button.setAttribute("aria-pressed", String(enabled));
const normalize = value => value.normalize("NFKC").toLocaleLowerCase(document.documentElement.lang);
const index = cards.map(card => normalize(card.dataset.search));
function buildTable() {
  const table = $("comparison").querySelector("table");
  table.replaceChildren();
  const parts = Array.from(saved, card => {
    const [state, role, ...rest] = card.querySelectorAll("[data-row]");
    return [role, state, ...rest];
  });
  if (!parts.length) return;
  parts[0].forEach((item, i) => {
    const tr = table.insertRow();
    const label = document.createElement("th");
    label.scope = "row";
    label.textContent = item.dataset.row;
    tr.append(label);
    parts.forEach(column => {
      const cell = document.createElement(i ? "td" : "th");
      if (!i) cell.scope = "col";
      const link = column[i].querySelector("a");
      if (link) cell.append(link.cloneNode(true));
      else cell.textContent = column[i].textContent;
      tr.append(cell);
    });
  });
}
function refresh() {
  compare.disabled = saved.size < 2;
  if (compare.disabled) press(compare, false);
  const comparing = active(compare);
  const terms = normalize(input.value).trim().split(/\s+/);
  let count = 0;
  cards.forEach((card, i) => {
    card.hidden = comparing ? !saved.has(card)
       : (active(mode) && !saved.has(card)) || !terms.every(term => index[i].includes(term));
    if (!card.hidden) count++;
  });
  $("visible").textContent = count;
  $("number").textContent = saved.size;
  $("empty").hidden = count !== 0;
  $("board").hidden = comparing;
  $("comparison").hidden = !comparing;
  if (comparing) buildTable();
}
cards.forEach(card => {
  const button = card.querySelector("button");
  button.onclick = () => {
    if (saved.has(card)) saved.delete(card);
    else saved.add(card);
    const selected = saved.has(card);
    press(button, selected);
    button.textContent = selected ? button.dataset.saved : button.dataset.save;
    card.classList.toggle("selected", selected);
    refresh();
  };
});
input.oninput = () => {press(compare, false); refresh();};
mode.onclick = () => {press(compare, false); press(mode, !active(mode)); refresh();};
compare.onclick = () => {press(compare, !active(compare)); refresh();};
function clearFilters() {
  press(mode, false); press(compare, false); input.value = ""; refresh(); input.focus();
}
$("clear").onclick = $("reset").onclick = clearFilters;
$("print").onclick = () => window.print();
$("controls").hidden = $("notice").hidden = false;
cards.forEach(card => {card.querySelector("button").hidden = false;});
refresh();
"""
