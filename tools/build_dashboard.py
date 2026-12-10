"""
tools/build_dashboard.py
------------------------
Turns one pipeline run folder into a single, self-contained HTML results dashboard
(no internet needed, opens in any browser by double-clicking).

It shows: the headline numbers, every agent's Markdown file, every unit's decision
(searchable and filterable), and the report figures.

Inputs : a run folder (default results/real_run_2026-12-10) and report/figures/
Output : <run folder>/dashboard.html

Usage:  python tools/build_dashboard.py [--run results/real_run_2026-12-10]
"""

import argparse
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "report" / "figures"

AGENT_FILES = ["00_run_summary.md", "01_sensor_profiler.md", "02_method_selector.md",
               "03_prognostics_analyst.md", "04_maintenance_planner.md"]

FIGURES = [  # (file, caption) in reading order
    ("f02_operating_states", "Operating states: a different 'normal' in every flight condition"),
    ("f03_raw_vs_state_z", "Raw sensor vs the same sensor as a state z-score"),
    ("f04_health_index_over_life", "Health index over the life of every training engine"),
    ("f05_early_warning_lead_time", "Early warning before failure"),
    ("f11_states_ablation", "Ignoring states fails in both directions"),
    ("f10_periodicity_evidence", "The evidence behind z-score or FFT"),
    ("f09_bearing_spectra", "Bearing spectrum: healthy vs faulty"),
    ("f06_predicted_vs_true_rul", "Predicted vs true remaining life"),
    ("f08_model_comparison", "Remaining-life error vs baselines"),
    ("f07_feature_importance", "What the Random Forest relied on"),
    ("f12_actions_vs_truth", "Final action vs true remaining life"),
    ("f13_guard_effect", "Decision model vs guard"),
    ("f14_decision_confidence", "How sure the decision model was"),
    ("f15_cost_comparison", "Illustrative cost of three policies"),
]


