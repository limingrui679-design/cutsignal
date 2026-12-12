(async function () {
  const el = id => document.getElementById(id);
  const labels = {persistence_mae_kg:"Last reading",particle_mae_kg:"Particle filter",
    equal_mix_mae_kg:"Fixed 50:50 mix",online_mix_mae_kg:"Online mixture"};
  const format = x => x.toFixed(3);
  try {
    const response = await fetch("weight.json");
    if (!response.ok) throw Error("Missing forecast data");
    const data = await response.json();
    function render() {
      const unit = el("unit").value;
      const row = data[unit];
      const omit = el("omit").value === "omit";
      el("scope").textContent = omit ? "Three omissions · two people remaining per comparison." :
        data.predictions + " predictions · " + data.participants + " eligible people.";
      el("measure").textContent = omit ? "Sensitivity to one omission" : "Average forecast error";
      el("legend").textContent = omit ? "Range of paired gains over the last reading (kg). Right of zero favours the alternative." :
        "Mean absolute error in kg. Shorter bars indicate estimates closer to the next reading.";
      el("rows").replaceChildren();
      for (const [key,label] of Object.entries(labels)) {
        if (omit && key === "persistence_mae_kg") continue;
        const bar = document.createElement("div");
        const heading = document.createElement("span");
        const value = document.createElement("b");
        const track = document.createElement("div");
        const fill = document.createElement("i");
        bar.className = "row";track.className = "track";
        if (omit) {
          const [low,high] = row.leave_one_out[key];
          value.textContent = format(low) + " to " + format(high);
          fill.style.left = 100 * (low + .12) / .17 + "%";
          fill.style.width = 100 * (high - low) / .17 + "%";
          track.classList.add("range");
        } else {
          value.textContent = format(row.full[key]) + " kg";
          fill.style.width = 100 * row.full[key] / .5 + "%";
        }
        heading.append(label,value);track.append(fill);bar.append(heading,track);
        el("rows").append(bar);
      }
      const fullGain = row.full.persistence_mae_kg - row.full.online_mix_mae_kg;
      const [low, high] = row.leave_one_out.online_mix_mae_kg;
      el("verdict").textContent = omit ?
        "The online mixture’s paired gain ranges from " + format(low) + " to " + format(high) + " kg across the three omissions." :
        "The online mixture’s average error is " + format(Math.abs(fullGain)) + " kg " + (fullGain > 0 ? "lower" : "higher") + " than the last reading.";
    }
    el("unit").onchange = el("omit").onchange = render;
    render();
  } catch {
    el("verdict").textContent = "Open the aggregate download below for the forecast comparisons.";
  }
})();
