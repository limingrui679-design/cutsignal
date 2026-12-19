"use strict";

const el = id => document.getElementById(id);
const arms = ["bootstrap", "guided"];
const round = n => n.toFixed(4).replace(/^-0\.0000$/, "0.0000");
const read = (parent, tag, content) => {
  const node = document.createElement(tag);
  node.textContent = content;
  parent.append(node);
  return node;
};

function barPlot(id, rows, maximum) {
  const box = el(id);
  box.replaceChildren();
  for (const [name, value, display, accent] of rows) {
    const row = read(box, "div", "");
    if (accent) row.className = "accent";
    read(row, "b", name);
    read(row, "strong", display);
    const track = read(row, "i", "");
    track.setAttribute("aria-hidden", "true");
    read(track, "span", "").style.width = 100 * value / maximum + "%";
  }
}

function compare(data) {
  const r = data.repeatability[el("budget").value];
  const a = r.bootstrap;
  const b = r.guided;
  const change = a.action_splits - b.action_splits;
  el("delta").textContent = change === 0 ? "No change" : Math.abs(change) + (change > 0 ? " fewer" : " more");
  el("cutoffs").textContent = `Fewer splits on ${r.fewer_disagreements} dates, more on ${r.more_disagreements} and the same on ${r.unchanged}.`;
  barPlot("pairplot", [a,b].map((x,i) => [
    i ? "Guided" : "Original", x.action_splits,
    `${x.action_splits} / ${x.seed_pairs} · ${(100*x.action_splits/x.seed_pairs).toFixed(1)}%`, i
  ]), a.seed_pairs);
  el("labels").replaceChildren();
  const counts = [
    ["All ten agree", x => x.unanimous_windows + " / 9"],
    ["Ask for more data", x => x.labels.collect_more_data || 0],
    ["Continue observing", x => x.labels.continue_observing || 0],
    ["Continue", x => x.labels.continue || 0]
  ];
  for (const [name, collect] of counts) {
    const row = read(el("labels"), "tr", "");
    read(row, "th", name).scope = "row";
    for (const result of [a,b]) read(row, "td", collect(result));
  }
  el("mix").textContent = `The last three rows count all ${a.runs} runs per method. A repeated request for data counts as agreement.`;
}

function future(data) {
  const subset = data.observed[el("source").value];
  const m = subset[el("target").value];
  const labels = {flat:"Flat trend",prior_ols:"Fitted line",bootstrap:"Original",guided:"Guided"};
  const rows = Object.entries(labels).map(([k,v]) => [v, m.mae[k], round(m.mae[k]), k === "guided"]);
  barPlot("mae", rows, Math.max(...rows.map(r=>r[1])));
  el("count").textContent = `${m.people} ${m.people===1?"person":"people"} · ${m.windows} of ${subset.eligible} windows scored`;
  el("gain").textContent = `Guidance ${m.bootstrap_minus_guided>0?"reduced":"increased"} error by ${round(Math.abs(m.bootstrap_minus_guided))} kg per week.`;
  el("interval").textContent = m.interval
    ? `Paired 95% interval for the gain runs from ${round(m.interval[0])} to ${round(m.interval[1])} kg per week. ${m.interval[0] <= 0 && m.interval[1] >= 0 ? "It includes zero. " : ""}${m.improved} of ${m.people} people had a smaller error.`
    : "One diary supplies every window here. No between-person interval is available.";
}

async function init() {
  try {
    const response = await fetch("guided.json");
    if (!response.ok) throw new Error("Unavailable");
    const data = await response.json();
    for (const n of ["4000","16000"]) {
      for (const name of arms) {
        const a = data.repeatability[n][name];
        if (a.seed_pairs !== 405 || a.runs !== 90 || Object.values(a.labels).reduce((x,y)=>x+y,0)!==90 ||
            Object.keys(a.labels).some(k=>!["collect_more_data","continue","continue_observing"].includes(k))) {
          throw new Error("Different panel");
        }
      }
    }
    for (const source of ["s1","pmdata","diary"]) {
      for (const key of ["future_ols","future_theil_sen"]) {
        const x = data.observed[source][key];
        if (!["flat","prior_ols",...arms].every(k=>Number.isFinite(x.mae[k])) ||
            (x.interval && !(x.interval.length===2 && x.interval.every(Number.isFinite) && x.interval[0]<=x.interval[1]))) throw new Error("Different sample");
      }
    }
    compare(data);
    future(data);
    const {bootstrap:a,guided:b} = data.known_truth;
    el("truth").textContent = `In ${a.cases.length} synthetic cases, rate error averaged ${round(a.mae)} kg per week for the original and ${round(b.mae)} for the guided sampler. Their intervals covered the assigned rate in ${a.covered} and ${b.covered} cases respectively. The simulations use one seed per case.`;
    el("budget").onchange = () => compare(data);
    for (const id of ["source","target"]) el(id).onchange = () => future(data);
    el("notice").hidden = true;
    el("study").hidden = el("future").hidden = false;
  } catch {
    el("notice").textContent = "The paired results could not be loaded. Open the methods link below for the full tables.";
  }
}
init();
