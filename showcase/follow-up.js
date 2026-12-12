(() => {
  const panel = document.querySelector("#follow-up");
  function comparison(data, selection) {
    const { collection, weightby } = selection;
    const r = data.periods.find((x) => x.period === collection);
    const scores = r.scores[weightby === "Person" ? "person" : "window"];
    const delta = scores.persistence_mae_kg - scores.online_mix_mae_kg;
    return {
      unit: "Mean absolute error, kilograms · lower is better",
      rows: [
        ["Last reading", scores.persistence_mae_kg],
        ["Particle forecast", scores.particle_mae_kg],
        ["Fixed half mix", scores.equal_mix_mae_kg],
        ["Online mix", scores.online_mix_mae_kg],
      ],
      digits: 3,
      context: `${r.predictions} predictions from ${r.eligible_people} eligible people. Six contributor IDs occur in both source files; each period starts with a fresh history.`,
      conclusion: `With each ${weightby.toLowerCase()} weighted equally, the online mix has ${Math.abs(delta).toFixed(3)} kg ${delta >= 0 ? "less" : "more"} error than the last reading.`,
    };
  }
  function render(data) {
    const fields = [...panel.querySelectorAll("select")];
    const selection = Object.fromEntries(
      fields.map((s) => [s.dataset.control, s.value]),
    );
    const view = comparison(data, selection);
    panel.querySelector(".case-unit").textContent = view.unit;
    panel.querySelector(".case-result").textContent = view.conclusion;
    panel.querySelector(".case-method").textContent = view.context;
    const scale = Math.max(...view.rows.map(([, x]) => x), 0.001);
    const bars = panel.querySelector(".case-bars");
    bars.replaceChildren(
      ...view.rows.map(([label, value]) => {
        const row = document.createElement("div");
        row.className = "case-row";
        const name = document.createElement("span");
        name.textContent = label;
        const track = document.createElement("span");
        track.className = "case-track";
        track.style.width = (value / scale) * 100 + "%";
        track.setAttribute("aria-hidden", "true");
        const number = document.createElement("b");
        number.textContent = value.toLocaleString("en-US", {
          minimumFractionDigits: view.digits,
          maximumFractionDigits: view.digits,
        });
        row.append(name, track, number);
        return row;
      }),
    );
  }
  fetch("periods.json")
    .then((response) => {
      if (!response.ok) throw Error("Comparison unavailable");
      return response.json();
    })
    .then((data) => {
      render(data);
      panel.addEventListener("change", () => render(data));
    })
    .catch(() => {
      panel.querySelector(".case-unit").textContent =
        "Open the source results to read this comparison.";
    });
})();
