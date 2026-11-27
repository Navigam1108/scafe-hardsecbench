"use strict";

const reviewLabels = {
  original: "Original RTL",
  spec: "Specification only",
  cone: "Cone evidence",
  scafe: "SCOAP-ranked evidence",
};
let selectedReviewTask;
let selectedReviewModel;
let selectedReviewResult;
let ranking = "scafe";
let reviewError = "";

function reviewComparison(result) {
  const rows = result.summary.map(row => `<tr>
    <td><strong>${escape(row.label)}</strong></td>
    <td class="table-number">${row.functional}/${row.tasks}</td>
    <td class="table-number">${row.security}/${row.tasks}</td>
    <td class="table-number"><strong>${row.both}/${row.tasks}</strong></td>
    <td class="table-number">${row.security_checks}/${row.total_security_checks}</td></tr>`
  ).join("");
  return `<section class="panel records review-comparison">
    ${panelHeader("Repair comparison", `${escape(state.review_models[result.model]?.label || state.models[result.model] || result.model)} · Same starting RTL, prompts and tests across model runs.`)}
    ${result.provider === "nvidia"
      ? `<p class="section-description">NVIDIA NIM · Up to ${result.sampling.max_tokens.toLocaleString()} generated tokens</p>`
      : ""}
    <div class="table-scroll"><table>
      <thead><tr><th>Condition</th><th>Functional tasks</th><th>Security tasks</th><th>Both</th><th>Security checks</th></tr></thead>
      <tbody>${rows}</tbody></table>
    </div>
  </section>`;
}

function reviewEvidence(check) {
  const stateText = check.kind === "dependency"
    ? check.supported ? "Path found" : "Missing path"
    : check.supported ? "Matches policy" : "Default mismatch";
  const content = check.kind === "dependency"
    ? `<code>${escape(check.source)}</code> → <code>${escape(check.target)}</code>`
    : `<code>${escape(check.name)}</code><span>Observed ${escape(check.observed ?? "unknown")} · Required ${escape(check.expected)}</span>`;
  return `<li><div>${content}</div><span class="tag ${check.supported ? "pass" : "fail"}">${stateText}</span></li>`;
}

function reviewCase(result) {
  const task = result.cases.find(item => item.task_id === selectedReviewTask) || result.cases[0];
  selectedReviewTask = task.task_id;
  const tabs = result.cases.map(item => `<button class="button case-button" type="button"
    data-review-task="${escape(item.task_id)}" aria-pressed="${item.task_id === task.task_id}">${escape(item.title)}</button>`).join("");
  const evidence = task.evidence;
  const tableRows = Object.entries(task.variants).map(([id, score]) => `<tr>
    <td><button type="button" class="row-button" data-review-variant="${id}">${reviewLabels[id]}</button></td>
    <td class="table-number">${score.functional.passed}/${score.functional.total}</td>
    <td class="table-number">${score.security.passed}/${score.security.total}</td>
    <td>${badge(score.all_passed)}</td></tr>`).join("");
  const signals = (ranking === "scafe" ? evidence.ranked_signals : evidence.cone_signals).map(item => `<tr>
    <td><code>${escape(item.name)}${item.width > 1 ? `[${item.bit}]` : ""}</code></td>
    <td>${item.cc0}</td><td>${item.cc1}</td><td>${item.co}</td>
    <td>${item.distance}</td>${ranking === "scafe" ? `<td>${item.score.toFixed(2)}</td>` : ""}
  </tr>`).join("");
  return `<section class="panel review-workbench">
    ${panelHeader("Inspect a design", "Explore the original structure and compare each repair with the same Icarus testbenches.")}
    <div class="case-tabs" aria-label="Benchmark designs">${tabs}</div>
    <div class="review-grid">
      <section class="review-pane">
        <h3>Simulation results</h3>
        <p class="section-description">Open a condition for per-check outcomes and RTL.</p>
        <div class="table-scroll"><table>
          <thead><tr><th>Condition</th><th>Functional</th><th>Security</th><th>Both</th></tr></thead>
          <tbody>${tableRows}</tbody>
        </table></div>
      </section>
      <section class="review-pane">
        <h3>Structural evidence</h3>
        <p class="section-description">${evidence.cells} mapped cells · ${evidence.registers} register cells · Original RTL</p>
        <ul class="dependency-list">${evidence.checks.map(reviewEvidence).join("")}</ul>
        <fieldset class="rank-toggle"><legend>Signal ranking</legend>
          <button class="button" type="button" data-review-rank="cone" aria-pressed="${ranking === "cone"}">By cone distance</button>
          <button class="button" type="button" data-review-rank="scafe" aria-pressed="${ranking === "scafe"}">By SCOAP score</button>
        </fieldset>
        <div class="table-scroll"><table>
          <thead><tr><th>Signal</th><th title="Controllability to logic 0">CC0</th><th title="Controllability to logic 1">CC1</th>
            <th title="Observability">CO</th><th title="Distance to a review output">Distance</th>${ranking === "scafe" ? "<th>Score</th>" : ""}</tr></thead>
          <tbody>${signals}</tbody>
        </table></div>
      </section>
    </div>
  </section>`;
}