def img64(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def build(run_dir: Path) -> Path:
    decisions = json.loads((run_dir / "decisions.json").read_text(encoding="utf-8"))
    extra = json.loads((FIG / "extra_metrics.json").read_text(encoding="utf-8"))
    agents = {name: (run_dir / name).read_text(encoding="utf-8") for name in AGENT_FILES if (run_dir / name).exists()}
    figs = [{"src": img64(FIG / f"{f}.png"), "cap": c} for f, c in FIGURES if (FIG / f"{f}.png").exists()]
    data = {"run_id": decisions["run_id"], "scores": decisions["scores"], "n8n": decisions.get("n8n", {}),
            "decisions": decisions["decisions"], "extra": extra, "agents": agents, "figs": figs}
    html = TEMPLATE.replace("/*DATA*/null", json.dumps(data))
    out = run_dir / "dashboard.html"
    out.write_text(html, encoding="utf-8")
    return out


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Turbofan agentic health monitoring - run dashboard</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#191919;--ink2:#666;--line:#e3e5e8;--blue:#257de0;--crit:#d93636;--warn:#b87d00;--good:#008a17}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{background:#0f2747;color:#fff;padding:22px 32px}header h1{margin:0;font-size:22px}header p{margin:4px 0 0;color:#c7d6ea}
nav{display:flex;gap:4px;padding:0 32px;background:#0f2747}nav button{background:none;border:0;color:#c7d6ea;padding:10px 16px;font-size:14px;cursor:pointer;border-bottom:3px solid transparent}
nav button.on{color:#fff;border-bottom-color:#6fb0ff}main{padding:24px 32px;max-width:1280px;margin:auto}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-bottom:20px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}.tile .v{font-size:28px;font-weight:700}.tile .k{color:var(--ink2);font-size:12.5px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin-bottom:16px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:900px){.grid2{grid-template-columns:1fr}}
img{max-width:100%;display:block;margin:auto}.cap{color:var(--ink2);font-size:12.5px;margin-top:6px;text-align:center}
.flow{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:13px}.flow span{background:#eef5fd;border:1px solid #cfe2f9;border-radius:8px;padding:8px 10px}.flow b{color:var(--ink2)}
.md h1{font-size:19px}.md h2{font-size:16px;border-bottom:1px solid var(--line);padding-bottom:4px}.md table{border-collapse:collapse;margin:8px 0;font-size:13px}
.md th,.md td,table.t th,table.t td{border:1px solid var(--line);padding:4px 8px;text-align:left}.md th,table.t th{background:#f0f2f5}
.md code{background:#f0f2f5;padding:1px 4px;border-radius:4px}.agentnav{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.agentnav button,.filters select,.filters input{border:1px solid var(--line);background:#fff;border-radius:8px;padding:7px 10px;font-size:13px;cursor:pointer}
.agentnav button.on{background:var(--blue);color:#fff;border-color:var(--blue)}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}table.t{border-collapse:collapse;width:100%;font-size:13px}
table.t th{cursor:pointer;position:sticky;top:0}table.t tr:hover td{background:#f7fbff}.scroll{max-height:620px;overflow:auto}
.pill{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;border:1px solid}
.a-ground_engine{color:var(--crit);border-color:#f2b8b8}.a-human_review{color:var(--warn);border-color:#ecd59a}.a-schedule_maintenance{color:#0b5bb5;border-color:#b9d5f5}.a-monitor{color:#555;border-color:#ddd}.a-log_only{color:#888;border-color:#eee}
.hide{display:none}footer{color:var(--ink2);font-size:12px;text-align:center;padding:20px}
</style></head><body>
<header><h1>State-aware agentic health monitoring: turbofan engines and bearings</h1>
<p id="sub"></p></header>
<nav><button data-t="ov" class="on">Overview</button><button data-t="ag">Agent outputs</button><button data-t="de">Decisions</button><button data-t="fi">Figures</button></nav>
<main>
<section id="ov"></section>
<section id="ag" class="hide"><div class="agentnav" id="agnav"></div><div class="card md" id="agbody"></div></section>
<section id="de" class="hide"><div class="card"><div class="filters">
<input id="q" placeholder="search unit, e.g. u103"><select id="fs"><option value="">all streams</option></select>
<select id="fa"><option value="">all final actions</option></select><select id="fg"><option value="">all guard outcomes</option><option value="accepted">accepted</option><option value="changed">changed by guard</option></select>
<span id="cnt" style="align-self:center;color:var(--ink2)"></span></div>
<div class="scroll"><table class="t" id="tbl"><thead><tr></tr></thead><tbody></tbody></table></div></div></section>
<section id="fi" class="hide"><div class="grid2" id="figs"></div></section>
</main>
<footer>Generated by tools/build_dashboard.py from the run folder. Everything is embedded; no internet needed.</footer>
<script>
const D=/*DATA*/null;
const $=s=>document.querySelector(s),esc=s=>String(s??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
$("#sub").textContent=`Run ${D.run_id} · college PC · crewAI agents + Jev-style decision model (tev1) + n8n · NASA C-MAPSS FD002/FD001 and CWRU bearings`;
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{document.querySelectorAll("nav button").forEach(x=>x.classList.toggle("on",x===b));["ov","ag","de","fi"].forEach(id=>$("#"+id).classList.toggle("hide",id!==b.dataset.t))});
// ---- overview
const S=D.scores,E=D.extra,dec=D.decisions,changed=dec.filter(d=>d.proposed!==d.final_action).length;
const tiles=[[E.rmse_capped_fd002.toFixed(1)+" cycles","remaining-life error (RMSE), 259 unseen test engines"],[S.critical_missed+" of "+S.engines_truly_critical,"engines within 15 cycles of failure left without action"],
[E.lead_time["watch_1.5"].median_cycles+" cycles","median early warning (watch level), 260 of 260 engines warned"],[S.faulty_bearings_actioned+" / "+S.faulty_bearings,"faulty bearing recordings actioned (0 healthy ones)"],
[dec.length,"units decided by the Jev decision model (no rule fallback)"],[changed,"proposals changed by the safety guard"],
[D.n8n.payload_orders??"–","work orders filed by n8n"],["₹"+E.cost_crore["this system"]+" cr","illustrative cost vs ₹"+E.cost_crore["run to failure (no monitoring)"]+" cr run-to-failure"]];
$("#ov").innerHTML=`<div class="tiles">${tiles.map(t=>`<div class="tile"><div class="v">${t[0]}</div><div class="k">${t[1]}</div></div>`).join("")}</div>
<div class="card"><b>How a run works</b><div class="flow" style="margin-top:10px"><span>Sensor data</span><b>→</b><span>1 Sensor Profiler<br><small>states, periodicity</small></span><b>→</b><span>2 Method Selector<br><small>z-score or FFT</small></span><b>→</b><span>3 Prognostics Analyst<br><small>health index, remaining life</small></span><b>→</b><span>4 Maintenance Planner<br><small>Jev choice + safety guard + LLM review</small></span><b>→</b><span>n8n<br><small>work orders</small></span></div></div>
<div class="grid2">${D.figs.filter((f,i)=>[2,3,10,11].includes(i)).map(f=>`<div class="card"><img src="${f.src}"><div class="cap">${esc(f.cap)}</div></div>`).join("")}</div>`;
// ---- agents (small Markdown renderer: headings, tables, lists, bold, italics, code)
function md(t){const L=t.replace(/\r/g,"").split("\n");let h="",i=0;const inl=s=>esc(s).replace(/`([^`]+)`/g,"<code>$1</code>").replace(/\*\*([^*]+)\*\*/g,"<b>$1</b>").replace(/\*([^*]+)\*/g,"<i>$1</i>");
while(i<L.length){let l=L[i];if(/^#{1,4} /.test(l)){const n=l.match(/^#+/)[0].length;h+=`<h${n}>${inl(l.slice(n+1))}</h${n}>`;i++}
else if(l.startsWith("|")){const rows=[];while(i<L.length&&L[i].startsWith("|")){rows.push(L[i]);i++}const cells=r=>r.split("|").slice(1,-1).map(c=>c.trim());
h+="<table><tr>"+cells(rows[0]).map(c=>`<th>${inl(c)}</th>`).join("")+"</tr>"+rows.slice(2).map(r=>"<tr>"+cells(r).map(c=>`<td>${inl(c)}</td>`).join("")+"</tr>").join("")+"</table>"}
else if(/^\s*[-*] /.test(l)){h+="<ul>";while(i<L.length&&/^\s*[-*] /.test(L[i])){h+=`<li>${inl(L[i].replace(/^\s*[-*] /,""))}</li>`;i++}h+="</ul>"}
else if(l.trim()===""){i++}else{let p=[];while(i<L.length&&L[i].trim()!==""&&!/^(#|\||\s*[-*] )/.test(L[i])){p.push(L[i]);i++}h+=`<p>${inl(p.join(" "))}</p>`}}return h}
const names=Object.keys(D.agents);$("#agnav").innerHTML=names.map((n,k)=>`<button data-k="${n}" class="${k?"":"on"}">${n}</button>`).join("");
const showAg=n=>{$("#agbody").innerHTML=md(D.agents[n]);document.querySelectorAll("#agnav button").forEach(b=>b.classList.toggle("on",b.dataset.k===n))};
document.querySelectorAll("#agnav button").forEach(b=>b.onclick=()=>showAg(b.dataset.k));showAg(names[0]);
// ---- decisions table
const cols=[["stream","stream"],["unit","unit"],["predicted_rul_cycles","predicted RUL"],["true_rul","true RUL"],["health_index","health index"],["proposed","tev1 proposed"],["probability","probability"],["final_action","final action"],["guard","guard"]];
$("#tbl thead tr").innerHTML=cols.map(c=>`<th data-c="${c[0]}">${c[1]} ↕</th>`).join("");
const uniq=k=>[...new Set(dec.map(d=>d[k]))].sort();uniq("stream").forEach(v=>$("#fs").innerHTML+=`<option>${v}</option>`);uniq("final_action").forEach(v=>$("#fa").innerHTML+=`<option>${v}</option>`);
let sortC="predicted_rul_cycles",asc=true;
function render(){const q=$("#q").value.trim().toLowerCase(),fs=$("#fs").value,fa=$("#fa").value,fg=$("#fg").value;
let r=dec.filter(d=>(!q||String(d.unit).toLowerCase().includes(q))&&(!fs||d.stream===fs)&&(!fa||d.final_action===fa)&&(!fg||(fg==="accepted"?d.guard==="accepted":d.proposed!==d.final_action)));
r.sort((a,b)=>{const x=a[sortC],y=b[sortC];return (x==null)-(y==null)||(x<y?-1:x>y?1:0)*(asc?1:-1)});
$("#cnt").textContent=r.length+" of "+dec.length+" units";
$("#tbl tbody").innerHTML=r.map(d=>"<tr>"+cols.map(([k])=>{let v=d[k];if(k==="final_action"||k==="proposed")v=`<span class="pill a-${v}">${esc(String(v).replace("_"," ").replace("_"," "))}</span>`;else if(typeof v==="number")v=Number.isInteger(v)?v:v.toFixed(2);else v=esc(v);return`<td>${v??"–"}</td>`}).join("")+"</tr>").join("")}
document.querySelectorAll("#tbl th").forEach(th=>th.onclick=()=>{const c=th.dataset.c;asc=sortC===c?!asc:true;sortC=c;render()});["#q","#fs","#fa","#fg"].forEach(s=>$(s).oninput=render);render();
// ---- figures
$("#figs").innerHTML=D.figs.map(f=>`<div class="card"><img src="${f.src}" loading="lazy"><div class="cap">${esc(f.cap)}</div></div>`).join("");
</script></body></html>"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "results" / "real_run_2026-12-10"))
    print("saved", build(Path(ap.parse_args().run)))
