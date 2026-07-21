const form = document.getElementById("compareForm");
const inputA = document.getElementById("companyAInput");
const inputB = document.getElementById("companyBInput");
const compareBtn = document.getElementById("compareBtn");
const statusEl = document.getElementById("status");
const comparisonEl = document.getElementById("comparison");

// Prefill company A if arriving from a "Compare with..." link, e.g. /compare?a=Sobha
const params = new URLSearchParams(window.location.search);
if (params.get("a")) {
  inputA.value = params.get("a");
  inputB.focus();
}

document.querySelectorAll(".chip").forEach(chip => {
  chip.addEventListener("click", () => {
    inputA.value = chip.dataset.a;
    inputB.value = chip.dataset.b;
    form.requestSubmit();
  });
});

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const companyA = inputA.value.trim();
  const companyB = inputB.value.trim();
  if (!companyA || !companyB) return;

  comparisonEl.classList.add("hidden");
  comparisonEl.innerHTML = "";
  statusEl.classList.remove("hidden", "error");
  statusEl.innerHTML = `<span class="spinner"></span> Researching "${escapeHtml(companyA)}" and "${escapeHtml(companyB)}"... this can take 30-60s`;
  compareBtn.disabled = true;

  try {
    const res = await fetch("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ company_a: companyA, company_b: companyB }),
    });
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.error || "Something went wrong.");
    }

    statusEl.classList.add("hidden");
    renderComparison(data.company_a, data.company_b, data.comparison);
  } catch (err) {
    statusEl.classList.remove("hidden");
    statusEl.classList.add("error");
    statusEl.textContent = "⚠ " + err.message;
  } finally {
    compareBtn.disabled = false;
  }
});

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function listItems(arr) {
  if (!arr || !arr.length) return "<p class='field-value'>No data available.</p>";
  return `<ul class="clean">${arr.map(i => `<li>${escapeHtml(i)}</li>`).join("")}</ul>`;
}

function renderComparison(companyA, companyB, data) {
  data = data || {};
  const mp = data.market_position || {};
  const strengths = data.strengths || {};
  const weaknesses = data.weaknesses || {};
  const aiOpps = data.ai_opportunities || {};
  const readiness = data.ai_readiness || {};

  const scoreA = safeScore(readiness[companyA]);
  const scoreB = safeScore(readiness[companyB]);

  comparisonEl.innerHTML = `
    <div class="section">
      <div class="vs-header">
        <span class="company-name company-a">${escapeHtml(companyA)}</span>
        <span class="vs-divider">VS</span>
        <span class="company-name company-b">${escapeHtml(companyB)}</span>
      </div>
    </div>

    <div class="section">
      <h2><span class="num">§01</span> Market Position</h2>
      <div class="two-col">
        <div class="col-block">
          <div class="col-title">${escapeHtml(companyA)}</div>
          <div class="field-value">${escapeHtml(mp[companyA] || "—")}</div>
        </div>
        <div class="col-block col-b">
          <div class="col-title">${escapeHtml(companyB)}</div>
          <div class="field-value">${escapeHtml(mp[companyB] || "—")}</div>
        </div>
      </div>
      ${mp.comparison_summary ? `<div class="subblock" style="margin-top:16px;"><div class="field-label">Head-to-Head Summary</div><div class="field-value">${escapeHtml(mp.comparison_summary)}</div></div>` : ""}
    </div>

    <div class="section accent-opportunity">
      <h2><span class="num">§02</span> Strengths</h2>
      <div class="two-col">
        <div class="col-block">
          <div class="col-title">${escapeHtml(companyA)}</div>
          ${listItems(strengths[companyA])}
        </div>
        <div class="col-block col-b">
          <div class="col-title">${escapeHtml(companyB)}</div>
          ${listItems(strengths[companyB])}
        </div>
      </div>
    </div>

    <div class="section accent-challenge">
      <h2><span class="num">§03</span> Weaknesses</h2>
      <div class="two-col">
        <div class="col-block">
          <div class="col-title">${escapeHtml(companyA)}</div>
          ${listItems(weaknesses[companyA])}
        </div>
        <div class="col-block col-b">
          <div class="col-title">${escapeHtml(companyB)}</div>
          ${listItems(weaknesses[companyB])}
        </div>
      </div>
    </div>

    <div class="section accent-opportunity">
      <h2><span class="num">§04</span> AI Opportunities</h2>
      <div class="two-col">
        <div class="col-block">
          <div class="col-title">${escapeHtml(companyA)}</div>
          ${listItems(aiOpps[companyA])}
        </div>
        <div class="col-block col-b">
          <div class="col-title">${escapeHtml(companyB)}</div>
          ${listItems(aiOpps[companyB])}
        </div>
      </div>
    </div>

    <div class="section">
      <h2><span class="num">§05</span> Which Company Is More AI-Ready?</h2>
      ${readiness.more_ai_ready ? `<div class="winner-badge">🏆 ${escapeHtml(readiness.more_ai_ready)}</div>` : ""}

      <div class="readiness-row">
        <div class="readiness-name">${escapeHtml(companyA)}</div>
        <div class="readiness-bar-track"><div class="readiness-bar-fill" style="width:${scoreA * 10}%"></div></div>
        <div class="readiness-score">${scoreA}/10</div>
      </div>
      ${readiness[companyA] && readiness[companyA].reasoning ? `<div class="readiness-reasoning">${escapeHtml(readiness[companyA].reasoning)}</div>` : ""}

      <div class="readiness-row" style="margin-top:16px;">
        <div class="readiness-name">${escapeHtml(companyB)}</div>
        <div class="readiness-bar-track"><div class="readiness-bar-fill" style="width:${scoreB * 10}%"></div></div>
        <div class="readiness-score">${scoreB}/10</div>
      </div>
      ${readiness[companyB] && readiness[companyB].reasoning ? `<div class="readiness-reasoning">${escapeHtml(readiness[companyB].reasoning)}</div>` : ""}

      ${readiness.why ? `<div class="field-value" style="margin-top:16px;">${escapeHtml(readiness.why)}</div>` : ""}
    </div>

    ${data.overall_verdict ? `
    <div class="section">
      <h2><span class="num">✓</span> Overall Verdict</h2>
      <div class="verdict-box">${escapeHtml(data.overall_verdict)}</div>
    </div>` : ""}

    <div class="actions">
      <button onclick="window.print()">🖨 Print / Save as PDF</button>
    </div>
  `;
  comparisonEl.classList.remove("hidden");
}

function safeScore(entry) {
  if (!entry || typeof entry.score_out_of_10 !== "number") return 0;
  return Math.max(0, Math.min(10, entry.score_out_of_10));
}