function renderReview() {
  const result = selectedReviewResult || state.review;
  const job = state.job;
  const busy = job?.status === "running";
  const models = state.review_models;
  selectedReviewModel ||= job?.kind === "review" ? job.model : result?.model;
  if (!models[selectedReviewModel]) selectedReviewModel = state.default_model;
  const selectedModel = models[selectedReviewModel];
  const modelOptions = Object.entries(models).map(([id, { label }]) =>
    `<option value="${escape(id)}" ${id === selectedReviewModel ? "selected" : ""}>${escape(label)}</option>`
  ).join("");
  const savedOptions = state.review_history.map(({ id, model }) =>
    `<option value="${escape(id)}" ${id === selectedReviewResult?.id ? "selected" : ""}>${escape(models[model]?.label || state.models[model] || model)} · ${escape(id)}</option>`
  ).join("");
  let feedback = "Four tasks · Three repair conditions · One attempt each";
  if (busy && job.kind === "review") feedback = `${job.completed}/${job.total} evaluated · ${job.message}`;
  else if (busy) feedback = "A HardSecBench evaluation is running.";
  else if (job?.kind === "review" && job.status === "failed") feedback = job.message;
  else if (job?.kind === "review" && job.status === "complete") feedback = job.message;
  if (!busy && !selectedModel.connected && selectedReviewModel !== state.default_model) {
    feedback = "Add NVIDIA_API_KEY to the project's .env, then run the comparison.";
  }
  if (reviewError) feedback = reviewError;
  const failed = reviewError || (job?.kind === "review" && job.status === "failed");
  return `<div class="hero review-hero">
      <div><p class="kicker">SCAFE × HardSecBench</p><h1>RTL Security Review</h1>
      <p>Does gate-level testability evidence help an LLM repair hardware security failures?</p></div>
      ${result ? `<a class="button" download="rtl-review-report.md" href="/api/review/${escape(result.id)}/report">Download report</a>` : ""}
    </div>
    <section class="panel review-flow" aria-label="Review workflow">
      <div><strong>Synthesize</strong><span>Yosys maps each original Verilog design to gates.</span></div>
      <div><strong>Rank signals</strong><span>SCOAP, clustering and outlier scores guide inspection.</span></div>
      <div><strong>Verify repairs</strong><span>Icarus grades function and security independently.</span></div>
    </section>
    <section class="review-run">
      <div><strong>Paired repair experiment</strong>
        <p class="${failed ? "form-error" : "section-description"}" role="status">${escape(feedback)}</p>
        ${busy && job.kind === "review" ? `<progress aria-label="Repair progress" value="${job.completed}" max="${job.total}"></progress>` : ""}
      </div>
      <div class="review-actions">
        <label class="suite-control" for="review-model">Repair model
          <select id="review-model" ${busy ? "disabled" : ""}>${modelOptions}</select>
        </label>
        <button type="button" class="button primary" data-review-start ${busy ? "disabled" : ""}>
          ${busy ? "Evaluation running" : selectedReviewModel === state.default_model && !selectedModel.connected ? "Connect Groq" : "Run comparison"}
        </button>
      </div>
    </section>
    ${savedOptions ? `<label class="suite-control review-history" for="review-history">Saved comparison
      <select id="review-history"><option value="">Latest result</option>${savedOptions}</select>
    </label>` : ""}
    ${result ? reviewComparison(result) + reviewCase(result) :
      '<section class="panel"><h2>Repair comparison</h2><p class="section-description">Completed repairs and per-task evidence appear here.</p></section>'}
    <footer class="review-footer"><a href="https://doi.org/10.1109/VDAT72243.2026.11704646" target="_blank" rel="noopener noreferrer">SCAFE paper</a>
      <a href="https://ijcai.org/proceedings/2026/57" target="_blank" rel="noopener noreferrer">HardSecBench paper</a></footer>`;
}

async function changeReviewSelection(control) {
  reviewError = "";
  if (control.id === "review-model") {
    selectedReviewModel = control.value;
  } else {
    try {
      selectedReviewResult = control.value
        ? await request(`/api/review/${encodeURIComponent(control.value)}`) : undefined;
    } catch (error) {
      reviewError = error.message;
    }
  }
  render();
  document.getElementById(control.id)?.focus();
}

async function handleReviewAction(button) {
  if (button.hasAttribute("data-review-start")) {
    if (selectedReviewModel === state.default_model && !state.review_models[selectedReviewModel].connected) {
      return showConnect();
    }
    reviewError = "";
    button.disabled = true;
    try {
      state.job = await request("/api/review", { model: selectedReviewModel });
      selectedReviewResult = undefined;
      await refresh();
    } catch (error) {
      reviewError = error.message;
      render();
    }
  } else if (button.dataset.reviewTask) {
    selectedReviewTask = button.dataset.reviewTask;
    render();
    app.querySelector(`[data-review-task="${selectedReviewTask}"]`).focus();
  } else if (button.dataset.reviewRank) {
    ranking = button.dataset.reviewRank;
    render();
    app.querySelector(`[data-review-rank="${ranking}"]`).focus();
  } else if (button.dataset.reviewVariant) {
    const arm = button.dataset.reviewVariant;
    const result = selectedReviewResult || state.review;
    const task = result.cases.find(item => item.task_id === selectedReviewTask);
    showDetail(task.title, reviewLabels[arm], '<p class="loading">Loading simulation evidence…</p>');
    try {
      const { checks: records, source } = await request(`/api/review/${result.id}/${selectedReviewTask}/${arm}`);
      const outcomes = records.map(check => `<details><summary>
        <span class="tag ${escape(check.status.replaceAll("_", "-"))}">${checks[check.status] || escape(check.status)}</span>
        ${escape(check.group)} · ${escape(check.test)}</summary>
        <pre>${escape(check.log || "No simulator output.")}</pre></details>`
      ).join("");
      detailBody.innerHTML = `<div class="detail-layout">${outcomes}
        <details><summary>Verilog source</summary><pre>${escape(source || "No complete Verilog module was recorded.")}</pre></details>
      </div>`;
    } catch (error) {
      detailBody.textContent = error.message;
    }
  }
}
