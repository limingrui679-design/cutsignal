"use strict";

const byId = id => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };
const pct = n => n + "%";
const cad = n => "$" + n.toFixed(2);
const radius = p => 100 * p.radius[0] / p.radius[1];
const spread = (p, start) => 100 * (p.cost_sum - start) / start;
const pass = (p, k) => p.revised ? p.affordable[k] : 0;

function fill(id, rows, highlight = -1) {
  const body = byId(id);
  body.replaceChildren();
  rows.forEach((values, i) => {
    const tr = body.insertRow();
    if (i === highlight) tr.className = "current";
    values.forEach((value, j) => {
      const c = document.createElement(j ? "td" : "th");
      if (!j) c.scope = "row";
      c.textContent = value;
      tr.append(c);
    });
  });
}

function plot(points, chosen, limit) {
  const svg = byId("chartArea");
  const w = Math.max(220, Math.floor(svg.getBoundingClientRect().width));
  const h = w < 410 ? 254 : 308;
  const l = 41, r = w - 16, b = h - 52, top = 14;
  const start = points[0].cost_sum;
  const zoom = byId("extent").dataset.full !== "yes";
  const xMax = zoom ? Math.max(limit + 1, 3) : Math.ceil(Math.max(limit, spread(points.at(-1), start), 1));
  const visible = points.filter(p=>spread(p,start)<=xMax);
  const hull = points.filter(p=>p.supported);
  const segment = hull.filter(p=>spread(p,start)<=xMax).map(p=>[spread(p,start),radius(p)]);
  if (segment.length < hull.length) {
    const [x0,y0] = segment.at(-1);
    const next = hull[segment.length];
    const t = (xMax-x0)/(spread(next,start)-x0);
    segment.push([xMax,y0+(radius(next)-y0)*t]);
  }
  const yMax = Math.ceil(segment.at(-1)[1]) || 1;
  const x = v => l + (r - l) * v / xMax;
  const y = v => b - (b - top) * v / yMax;
  const xy = p => [x(spread(p, start)), y(radius(p))];
  svg.replaceChildren();
  svg.setAttribute("viewBox", [0, 0, w, h].join(" "));
  function add(tag, attributes, label) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    if (label !== undefined) node.textContent = label;
    svg.append(node);
  }
  const label = (a, c, s, anchor = "middle") =>
    add("text", {x:a, y:c, fill:"#2f2b25", "font-size":12, "text-anchor":anchor}, s);
  add("rect", {x:l, y:top, width:x(limit)-l, height:b-top, fill:"#e2ede8"});
  add("line", {x1:x(limit), x2:x(limit), y1:top, y2:b, stroke:"#15554d", "stroke-dasharray":"4 3"});
  const ticks = w < 380 ? 2 : 4;
  for (let i=0; i<=ticks; i++) {
    const v = xMax * i / ticks;
    label(x(v), b + 18, v);
  }
  for (let i=0; i<=4; i++) {
    const v = yMax * i / 4;
    add("line", {x1:l, x2:r, y1:y(v), y2:y(v), stroke:"#cbbda8"});
    label(l - 6, y(v)+4, v, "end");
  }
  label((l+r)/2, h-6, "Extra cost at selection (%)");
  add("polyline", {points:segment.map(([a,c])=>[x(a),y(c)].join(",")).join(" "),
    fill:"none", stroke:"#15554d", "stroke-width":1.5});
  for (const p of visible) {
    const [cx, cy] = xy(p);
    if (chosen.includes(p)) add("circle",{cx,cy,r:9,stroke:"#292620","stroke-width":2,fill:"none"});
    if (p.supported) add("circle",{cx,cy,r:4,fill:"#15554d"});
    else add("path",{d:"M"+cx+" "+(cy-5)+" l5 5 -5 5 -5 -5Z",stroke:"#943918",
      "stroke-width":2,fill:"#fffdf9"});
  }
  text("figureText", "Showing " + visible.length + " of " + points.length +
       " efficient options. Rings mark the selected baskets. The dashed line marks the " + pct(limit) +
       " allowance. Only the marks on the green line can be selected by a weighted score.");
}

