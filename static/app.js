const form = document.getElementById("searchForm");
const input = document.getElementById("companyInput");
const submitBtn = document.getElementById("submitBtn");
const statusEl = document.getElementById("status");
const reportEl = document.getElementById("report");

document.querySelectorAll(".chip").forEach(chip => {
  chip.addEventListener("click", () => {
    input.value = chip.dataset.name;
    form.requestSubmit();
  });
});

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const companyName = input.value.trim();
  if (!companyName) return;

  reportEl.classList.add("hidden");
  reportEl.innerHTML = "";
  statusEl.classList.remove("hidden", "error");
  statusEl.innerHTML = `<span class="spinner"></span> Researching "${escapeHtml(companyName)}" and generating report... this can take 15-30s`;
  submitBtn.disabled = true;

  try {
    const res = await fetch("/api/research", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ company_name: companyName }),
    });
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.error || "Something went wrong.");
    }

    statusEl.classList.add("hidden");
    renderReport(companyName, data.report);
  } catch (err) {
    statusEl.classList.remove("hidden");
    statusEl.classList.add("error");
    statusEl.textContent = "⚠ " + err.message;
  } finally {
    submitBtn.disabled = false;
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

function renderReport(companyName, report) {
  const o = report.overview || {};
  const k = report.key_business_info || {};
  const challenges = report.challenges || [];
  const opportunities = report.ai_opportunities || [];
  const pitch = report.ceo_pitch || {};

  reportEl.innerHTML = `
    <div class="section">
      <h2><span class="num">§01</span> Company Overview — ${escapeHtml(companyName)}</h2>
      <div class="grid-2">
        <div class="subblock">
          <div class="field-label">What They Do</div>
          <div class="field-value">${escapeHtml(o.what_they_do || "—")}</div>
        </div>
        <div class="subblock">
          <div class="field-label">Industry</div>
          <div class="field-value">${escapeHtml(o.industry || "—")}</div>
        </div>
        <div class="subblock">
          <div class="field-label">Scale</div>
          <div class="field-value">${escapeHtml(o.scale || "—")}</div>
        </div>
        <div class="subblock">
          <div class="field-label">Geographic Presence</div>
          <div class="field-value">${escapeHtml(o.geographic_presence || "—")}</div>
        </div>
      </div>
    </div>

    <div class="section">
      <h2><span class="num">§02</span> Key Business Information</h2>
      <div class="subblock">
        <div class="field-label">Major Offerings</div>
        ${listItems(k.major_offerings)}
      </div>
      <div class="subblock">
        <div class="field-label">Recent Developments</div>
        ${listItems(k.recent_developments)}
      </div>
      <div class="subblock">
        <div class="field-label">Expansion Plans</div>
        ${listItems(k.expansion_plans)}
      </div>
      <div class="subblock">
        <div class="field-label">Important Public Information</div>
        ${listItems(k.important_public_info)}
      </div>
    </div>

    <div class="section accent-challenge">
      <h2><span class="num">§03</span> Potential Business Challenges</h2>
      ${challenges.map(c => `
        <div class="card-item">
          <div class="title"><span class="flag-icon">⚠</span> ${escapeHtml(c.challenge || "")}</div>
          <div class="why">${escapeHtml(c.reasoning || "")}</div>
        </div>
      `).join("") || "<p class='field-value'>No data available.</p>"}
    </div>

    <div class="section accent-opportunity">
      <h2><span class="num">§04</span> AI Opportunities</h2>
      ${opportunities.map(a => `
        <div class="card-item">
          <div class="tag">${escapeHtml(a.area || "")}</div>
          <div class="title">${escapeHtml(a.recommendation || "")}</div>
          <div class="why">${escapeHtml(a.why_it_fits_this_company || "")}</div>
        </div>
      `).join("") || "<p class='field-value'>No data available.</p>"}
    </div>

    <div class="section">
      <h2><span class="num">§05</span> Personalized Pitch</h2>
      <div class="pitch-box">
        <div class="subject">${escapeHtml(pitch.subject_line || "A partnership opportunity")}</div>
        <p><strong>Why We Reached Out:</strong> ${escapeHtml(pitch.why_we_reached_out || "")}</p>
        <p><strong>Opportunities We Identified:</strong> ${escapeHtml(pitch.opportunities_identified || "")}</p>
        <p><strong>Recommended AI Solutions:</strong> ${escapeHtml(pitch.recommended_solutions || "")}</p>
        <p>${escapeHtml(pitch.closing_call_to_action || "")}</p>
      </div>
    </div>

    <div class="actions">
      <button onclick="window.print()">🖨 Print / Save as PDF</button>
      <button onclick="goToCompare('${escapeJs(companyName)}')">⚖ Compare with another company</button>
    </div>
  `;
  reportEl.classList.remove("hidden");
}

function escapeJs(str) {
  return String(str).replace(/'/g, "\\'").replace(/"/g, '\\"');
}

function goToCompare(companyName) {
  const params = new URLSearchParams({ a: companyName });
  window.location.href = "/compare?" + params.toString();
}
