let regions = [];

document.querySelectorAll('.tab-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    if (btn.dataset.tab === 'quality') loadQuality();
  });
});

function intensityColor(value, maxValue) {
  const frac = Math.max(0, Math.min(1, value / maxValue));
  const hue = 120 * (1 - frac); // 120=green at 0, 0=red at max
  return `hsl(${hue}, 70%, 45%)`;
}

function renderHeatmap(forecast, hours) {
  const byRegion = {};
  for (const f of forecast) {
    if (!byRegion[f.region_id]) byRegion[f.region_id] = { name: f.region_name, values: {} };
    byRegion[f.region_id].values[f.hour_offset] = f.intensity_g_per_kwh;
  }
  const maxValue = Math.max(...forecast.map((f) => f.intensity_g_per_kwh), 50);
  const el = document.getElementById('heatmap');
  const cols = Math.min(hours, 24);
  let html = `<div class="heat-grid" style="grid-template-columns: 140px repeat(${cols}, 1fr);">`;
  html += `<div class="heat-label">Region \\ Hour</div>`;
  for (let h = 0; h < cols; h++) html += `<div class="heat-label" style="justify-content:center">${h}</div>`;
  for (const rid of Object.keys(byRegion)) {
    const r = byRegion[rid];
    html += `<div class="heat-label">${r.name}</div>`;
    for (let h = 0; h < cols; h++) {
      const v = r.values[h];
      const color = v === undefined ? '#232d39' : intensityColor(v, maxValue);
      html += `<div class="heat-cell" style="background:${color}">${v === undefined ? '' : Math.round(v)}</div>`;
    }
  }
  html += '</div>';
  el.innerHTML = html;
}

function regionName(region_id) {
  const r = regions.find((x) => x.region_id === region_id);
  return r ? r.name : region_id;
}

function renderAssignments(tableId, result) {
  const tbody = document.querySelector(`#${tableId} tbody`);
  const rows = [...result.assignments].sort((a, b) => a.job_id.localeCompare(b.job_id, undefined, { numeric: true }));
  tbody.innerHTML = rows.map((a) => `
    <tr><td>${a.job_name}</td><td>${regionName(a.region_id)}</td><td>${a.start_hour}–${a.end_hour}</td><td>${a.carbon_kg.toFixed(3)}</td></tr>
  `).join('') + (result.unscheduled.length ? `<tr><td colspan="4" style="color:#e8613d">${result.unscheduled.length} job(s) could not be scheduled</td></tr>` : '');
}

async function runSchedule() {
  const payload = {
    n_jobs: parseInt(document.getElementById('nJobs').value, 10),
    hours: parseInt(document.getElementById('hoursInput').value, 10),
    seed: parseInt(document.getElementById('seedInput').value, 10),
    source: document.getElementById('sourceSelect').value,
  };
  const r = await fetch('/api/run', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  const data = await r.json();
  document.getElementById('sourceNote').textContent = `weather: ${data.weather_source}`;

  renderHeatmap(data.forecast, data.hours);
  renderAssignments('naiveTable', data.naive);
  renderAssignments('greedyTable', data.greedy);

  document.getElementById('summaryMetrics').innerHTML = `
    <div class="metric bad"><div class="v">${data.naive.total_carbon_kg}</div><div class="k">naive total kg CO₂</div></div>
    <div class="metric good"><div class="v">${data.greedy.total_carbon_kg}</div><div class="k">Gridwise total kg CO₂</div></div>
    <div class="metric good"><div class="v">${data.co2_saved_kg}</div><div class="k">kg CO₂ saved</div></div>
    <div class="metric good"><div class="v">${data.co2_saved_pct}%</div><div class="k">reduction</div></div>
  `;
}

async function loadQuality() {
  const data = await (await fetch('/api/sweep')).json();
  const og = data.optimality_gap;
  const sv = data.savings;
  const rows = og.cases.map((c) => `<tr><td>${c.case}</td><td>${c.greedy_kg}</td><td>${c.optimal_kg}</td><td>${c.gap_pct}%</td></tr>`).join('');
  document.getElementById('qualityOut').innerHTML = `
    <div class="metric-row">
      <div class="metric good"><div class="v">${og.mean_gap_pct}%</div><div class="k">mean gap to brute-force optimum (${og.n_cases} small cases)</div></div>
      <div class="metric good"><div class="v">${sv.co2_saved_pct}%</div><div class="k">mean CO₂ saved vs naive (${sv.n_runs} runs × ${sv.n_jobs_per_run} jobs)</div></div>
    </div>
    <h3 style="font-size:13px;color:#8a96a3">Optimality gap by case (small, brute-forceable job sets)</h3>
    <table><thead><tr><th>Case</th><th>Greedy (kg)</th><th>Optimal (kg)</th><th>Gap</th></tr></thead><tbody>${rows}</tbody></table>
    <p class="hint">Savings sweep: naive totaled ${sv.naive_total_kg} kg vs Gridwise's ${sv.greedy_total_kg} kg across ${sv.n_runs} runs — ${sv.co2_saved_kg} kg saved (${sv.co2_saved_pct}%). Unscheduled jobs: naive ${sv.naive_unscheduled_jobs}, Gridwise ${sv.greedy_unscheduled_jobs}.</p>
  `;
}

async function init() {
  const meta = await (await fetch('/api/meta')).json();
  regions = meta.regions;
  await runSchedule();
}

document.getElementById('btnRun').addEventListener('click', runSchedule);
init();