async function start() {
  const response = await fetch("frontier.json");
  if (!response.ok) throw new Error("Missing data");
  const data = await response.json();
  const categories = data.categories.map(c=>c.split(",")[0]);
  const params = new URLSearchParams(location.search);
  const ids = ["province","omit","premium","buffer"];
  function setup(id, labels, index) {
    const select = byId(id);
    labels.forEach((s,i)=>select.add(new Option(s,i)));
    const n = Number(params.get(id));
    select.selectedIndex = params.has(id) && Number.isInteger(n) && n>=0 && n<labels.length ? n : index;
    select.addEventListener("change", draw);
  }
  setup("province", data.folds.map(p=>p.province), 6);
  setup("omit", ["Nothing",...categories], 6);
  setup("premium", data.premiums.map(pct), 2);
  setup("buffer", data.headroom.map(pct), 2);
  byId("inputs").hidden = byId("results").hidden = false;
  let redraw;
  function draw(){
    const [i,j,t,k] = ids.map(id=>byId(id).selectedIndex);
    const fold = data.folds[i], scenario = fold.scenarios[j];
    const units = ([dollars, remainder])=>dollars * fold.units_per_dollar + remainder;
    const points = scenario.frontier.map(p=>({...p, cost_sum:units(p.total_cad)}));
    const premium = data.premiums[t], buffer = data.headroom[k];
    const chosen = [points[scenario.picks[t]],points[scenario.hull_picks[t]]];
    const scale = fold.units_per_dollar * fold.price_vectors;
    const cost = p => p.cost_sum / scale;
    const threshold = (1+buffer/100)*units(fold.anchor_cad)/scale;
    const max = Math.min(14, cost(points[0])*(1+premium/100));
    const removed = j ? "without " + categories[j-1].toLowerCase() : "all categories";
    const missed = points.filter(p=>!p.supported).length;
    text("status", fold.province + ", " + removed + ". " + missed + " of " + points.length +
         " efficient options are missed by a weighted score. " +
         (chosen[0] === chosen[1] ? "Both rules choose the same basket." : "The two rules choose different baskets."));
    text("place", fold.province + " · CAD per day");
    text("limit","Selection limit " + cad(max) + " · Later budget " + cad(threshold));
    const row = (title,format)=>[title,...chosen.map(format)];
    fill("comparison",[
      row("Mean cost",p=>cad(cost(p))),
      row("Tolerance",p=>pct(radius(p).toFixed(2))),
      row("Revised data",p=>p.revised?"Pass":"Fail"),
      row("Affordable",p=>p.affordable[k]+" / 22"),
      row("Pass both",p=>pass(p,k)+" / 22")
    ]);
    const diff = pass(chosen[0],k)-pass(chosen[1],k);
    text("outcome",diff ? "Considering all options gives " + Math.abs(diff) +
      (diff>0?" more":" fewer") + (Math.abs(diff)===1?" pass.":" passes.") :
      "The two rules pass both checks equally often.");
    fill("counts",categories.map((c,n)=>row(c,p=>p.counts[n])));
    fill("points",points.map(p=>[pct(spread(p,points[0].cost_sum).toFixed(2)),
      pct(radius(p).toFixed(2)),p.supported?"Yes":"No",pass(p,k)+"/22"]));
    redraw = ()=>plot(points,chosen,premium);
    redraw();
    const lookup = name=>data.removed.policies.find(p=>p.policy===name).both[k];
    text("aggregate","All exclusions · later budget +" + pct(buffer));
    fill("summary",data.premiums.map(v=>{
      const a = lookup("premium_"+v), b = lookup("hull_"+v);
      return [pct(v),a,b,(a>b?"+":"")+(a-b)];
    }), t);
    ids.forEach(id=>params.set(id,byId(id).value));
    history.replaceState(null,"","?"+params+location.hash);
  }
  draw();
  byId("extent").addEventListener("click",event=>{
    const button = event.currentTarget;
    const full = button.dataset.full !== "yes";
    button.dataset.full = full ? "yes" : "no";
    button.textContent = full ? "Zoom to selection" : "Show full range";
    redraw();
  });
  new ResizeObserver(()=>redraw()).observe(byId("chartArea").parentElement);
}

start().catch(()=>{
  byId("inputs").hidden = byId("results").hidden = true;
  text("status","The comparison could not load. Open the methods or download the results below.");
});
