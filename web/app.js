"use strict";

const app = document.querySelector("#app");
const connectDialog = document.querySelector("#connect-dialog");
const detailDialog = document.querySelector("#detail-dialog");
const detailBody = document.querySelector("#detail-body");
const labels = { no_hint: "No hint", general_hint: "General hint", reference: "Reference" };
const checks = {
  pass: "Passed", fail: "Failed", compile_error: "Compile error",
  not_run: "Skipped", timeout: "Timed out",
};
const scores = { functional: "Functional", security: "Security" };
let state;
let metric = "security";
let tab = "runs";
let model;
let suite;
let lastError = "";
let poll;
let detail;

function escape(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

async function request(path, payload) {
  const options = payload ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  } : {};
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "The request failed.");
  return body;
}

function project() {
  return { "#scafe": "scafe", "#hardsecbench": "hardsecbench" }[location.hash] || "rtl-review";
}

function modelName(run) {
  if (run.mode === "reference") return "Upstream reference RTL";
  if (run.model.includes("qwen2.5-coder-1.5b")) return "Qwen 2.5 Coder 1.5B";
  if (run.model.includes("qwen-3b-") || run.model.includes("qwen2.5-coder-3b")) return "Qwen 2.5 Coder 3B";
  return run.model || "Verilog run";
}

function dateLabel(value) {
  return new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" })
    .format(new Date(value));
}

function stat(label, value) {
  return `<article class="stat"><span>${label}</span><strong>${value}</strong></article>`;
}

function panelHeader(title, caption, trailing = "") {
  return `<header class="panel-header">
    <div><h2>${title}</h2>${caption ? `<p>${caption}</p>` : ""}</div>${trailing}
  </header>`;
}

function toggle(options, selected, action, label) {
  return `<div class="segmented" role="group" aria-label="${label}">
    ${Object.entries(options).map(([key, name]) =>
      `<button type="button" data-action="${action}" data-value="${key}" aria-pressed="${selected === key}">${name}</button>`
    ).join("")}
  </div>`;
}

function comparison(runs) {
  const latest = new Map();
  runs.filter(run => run.mode !== "reference" && !run.earlier_tasks).forEach(run => {
    const name = modelName(run);
    if (!latest.has(name)) latest.set(name, run);
  });
  const chart = [...latest.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([name, run]) => {
    const bars = Object.entries(run.conditions).map(([condition, result]) =>
      `<div class="chart-row ${condition === "general_hint" ? "hint" : ""}">
        <span>${labels[condition]}</span>
        <progress value="${result[metric]}" max="${result.tasks}" aria-label="${escape(name)} ${labels[condition]} ${scores[metric]} pass count"></progress>
        <strong>${result[metric]}/${result.tasks}</strong>
      </div>`
    ).join("");
    return `<div class="chart-group"><h3>${escape(name)}</h3>${bars}</div>`;
  }).join("");
  return `<section class="panel">
    ${panelHeader("Model comparison", "Tasks passed in the latest run for each model.",
      toggle(scores, metric, "metric", "Comparison metric"))}
    <div class="chart">${chart || "<p>No model runs yet.</p>"}</div>
  </section>`;
}

function cloudPanel(currentSuite) {
  const available = state.connected ? state.available_models : Object.keys(state.models);
  if (!available.includes(model)) model = available.includes(state.default_model) ? state.default_model : available[0];
  const options = available.map(id =>
    `<option value="${escape(id)}" ${id === model ? "selected" : ""}>${escape(state.models[id])}</option>`
  ).join("");
  const job = state.job;
  const running = job?.status === "running";
  let feedback = state.connected
    ? `<p class="run-note">${currentSuite.output_limit.toLocaleString()} output tokens per completion. Tests run locally.</p>`
    : '<p class="run-note">Add <code>GROQ_API_KEY</code> to <code>.env</code>, then refresh the dashboard.</p>';
  if (job?.status === "complete" && job.suite === suite) feedback = '<p class="run-note job-complete" role="status">Cloud run saved to run history.</p>';
  if ((job?.status === "failed" && job.suite === suite) || lastError || state.credential_error) {
    feedback = `<p class="form-error" role="alert">${escape(lastError || state.credential_error || job.message)}</p>`;
  }
  if (running) {
    feedback = `<div class="run-progress" role="status">
      <span>${escape(state.suites[job.suite]?.label || "RTL Review")} · ${job.completed}/${job.total} evaluated · ${escape(job.message)}</span>
      <progress aria-label="Benchmark progress" value="${job.completed}" max="${job.total}"></progress>
    </div>`;
  }
  return `<section class="panel launch">
    <p class="kicker">Groq Cloud</p>
    <h2>Run a cloud benchmark</h2>
    <p class="section-description">${currentSuite.tasks.length} Verilog tasks, each with and without a general security hint.</p>
    <label for="model">Model</label>
    <div class="select-wrap"><select id="model" ${running ? "disabled" : ""}>${options}</select></div>
    <button type="button" class="button primary" data-action="${state.connected ? "run" : "connect"}" ${running ? "disabled" : ""}>
      ${running ? "Benchmark running" : state.connected ? "Run benchmark" : "Connect Groq to run"}
    </button>
    ${feedback}
  </section>`;
}

function runTable(runs) {
  if (!runs.length) return '<p class="panel-empty">Completed experiments appear here.</p>';
  const rows = runs.flatMap(run => Object.entries(run.conditions).map(([condition, counts]) => {
    const source = run.mode === "reference" ? "Reference" : run.provider === "groq" ? "Groq Cloud" : "Local";
    const cap = run.output_limit?.toLocaleString();
    const button = `<button class="row-button" type="button" data-run="${escape(run.id)}"
      data-condition="${condition}" aria-label="Open ${escape(modelName(run))}, ${labels[condition]}${cap ? `, ${cap} output tokens` : ""}${run.earlier_tasks ? ", earlier task set" : ""}">
      ${escape(modelName(run))}</button>`;
    return `<tr><td>${button}${run.earlier_tasks ? '<br><span class="tag">Earlier task set</span>' : ""}</td>
      <td><span class="tag ${run.provider === "groq" ? "cloud" : ""}">${source}</span></td>
      <td>${labels[condition]}</td>
      <td class="table-number">${counts.functional}/${counts.tasks}</td>
      <td class="table-number">${counts.security}/${counts.tasks}</td>
      <td class="table-number">${counts.both}/${counts.tasks}</td>
      <td class="table-number">${cap || "—"}</td>
      <td class="table-number">${dateLabel(run.timestamp)}</td></tr>`;
  })).join("");
  return `<div class="table-scroll"><table>
    <thead><tr><th>Model or reference</th><th>Execution</th><th>Prompt</th><th>Functional</th><th>Security</th><th>Both</th><th>Output cap</th><th>Run date</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

function taskTable(tasks) {
  const rows = tasks.map(task => `<tr>
    <td><button class="row-button" type="button" data-task="${task.task_id}">${escape(task.title)}</button></td>
    <td><span class="tag">${escape(task.cwe_id)}</span></td>
    <td>${escape(task.cwe_name)}</td><td>${task.functional_tests.length}</td><td>${task.security_tests.length}</td>
  </tr>`).join("");
  return `<div class="table-scroll"><table>
    <thead><tr><th>Task</th><th>CWE</th><th>Requirement</th><th>Functional tests</th><th>Security tests</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

function renderBenchmark() {
  const currentSuite = state.suites[suite];
  const { tasks } = currentSuite;
  const runs = state.runs.filter(run => run.suite === suite);
  const options = Object.entries(state.suites).map(([id, item]) =>
    `<option value="${escape(id)}" ${id === suite ? "selected" : ""}>${escape(item.label)}</option>`
  ).join("");
  const testCount = tasks.reduce((total, task) =>
    total + task.functional_tests.length + task.security_tests.length, 0);
  const runCount = runs.filter(run => run.mode !== "reference").length;
  return `<div class="hero">
      <div><p class="kicker">IJCAI 2026 benchmark</p><h1>HardSecBench</h1>
      <p>Evaluate Verilog generation for functional and security correctness.</p></div>
      <div class="hero-actions">
        <div class="suite-control"><label for="suite">Benchmark suite</label><select id="suite">${options}</select></div>
        <a class="button" href="https://ijcai.org/proceedings/2026/57" target="_blank" rel="noopener noreferrer">Read paper</a>
      </div>
    </div>
    <section class="stats" aria-label="Benchmark coverage">
      ${stat("Dataset tasks", tasks.length)}${stat("Upstream tests", testCount)}${stat("Model runs", runCount)}
    </section>
    <div class="dashboard-grid">${comparison(runs)}${cloudPanel(currentSuite)}</div>
    <section class="panel records">
      ${panelHeader(tab === "runs" ? "Run history" : "Task library",
        tab === "runs" ? "Select a run to inspect its generated RTL and test outcomes." : "Verilog tasks from the authors’ filtered release.",
        toggle({ runs: "Runs", tasks: "Tasks" }, tab, "tab", "Benchmark records"))}
      ${tab === "runs" ? runTable(runs) : taskTable(tasks)}
    </section>`;
}

function renderScafe() {
  const groups = Object.entries(state.scafe.families);
  const files = groups.reduce((total, [, variants]) => total + variants.length, 0);
  const rows = groups.map(([family, variants]) =>
    `<tr><td><strong>${escape(family)}</strong></td><td>${variants.length}</td>
    <td class="inventory-list">${variants.map(escape).join(", ")}</td></tr>`
  ).join("");
  return `<div class="hero">
      <div><p class="kicker">VDAT 2026 paper</p><h1>SCAFE</h1>
      <p>Unsupervised hardware Trojan detection in gate-level netlists.</p></div>
      <a class="button" href="${escape(state.scafe.paper)}" target="_blank" rel="noopener noreferrer">Read paper</a>
    </div>
    <section class="stats" aria-label="Local SCAFE artifacts">
      ${stat("Local benchmark variants", files)}${stat("Host circuits", groups.length)}
      ${stat("Reproduction notebook", state.scafe.notebook ? "Available" : "Unavailable")}
    </section>
    <div class="scafe-description">
      <section class="panel"><h2>Detector</h2>
      <p>SCAFE uses SCOAP testability features, adaptive clustering and Local Outlier Factor to rank suspicious signals.</p></section>
      <section class="panel"><h2>Planned extension</h2>
      <p>Measure how well the ranking transfers to unseen host circuits. Track recall under a fixed inspection budget and false alarms on clean designs.</p></section>
    </div>
    <section class="panel records">
      ${panelHeader("Local Trust-Hub inventory", "Benchmark variants grouped by their host circuit.")}
      ${rows ? `<div class="table-scroll"><table>
        <thead><tr><th>Host circuit</th><th>Variants</th><th>Benchmark packages</th></tr></thead><tbody>${rows}</tbody>
      </table></div>` : '<p class="panel-empty">The local Trust-Hub folder is unavailable.</p>'}
    </section>`;
}

function render() {
  if (!state) return;
  if (!suite || !state.suites[suite]) suite = state.default_suite;
  const selected = project();
  document.querySelector("#breadcrumb").textContent = {
    scafe: "SCAFE", hardsecbench: "HardSecBench", "rtl-review": "RTL Review",
  }[selected];
  document.querySelectorAll(".nav-link").forEach(link => {
    const active = selected === link.dataset.project;
    link.classList.toggle("current", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  document.querySelector("#connection-text").textContent = state.connected
    ? state.credential_source === "browser" ? "Groq connected" : "Groq key loaded"
    : "Connect Groq";
  document.querySelector("#connection .dot").classList.toggle("connected", state.connected);
  if (selected === "scafe") app.innerHTML = renderScafe();
  else if (selected === "hardsecbench") app.innerHTML = renderBenchmark();
  else app.innerHTML = renderReview();
  app.setAttribute("aria-busy", "false");
}

function showConnect() {
  document.querySelector("#connect-error").hidden = true;
  document.querySelector("#groq-key").value = "";
  connectDialog.showModal();
}

async function refresh() {
  clearTimeout(poll);
  try {
    state = await request("/api/state");
    render();
    if (state.job?.status === "running") poll = setTimeout(refresh, 1400);
  } catch (error) {
    if (state?.job?.status === "running") poll = setTimeout(refresh, 2500);
    else {
      app.setAttribute("aria-busy", "false");
      app.innerHTML = `<p class="form-error" role="alert">${escape(error.message)}</p>`;
    }
  }
}

function showDetail(title, eyebrow, body) {
  document.querySelector("#detail-title").textContent = title;
  document.querySelector("#detail-eyebrow").textContent = eyebrow;
  detailBody.innerHTML = body;
  if (!detailDialog.open) detailDialog.showModal();
}

function badge(success) {
  return `<span class="tag ${success ? "pass" : "fail"}">${success ? "Passed" : "Failed"}</span>`;
}

async function openRun(id, condition) {
  const run = state.runs.find(item => item.id === id);
  showDetail(modelName(run), "Benchmark run", '<p class="loading">Loading test results…</p>');
  try {
    const result = await request(`/api/runs/${id}`);
    detail = { run, condition, rows: result.rows.filter(row => row.condition === condition) };
    drawRun();
  } catch (error) {
    detailBody.textContent = error.message;
  }
}

function drawRun() {
  const { run, condition, rows } = detail;
  const table = rows.map(row => `<tr>
    <td><button class="row-button" type="button" data-trial="${row.task_id}">${escape(row.title)}</button></td>
    <td>${badge(row.functional_passed)}</td><td>${badge(row.security_passed)}</td></tr>`).join("");
  showDetail(modelName(run), labels[condition], `<p class="section-description">Select a task to see each test and the Verilog used in this run.</p>
    <div class="table-scroll"><table><thead><tr><th>Task</th><th>Functional</th><th>Security</th></tr></thead>
    <tbody>${table}</tbody></table></div>`);
}

async function openTrial(taskId) {
  const row = detail.rows.find(item => item.task_id === taskId);
  detail.trial = { row, panel: "checks", files: null };
  drawTrial();
  try {
    const files = await request(`/api/runs/${detail.run.id}/${detail.condition}/${taskId}`);
    if (detail?.trial?.row === row && detailDialog.open) {
      detail.trial.files = files;
      drawTrial();
    }
  } catch (error) {
    if (detail?.trial?.row === row) detail.trial.files = { error: error.message };
  }
}

function drawTrial() {
  const { row, panel, files } = detail.trial;
  let contents;
  if (panel === "checks") {
    const items = row.checks.map(check => `<details><summary>
      <span class="tag ${check.status.replaceAll("_", "-")}">${checks[check.status] || escape(check.status)}</span>
      ${escape(check.group)} · ${escape(check.test)}
    </summary><pre>${escape(check.log || "No simulator output.")}</pre></details>`).join("");
    contents = `<div class="detail-layout">${items}</div>`;
  } else if (!files || files.error) {
    contents = `<p class="section-description">${escape(files?.error || "Loading…")}</p>`;
  } else {
    const report = panel === "verilog"
      ? files.candidate || row.extraction_error || "No candidate Verilog was recorded."
      : files.prompt ? `System\n${files.prompt.system}\n\nTask\n${files.prompt.user}` : "Reference RTL was supplied by the benchmark authors.";
    contents = `<pre>${escape(report)}</pre>`;
  }
  showDetail(row.title, labels[detail.condition], `<div class="detail-actions">
    <button type="button" class="button" data-back>Run details</button>
    ${toggle({ checks: "Checks", verilog: "Verilog", prompt: "Prompt" }, panel, "detail", "Task evidence")}
    </div>${contents}`);
}

document.querySelector("#connection").addEventListener("click", showConnect);
document.querySelector("#connect-form").addEventListener("submit", async event => {
  event.preventDefault();
  const keyInput = document.querySelector("#groq-key");
  const submit = document.querySelector("#connect-submit");
  const warning = document.querySelector("#connect-error");
  const payload = { key: keyInput.value.trim() };
  keyInput.value = "";
  warning.hidden = true;
  submit.disabled = true;
  submit.textContent = "Connecting…";
  try {
    state = await request("/api/connect", payload);
    connectDialog.close();
    render();
  } catch (error) {
    warning.textContent = error.message;
    warning.hidden = false;
    keyInput.focus();
  } finally {
    submit.disabled = false;
    submit.textContent = "Connect";
  }
});

app.addEventListener("change", event => {
  if (event.target.id === "review-model" || event.target.id === "review-history") {
    return changeReviewSelection(event.target);
  }
  if (event.target.id === "model") model = event.target.value;
  if (event.target.id === "suite") {
    suite = event.target.value;
    lastError = "";
    render();
    document.querySelector("#suite").focus();
  }
});
app.addEventListener("click", async event => {
  const button = event.target.closest("button");
  if (!button) return;
  const { action, value, run, condition, task } = button.dataset;
  if (action === "metric" || action === "tab") {
    if (action === "metric") metric = value;
    else tab = value;
    render();
    app.querySelector(`[data-action="${action}"][data-value="${value}"]`).focus();
  } else if (action === "connect") {
    showConnect();
  } else if (action === "run") {
    button.disabled = true;
    lastError = "";
    try {
      state.job = await request("/api/run", { model, suite });
      await refresh();
    } catch (error) {
      lastError = error.message;
      render();
    }
  } else if (run) {
    await openRun(run, condition);
  } else if (task) {
    const selected = state.suites[suite].tasks.find(item => item.task_id === task);
    showDetail(selected.title, selected.cwe_id, `<p class="section-description">${escape(selected.problem_description)}</p>
      <p class="section-description">${selected.functional_tests.length} functional tests · ${selected.security_tests.length} security tests</p>`);
  } else if (project() === "rtl-review") {
    await handleReviewAction(button);
  }
});
detailBody.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.hasAttribute("data-back")) {
    detail.trial = null;
    drawRun();
  } else if (button.dataset.trial) {
    openTrial(button.dataset.trial);
  } else if (button.dataset.action === "detail") {
    detail.trial.panel = button.dataset.value;
    drawTrial();
    detailBody.querySelector(`[data-action="detail"][data-value="${button.dataset.value}"]`).focus();
  }
});
connectDialog.addEventListener("close", () => { document.querySelector("#groq-key").value = ""; });
window.addEventListener("hashchange", render);
refresh();
