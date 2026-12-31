/* Executive VoC, Dispute & Support Triage Web App (Vercel-ready static SPA)
 * Zero backend required: reads verified JSON exports from /data/ and executes
 * real trained MultinomialNB + LogisticRegression TF-IDF inference client-side.
 */

const COLORS = {
  obsidian: "#0b1220",
  ink: "#0f172a",
  slate: "#475569",
  muted: "#64748b",
  border: "#e2e8f0",
  indigo: "#3730a3",
  cobalt: "#2563eb",
  teal: "#0f766e",
  crimson: "#9f1239",
  amber: "#b45309",
  series: ["#3730a3", "#0f766e", "#2563eb", "#64748b", "#0284c7", "#4f46e5"],
};

const VIEW_LABELS = {
  exec: "Executive Overview",
  copilot: "AI Triage & Copilot",
  spikes: "Incident Spikes & RCA",
  sla: "SLA, Disputes & Comms",
  ml: "Model, Drift & Simulated Recovery",
};

const PRESETS = {
  "Payment Double Debit (UPI)": {
    msg: "Money Rs 2499 got deducted twice via UPI for order ORD-014223, please reverse extra debit!",
    oid: "ORD-014223",
    prod: "Sneakers",
    val: 2499,
  },
  "Warehouse Mis-Pick (Hinglish)": {
    msg: "Galat product bhej diya! Ordered VelvetKnot kurta set for ORD-022811, got a cheap T-shirt instead.",
    oid: "ORD-022811",
    prod: "Kurta Set",
    val: 1899,
  },
  "Counterfeit Escalation": {
    msg: "Filing chargeback! This AuraGlow serum ORD-041120 looks fake and serial code fails verification.",
    oid: "ORD-041120",
    prod: "Serum",
    val: 5200,
  },
  "Late Delivery (Urgent)": {
    msg: "Mera order ORD-009188 abhi tak nahi aaya, it is 7 days late and stuck in Jaipur hub!",
    oid: "ORD-009188",
    prod: "Saree",
    val: 3400,
  },
  "Size / Fit Issue": {
    msg: "The VelvetKnot dress size M runs way too tight around shoulders, size chart is misleading.",
    oid: "ORD-031502",
    prod: "Dress",
    val: 2100,
  },
};

let APP_DATA = null;
let MODELS = null;
let STATE = {
  view: "exec",
  daysWindow: 180,
  rcaIntent: "Wrong Item Delivered",
  spikeSeverity: "ALL",
  spikeDimension: "ALL",
  selectedPack: null,
};

// ---------------- Text cleaning & in-browser ML inference ----------------
function cleanText(raw) {
  return String(raw || "")
    .toLowerCase()
    .replace(/ord-\d+/g, " orderid ")
    .replace(/\brs\.?\s*\d+\b/g, " rsamt ")
    .replace(/\b\d{4,}\b/g, " numtok ")
    .replace(/[^a-z0-9\s']/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function tokenizeNgrams(cleaned) {
  const words = cleaned.split(" ").filter((w) => w.length >= 2);
  const counts = new Map();
  for (let i = 0; i < words.length; i++) {
    counts.set(words[i], (counts.get(words[i]) || 0) + 1);
    if (i < words.length - 1) {
      const bg = words[i] + " " + words[i + 1];
      counts.set(bg, (counts.get(bg) || 0) + 1);
    }
  }
  return counts;
}

function buildTfidf(cleaned, model) {
  const counts = tokenizeNgrams(cleaned);
  const feats = [];
  let normSq = 0;
  for (const [tok, tf] of counts.entries()) {
    const idx = model.vocab[tok];
    if (idx === undefined) continue;
    const val = (1 + Math.log(tf)) * model.idf[idx];
    feats.push([idx, val]);
    normSq += val * val;
  }
  const norm = Math.sqrt(normSq) || 1;
  return feats.map(([idx, val]) => [idx, val / norm]);
}

function softmax(logits) {
  const max = Math.max(...logits);
  const exps = logits.map((x) => Math.exp(x - max));
  const sum = exps.reduce((a, b) => a + b, 0);
  return exps.map((e) => e / sum);
}

function predictNB(cleaned, model) {
  const feats = buildTfidf(cleaned, model);
  const scores = model.class_log_prior.slice();
  for (const [idx, val] of feats) {
    const row = model.feature_log_prob[idx];
    for (let c = 0; c < scores.length; c++) scores[c] += val * row[c];
  }
  const probs = softmax(scores);
  let best = 0;
  for (let i = 1; i < probs.length; i++) if (probs[i] > probs[best]) best = i;
  return { label: model.classes[best], confidence: probs[best], probs };
}

function predictLogReg(cleaned, model) {
  const feats = buildTfidf(cleaned, model);
  const scores = model.intercept.slice();
  for (const [idx, val] of feats) {
    const row = model.coef[idx];
    for (let c = 0; c < scores.length; c++) scores[c] += val * row[c];
  }
  const probs = softmax(scores);
  let best = 0;
  for (let i = 1; i < probs.length; i++) if (probs[i] > probs[best]) best = i;
  return { label: model.classes[best], confidence: probs[best] };
}

function retrievePolicies(query, predIntent) {
  const qTokens = new Set(tokenizeNgrams(cleanText(query)).keys());
  const scored = APP_DATA.policy_kb.map((doc) => {
    const corpus = `${doc.intent} ${doc.title} ${doc.eligibility} ${doc.checklist.join(" ")}`;
    const dTokens = tokenizeNgrams(cleanText(corpus));
    let overlap = 0;
    for (const tok of qTokens) if (dTokens.has(tok)) overlap += 1;
    let score = overlap / Math.max(Math.sqrt(qTokens.size * Math.max(dTokens.size, 1)), 1);
    if (doc.intent === predIntent) score += 0.45;
    return { doc, score: Math.min(score, 0.99) };
  });
  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, 2);
}

function runClientTriage(messageText, orderId, productName, orderValue) {
  const cleaned = cleanText(messageText);
  const intentRes = predictNB(cleaned, MODELS.intent);
  const sentRes = predictLogReg(cleaned, MODELS.sentiment);
  const urgRes = predictLogReg(cleaned, MODELS.urgency);

  const highRisk = ["chargeback", "consumer forum", "fraud", "fake", "counterfeit", "legal"].some((k) =>
    cleaned.includes(k)
  );
  let urgency = urgRes.label;
  let escalate = false;
  let queue = "L1 Standard Queue";
  if (highRisk || intentRes.label === "Counterfeit / Dispute" || urgency === "Critical" || (orderValue >= 4500 && sentRes.label === "Negative")) {
    escalate = true;
    queue = "L2 Trust & Safety / Dispute Desk";
    urgency = "Critical";
  } else if (urgency === "High" || intentRes.confidence < 0.45) {
    escalate = true;
    queue = urgency === "High" ? "L2 Specialist Queue" : "L1 Manual Review";
  }

  const hits = retrievePolicies(messageText, intentRes.label);
  const primary = hits[0].doc;
  const oid = orderId || (messageText.match(/\bORD-\d{4,6}\b/i) || ["[your Order ID]"])[0].toUpperCase();
  const prod = productName || "your item";
  const draft = primary.reply_template.replace("{order_id}", oid).replace("{product}", prod);

  return {
    intent: intentRes.label,
    confidence: intentRes.confidence,
    sentiment: sentRes.label,
    urgency,
    escalate,
    queue,
    primary,
    citations: hits,
    draft,
  };
}

// ---------------- UI Helpers ----------------
function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtINR(n) {
  const v = Number(n || 0);
  if (v >= 1e5) return `INR ${(v / 1e5).toFixed(1)}L`;
  return `INR ${Math.round(v).toLocaleString("en-IN")}`;
}

function kpiCard(label, value, sub, accent = "indigo") {
  return `
    <div class="kpi-card ${accent}">
      <div class="kpi-label">${esc(label)}</div>
      <div class="kpi-value">${esc(value)}</div>
      <div class="kpi-sub">${esc(sub)}</div>
    </div>`;
}

function baseLayout(height = 330, extra = {}) {
  return Object.assign(
    {
      height,
      paper_bgcolor: "#ffffff",
      plot_bgcolor: "#ffffff",
      font: { family: "Inter, Segoe UI, sans-serif", color: COLORS.ink, size: 12 },
      margin: { l: 48, r: 28, t: 28, b: 50 },
      xaxis: { gridcolor: "#f1f5f9", linecolor: COLORS.border, tickfont: { color: COLORS.slate } },
      yaxis: { gridcolor: "#e2e8f0", linecolor: COLORS.border, tickfont: { color: COLORS.slate } },
      legend: { orientation: "h", yanchor: "bottom", y: 1.02, xanchor: "left", x: 0, font: { color: COLORS.slate } },
      hoverlabel: { bgcolor: COLORS.obsidian, font: { color: "#ffffff", size: 12 } },
    },
    extra
  );
}

const PLOT_CFG = { responsive: true, displayModeBar: false };

// ---------------- Render Views ----------------
function renderExec(root) {
  const all = APP_DATA.pulse;
  const rows = STATE.daysWindow === 180 ? all : all.slice(-STATE.daysWindow);
  const totT = rows.reduce((s, r) => s + r.tickets_count, 0);
  const totO = rows.reduce((s, r) => s + r.orders_count, 0);
  const totD = rows.reduce((s, r) => s + r.disputes_count, 0);
  const totDispAmt = rows.reduce((s, r) => s + r.dispute_amount_inr, 0);
  const totCost = rows.reduce((s, r) => s + r.support_cost_inr, 0);
  const avgSla = 100 * rows.reduce((s, r) => s + r.breaches, 0) / Math.max(1, rows.reduce((s, r) => s + r.tickets_count, 0));
  const avgRes = 1 * rows.reduce((s, r) => s + r.resolution_sum, 0) / Math.max(1, rows.reduce((s, r) => s + r.resolution_count, 0));
  const avgCsat = 1 * rows.reduce((s, r) => s + r.csat_sum, 0) / Math.max(1, rows.reduce((s, r) => s + r.csat_count, 0));
  const avgRep = 100 * rows.reduce((s, r) => s + r.repeats, 0) / Math.max(1, rows.reduce((s, r) => s + r.tickets_count, 0));

  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="eyebrow">Executive Summary</div>
        <h1 class="page-title">Voice-of-Customer &amp; Post-Purchase CX Pulse</h1>
        <p class="page-subtitle">Unified operational telemetry across ticket volume, dispute exposure, SLA compliance, and satisfaction.</p>
      </div>
      <div class="seg-group">
        ${[30, 90, 180]
          .map(
            (d) => `<button class="seg-btn ${STATE.daysWindow === d ? "active" : ""}" data-days="${d}">${d === 180 ? "All 180D" : d + "D"}</button>`
          )
          .join("")}
      </div>
    </div>

    <div class="kpi-grid">
      ${kpiCard("Support Tickets", totT.toLocaleString("en-IN"), `${((100 * totT) / Math.max(totO, 1)).toFixed(1)} tickets per 100 orders across ${totO.toLocaleString("en-IN")} orders`, "indigo")}
      ${kpiCard("Formal Disputes", totD.toLocaleString("en-IN"), `${fmtINR(totDispAmt)} order exposure`, "crimson")}
      ${kpiCard("Est. Support Cost", fmtINR(totCost), "Handling + SLA + repeat penalties", "slate")}
      ${kpiCard("Avg SLA Breach", `${avgSla.toFixed(1)}%`, `Avg resolution: ${avgRes.toFixed(1)} hrs`, "amber")}
      ${kpiCard("Average CSAT", `${avgCsat.toFixed(2)} / 5.0`, `${avgRep.toFixed(1)}% 7-day repeat contacts`, "teal")}
    </div>

    <div class="card">
      <div class="card-head"><h2 class="card-title">Daily Ticket Volume vs 28-Day Rolling Baseline</h2></div>
      <div id="chart-trend" class="chart-box"></div>
    </div>

    <div class="grid-2-wide">
      <div class="card">
        <div class="card-head"><h2 class="card-title">Intent Pareto: Volume &amp; Cumulative Share</h2></div>
        <div id="chart-pareto" class="chart-box"></div>
      </div>
      <div class="card">
        <div class="card-head"><h2 class="card-title">SLA Breach Rate &amp; CSAT Trend</h2></div>
        <div id="chart-sla" class="chart-box"></div>
      </div>
    </div>
  `;

  root.querySelectorAll("[data-days]").forEach((btn) =>
    btn.addEventListener("click", () => {
      STATE.daysWindow = Number(btn.dataset.days);
      renderExec(root);
    })
  );

  Plotly.newPlot(
    "chart-trend",
    [
      { x: rows.map((r) => r.dt), y: rows.map((r) => r.tickets_count), name: "Daily Tickets", type: "scatter", mode: "lines", line: { color: COLORS.indigo, width: 2.2 }, fill: "tozeroy", fillcolor: "rgba(55,48,163,0.06)" },
      { x: rows.map((r) => r.dt), y: rows.map((r) => r.rolling_28d_tickets_avg), name: "28d Rolling Baseline", type: "scatter", mode: "lines", line: { color: COLORS.muted, width: 1.8, dash: "dash" } },
    ],
    baseLayout(320, { hovermode: "x unified", yaxis: { title: "Tickets", gridcolor: "#e2e8f0" } }),
    PLOT_CFG
  );

  const par = APP_DATA.pareto;
  Plotly.newPlot(
    "chart-pareto",
    [
      { x: par.map((r) => r.intent_category), y: par.map((r) => r.tickets), name: "Tickets", type: "bar", marker: { color: COLORS.ink } },
      { x: par.map((r) => r.intent_category), y: par.map((r) => r.cumulative_share_pct), name: "Cumulative %", type: "scatter", mode: "lines+markers", yaxis: "y2", line: { color: COLORS.crimson, width: 2.2 }, marker: { size: 6 } },
    ],
    baseLayout(370, {
      margin: { l: 50, r: 52, t: 28, b: 105 },
      xaxis: { tickangle: -35, tickfont: { size: 11, color: COLORS.slate } },
      yaxis: { title: "Tickets", gridcolor: "#e2e8f0" },
      yaxis2: { title: "Cumulative %", overlaying: "y", side: "right", range: [0, 108], showgrid: false, tickfont: { color: COLORS.slate } },
    }),
    PLOT_CFG
  );

  Plotly.newPlot(
    "chart-sla",
    [
      { x: rows.map((r) => r.dt), y: rows.map((r) => r.sla_breach_pct), name: "SLA Breach %", type: "scatter", mode: "lines", line: { color: COLORS.crimson, width: 2 } },
      { x: rows.map((r) => r.dt), y: rows.map((r) => r.avg_csat), name: "Avg CSAT", type: "scatter", mode: "lines", yaxis: "y2", line: { color: COLORS.teal, width: 2 } },
    ],
    baseLayout(370, {
      margin: { l: 50, r: 48, t: 28, b: 55 },
      hovermode: "x unified",
      yaxis: { title: "SLA Breach %", gridcolor: "#e2e8f0" },
      yaxis2: { title: "CSAT (1-5)", overlaying: "y", side: "right", range: [1, 5], showgrid: false, tickfont: { color: COLORS.slate } },
    }),
    PLOT_CFG
  );
}

function renderCopilot(root) {
  const firstPreset = PRESETS["Payment Double Debit (UPI)"];
  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="eyebrow">Applied NLP &amp; Grounded RAG</div>
        <h1 class="page-title">Automated Ticket Triage &amp; Policy Copilot</h1>
        <p class="page-subtitle">Choose a sample complaint or edit the message, then select Analyze Ticket to review the urgency, queue and policy references. Use fictional details only.</p>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <h2 class="card-title">Live Ticket Input</h2>
        <select id="preset-sel" class="inline-select" aria-label="Sample complaint">
          ${Object.keys(PRESETS).map((k) => `<option value="${esc(k)}">${esc(k)}</option>`).join("")}
        </select>
      </div>
      <div class="grid-2-wide" style="margin-bottom: 12px;">
        <div>
          <label class="field-lbl" for="cp-msg">Customer Message</label>
          <textarea id="cp-msg" rows="4">${esc(firstPreset.msg)}</textarea>
        </div>
        <div style="display:flex;flex-direction:column;gap:10px;">
          <div>
            <label class="field-lbl" for="cp-oid">Order ID</label>
            <input type="text" id="cp-oid" value="${esc(firstPreset.oid)}" />
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
            <div>
              <label class="field-lbl" for="cp-prod">Product</label>
              <input type="text" id="cp-prod" value="${esc(firstPreset.prod)}" />
            </div>
            <div>
              <label class="field-lbl" for="cp-val">Order Value (INR)</label>
              <input type="number" id="cp-val" value="${firstPreset.val}" min="0" />
            </div>
          </div>
        </div>
      </div>
      <button class="btn-primary" id="btn-triage">Analyze Ticket &amp; Generate Draft Reply</button>
    </div>

    <div id="copilot-out"></div>
  `;

  const sel = document.getElementById("preset-sel");
  const msgEl = document.getElementById("cp-msg");
  const oidEl = document.getElementById("cp-oid");
  const prodEl = document.getElementById("cp-prod");
  const valEl = document.getElementById("cp-val");

  const execTriage = () => {
    const out = document.getElementById("copilot-out");
    const r = runClientTriage(msgEl.value, oidEl.value.trim(), prodEl.value.trim(), Number(valEl.value || 0));
    out.innerHTML = `
      <div class="kpi-grid">
        ${kpiCard("Predicted Intent", r.intent, `Confidence: ${(r.confidence * 100).toFixed(1)}%`, "indigo")}
        ${kpiCard("Sentiment", r.sentiment, "In-browser LogisticRegression", r.sentiment === "Positive" ? "teal" : r.sentiment === "Neutral" ? "amber" : "crimson")}
        ${kpiCard("Urgency Level", r.urgency, "Policy-adjusted priority", r.urgency === "Critical" ? "crimson" : "amber")}
        ${kpiCard("Escalation Required", r.escalate ? "YES" : "NO", r.queue, r.escalate ? "crimson" : "teal")}
      </div>
      <div class="grid-2-wide">
        <div class="card">
          <div class="card-head">
            <h2 class="card-title">Draft Response (Human-in-the-Loop)</h2>
            <button class="btn-secondary" id="btn-copy">Copy Draft</button>
          </div>
          <div class="reply-box" id="draft-text">${esc(r.draft)}</div>
          <div style="font-size:0.83rem;color:${COLORS.slate};line-height:1.6;">
            <strong style="color:${COLORS.ink};">Channel:</strong> ${esc(r.primary.recommended_channel)}<br/>
            <strong style="color:${COLORS.ink};">Tone:</strong> ${esc(r.primary.tone)}<br/>
            <strong style="color:${COLORS.ink};">SLA Target:</strong> ${esc(r.primary.sla_target)}<br/>
            <strong style="color:${COLORS.ink};">Eligibility:</strong> ${esc(r.primary.eligibility)}
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h2 class="card-title">Verified Policy Citations &amp; SOP Checklist</h2></div>
          ${r.citations
            .map(
              (c) => `
              <div class="policy-item">
                <span class="pill info">${esc(c.doc.policy_id)}</span>
                <strong style="margin-left:6px;font-size:0.85rem;">${esc(c.doc.title)}</strong>
                <div style="font-size:0.75rem;color:${COLORS.muted};margin-top:4px;">Retrieval score: ${c.score.toFixed(2)}</div>
              </div>`
            )
            .join("")}
          <div style="font-size:0.76rem;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:${COLORS.muted};margin-top:14px;">Agent Checklist</div>
          <ol class="checklist">
            ${r.primary.checklist.map((step) => `<li>${esc(step)}</li>`).join("")}
          </ol>
        </div>
      </div>
    `;
    document.getElementById("btn-copy").addEventListener("click", (e) => {
      navigator.clipboard?.writeText(r.draft);
      e.target.textContent = "Copied";
      setTimeout(() => (e.target.textContent = "Copy Draft"), 1400);
    });
  };

  sel.addEventListener("change", () => {
    const p = PRESETS[sel.value];
    if (!p) return;
    msgEl.value = p.msg;
    oidEl.value = p.oid;
    prodEl.value = p.prod;
    valEl.value = p.val;
    execTriage();
  });
  document.getElementById("btn-triage").addEventListener("click", execTriage);
  execTriage();
}

function renderSpikes(root) {
  const se = APP_DATA.spike_eval;
  const intents = Object.keys(APP_DATA.rca_by_intent).sort();
  if (!intents.includes(STATE.rcaIntent)) STATE.rcaIntent = intents[0];
  const packKeys = Object.keys(APP_DATA.evidence_packs);
  if (!STATE.selectedPack) STATE.selectedPack = packKeys[0];

  const dims = ["ALL", ...new Set(APP_DATA.spikes.map((s) => s.dimension))];
  const filteredSpikes = APP_DATA.spikes.filter(
    (s) =>
      (STATE.spikeSeverity === "ALL" || s.severity === STATE.spikeSeverity) &&
      (STATE.spikeDimension === "ALL" || s.dimension === STATE.spikeDimension)
  );

  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="eyebrow">Anomaly Detection &amp; Root Cause</div>
        <h1 class="page-title">Emerging Issue Spikes &amp; Cross-Dimension RCA</h1>
        <p class="page-subtitle">Volume-guarded Modified Z-score (MAD) alerts against a 28-day rolling baseline separating warehouse ops from brand defects.</p>
      </div>
    </div>

    <div class="kpi-grid">
      ${kpiCard("Incidents Detected", `${se.incidents_detected} / ${se.incidents_total}`, `${(se.incident_recall * 100).toFixed(0)}% ground-truth recall`, "teal")}
      ${kpiCard("Detection Lead Time", `${se.avg_days_earlier_than_monthly_review.toFixed(0)} days faster`, `Avg lag: ${se.avg_detection_lag_days} days vs monthly review`, "indigo")}
      ${kpiCard("Alert Precision", `${(se.alert_precision_explained * 100).toFixed(1)}%`, `${se.critical_alerts} critical / ${se.warning_alerts} warning`, "amber")}
      ${kpiCard("Matched Incident Excess Cost", fmtINR(se.total_est_cost_at_risk_inr), `${se.total_alerts} total alerts fired`, "crimson")}
    </div>

    <div class="card">
      <div class="card-head"><h2 class="card-title">Ground-Truth Incident Detection Performance</h2></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>Incident Name</th><th>Status</th><th>Start</th><th>First Alert</th><th>Lag (d)</th><th>Faster vs Monthly</th><th>Peak Mod-Z</th><th>Cost at Risk</th></tr></thead>
          <tbody>
            ${se.incidents
              .map(
                (i) => `<tr>
                  <td><strong>${esc(i.incident_id)}</strong></td>
                  <td>${esc(i.incident_name)}</td>
                  <td><span class="pill ${i.detected ? "ok" : "crit"}">${i.detected ? "Detected" : "Missed"}</span></td>
                  <td>${esc(i.start_date)}</td>
                  <td>${esc(i.first_alert_date || "-")}</td>
                  <td>${esc(i.detection_lag_days)}</td>
                  <td><strong>${esc(i.days_earlier_than_monthly_review)}d</strong></td>
                  <td>${esc(i.peak_modified_z)}</td>
                  <td>${esc(fmtINR(i.est_cost_at_risk_inr))}</td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <h2 class="card-title">Warehouse x Brand Root-Cause Heatmap</h2>
        <select id="rca-intent-sel" class="inline-select" aria-label="Complaint intent for root cause analysis">
          ${intents.map((it) => `<option value="${esc(it)}" ${it === STATE.rcaIntent ? "selected" : ""}>${esc(it)}</option>`).join("")}
        </select>
      </div>
      <div id="chart-heatmap" class="chart-box" style="min-height:400px;"></div>
    </div>

    <div class="grid-2-wide">
      <div class="card">
        <div class="card-head">
          <h2 class="card-title">Spike Alert Log</h2>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <select id="sp-sev" class="inline-select" aria-label="Incident severity" style="min-width:120px;">
              ${["ALL", "Critical", "Warning"].map((v) => `<option value="${v}" ${STATE.spikeSeverity === v ? "selected" : ""}>${v === "ALL" ? "All Severities" : v}</option>`).join("")}
            </select>
            <select id="sp-dim" class="inline-select" aria-label="Incident dimension" style="min-width:130px;">
              ${dims.map((v) => `<option value="${v}" ${STATE.spikeDimension === v ? "selected" : ""}>${v === "ALL" ? "All Dimensions" : v}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="table-wrap" style="max-height:360px;overflow-y:auto;">
          <table>
            <thead><tr><th>Date</th><th>Severity</th><th>Entity</th><th>Intent</th><th>Tickets</th><th>Lift</th><th>RCA Tag</th></tr></thead>
            <tbody>
              ${filteredSpikes
                .slice(0, 50)
                .map(
                  (s) => `<tr>
                    <td>${esc(s.alert_date)}</td>
                    <td><span class="pill ${s.severity === "Critical" ? "crit" : "warn"}">${esc(s.severity)}</span></td>
                    <td>${esc(s.entity)}</td>
                    <td>${esc(s.intent_category)}</td>
                    <td>${esc(s.daily_tickets)}</td>
                    <td>${esc(s.lift_ratio)}x</td>
                    <td>${esc(s.rca_classification)}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2 class="card-title">1-Page Incident Evidence Packs</h2>
          <select id="pack-sel" class="inline-select" aria-label="Incident evidence pack" style="min-width:170px;">
            ${packKeys.map((k) => `<option value="${esc(k)}" ${STATE.selectedPack === k ? "selected" : ""}>${esc(k)}</option>`).join("")}
          </select>
        </div>
        <div class="evidence-pre">${esc(APP_DATA.evidence_packs[STATE.selectedPack])}</div>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h2 class="card-title">Unsupervised Topic Clusters (TF-IDF + KMeans)</h2></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Cluster</th><th>Tickets</th><th>Share %</th><th>Dominant Intent</th><th>Top Keywords</th><th>CSAT</th><th>SLA Breach %</th></tr></thead>
          <tbody>
            ${APP_DATA.topics
              .map(
                (t) => `<tr>
                  <td><strong>${esc(t.cluster_id)}</strong></td>
                  <td>${esc(t.tickets_sampled)}</td>
                  <td>${esc(t.share_pct)}%</td>
                  <td>${esc(t.dominant_intent)}</td>
                  <td>${esc(t.top_keywords)}</td>
                  <td>${esc(t.avg_csat)}</td>
                  <td>${esc(t.sla_breach_pct)}%</td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  document.getElementById("rca-intent-sel").addEventListener("change", (e) => {
    STATE.rcaIntent = e.target.value;
    renderSpikes(root);
  });
  document.getElementById("sp-sev").addEventListener("change", (e) => {
    STATE.spikeSeverity = e.target.value;
    renderSpikes(root);
  });
  document.getElementById("sp-dim").addEventListener("change", (e) => {
    STATE.spikeDimension = e.target.value;
    renderSpikes(root);
  });
  document.getElementById("pack-sel").addEventListener("change", (e) => {
    STATE.selectedPack = e.target.value;
    renderSpikes(root);
  });

  const hm = APP_DATA.rca_by_intent[STATE.rcaIntent];
  Plotly.newPlot(
    "chart-heatmap",
    [
      {
        z: hm.values,
        x: hm.warehouses,
        y: hm.brands,
        type: "heatmap",
        colorscale: [
          [0, "#f8fafc"],
          [0.35, "#c7d2fe"],
          [0.75, COLORS.indigo],
          [1, COLORS.ink],
        ],
        texttemplate: "%{z}",
        hoverongaps: false,
      },
    ],
    baseLayout(420, { margin: { l: 100, r: 24, t: 20, b: 60 } }),
    PLOT_CFG
  );
}

function renderSla(root) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="eyebrow">Post-Purchase Operations</div>
        <h1 class="page-title">Dispute Operations, SLA Funnel &amp; Communication Matrix</h1>
        <p class="page-subtitle">Channel-level SLA performance, repeat-contact drivers across customer cohorts, agent workload, and messaging strategy.</p>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head"><h2 class="card-title">SLA Breach Rate by Channel &amp; Urgency</h2></div>
        <div id="chart-funnel" class="chart-box"></div>
      </div>
      <div class="card">
        <div class="card-head"><h2 class="card-title">7-Day Repeat Contact % by City Tier &amp; Segment</h2></div>
        <div id="chart-cohort" class="chart-box"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h2 class="card-title">Support Agent Tier &amp; Shift Workload</h2></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Tier</th><th>Shift</th><th>Agents</th><th>Tickets</th><th>Tickets / Agent</th><th>Avg FRT (h)</th><th>Avg Resolution (h)</th><th>SLA Breach %</th><th>CSAT</th></tr></thead>
          <tbody>
            ${APP_DATA.agents
              .map(
                (a) => `<tr>
                  <td><strong>${esc(a.agent_tier)}</strong></td>
                  <td>${esc(a.agent_shift)}</td>
                  <td>${esc(a.active_agents)}</td>
                  <td>${esc(a.tickets_handled)}</td>
                  <td>${esc(a.tickets_per_agent)}</td>
                  <td>${esc(a.avg_frt_hrs)}</td>
                  <td>${esc(a.avg_res_hrs)}</td>
                  <td>${esc(a.sla_breach_pct)}%</td>
                  <td>${esc(a.avg_csat)}</td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h2 class="card-title">Post-Purchase Customer Communication Redesign Matrix</h2></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Customer Cohort</th><th>Pain Point</th><th>Primary Channel</th><th>Message Tone</th><th>Expected Impact</th></tr></thead>
          <tbody>
            <tr><td><strong>New Buyers</strong></td><td>Late Delivery (&gt;24h EDD)</td><td>WhatsApp Proactive Alert</td><td>Warm, transparent, concrete ETA</td><td>Cut WISMO contacts 25-35%</td></tr>
            <tr><td><strong>Prepaid Buyers</strong></td><td>Refund Delay (&gt;48h)</td><td>WhatsApp + Email Receipt</td><td>Precise, includes ARN/UTR ID</td><td>Cut repeat contacts 30%+</td></tr>
            <tr><td><strong>VIP Customers</strong></td><td>Wrong / Damaged Item</td><td>Priority Call + App Chat</td><td>Ownership-first, frictionless swap</td><td>Protect NPS &amp; retention</td></tr>
            <tr><td><strong>Tier-2/3 COD</strong></td><td>Return Pickup Failed</td><td>SMS + WhatsApp OTP Slot</td><td>Simple, bilingual-friendly</td><td>Reduce failed pickups</td></tr>
            <tr><td><strong>Repeat Returners</strong></td><td>Size / Fit Issue</td><td>In-App Self-Serve Flow</td><td>Helpful, measurement-guided</td><td>Shift refunds to exchanges</td></tr>
            <tr><td><strong>Escalated Disputes</strong></td><td>Counterfeit / Rejection</td><td>Email + Senior Callback</td><td>Neutral, evidence-based (4h SLA)</td><td>Lower chargeback escalations</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  `;

  const urgencies = [...new Set(APP_DATA.funnel.map((r) => r.urgency_level))];
  Plotly.newPlot(
    "chart-funnel",
    urgencies.map((u, idx) => {
      const sub = APP_DATA.funnel.filter((r) => r.urgency_level === u);
      return {
        x: sub.map((r) => r.channel),
        y: sub.map((r) => r.sla_breach_pct),
        name: u,
        type: "bar",
        marker: { color: COLORS.series[idx % COLORS.series.length] },
      };
    }),
    baseLayout(330, { barmode: "group", yaxis: { title: "SLA Breach %", gridcolor: "#e2e8f0" } }),
    PLOT_CFG
  );

  const segs = [...new Set(APP_DATA.cohort.map((r) => r.customer_segment))];
  Plotly.newPlot(
    "chart-cohort",
    segs.map((s, idx) => {
      const sub = APP_DATA.cohort.filter((r) => r.customer_segment === s);
      return {
        x: sub.map((r) => r.city_tier),
        y: sub.map((r) => r.repeat_contact_pct),
        name: s,
        type: "bar",
        marker: { color: [COLORS.ink, COLORS.indigo, COLORS.teal][idx % 3] },
      };
    }),
    baseLayout(330, { barmode: "group", yaxis: { title: "Repeat Contact %", gridcolor: "#e2e8f0" } }),
    PLOT_CFG
  );
}

function renderMl(root) {
  const ne = APP_DATA.nlp_eval;
  const dr = APP_DATA.drift_report;
  const dCls = dr.overall_status === "Stable" ? "ok" : dr.overall_status === "Moderate Drift" ? "warn" : "crit";

  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="eyebrow">ML Validation &amp; Causal Impact</div>
        <h1 class="page-title">Model Quality, PSI Drift &amp; Pre/Post DiD Evaluation</h1>
        <p class="page-subtitle">Strict chronological holdout evaluation (zero leakage), Population Stability Index monitoring, and Difference-in-Differences impact.</p>
      </div>
    </div>

    <div class="kpi-grid">
      ${kpiCard("Selected Model", ne.selected_intent_model, "Chosen on validation Macro-F1", "slate")}
      ${kpiCard("Test Intent Macro-F1", `${(ne.intent_test_metrics.macro_f1 * 100).toFixed(2)}%`, `Accuracy: ${(ne.intent_test_metrics.accuracy * 100).toFixed(2)}%`, "indigo")}
      ${kpiCard("Test Macro ROC-AUC", `${(ne.intent_test_metrics.macro_roc_auc_ovr * 100).toFixed(2)}%`, "One-vs-Rest multiclass AUC", "teal")}
      ${kpiCard("Sentiment / Urgency F1", `${(ne.sentiment_test_metrics.macro_f1 * 100).toFixed(1)}% / ${(ne.urgency_test_metrics.macro_f1 * 100).toFixed(1)}%`, `${ne.error_count_test} test misclassifications`, "amber")}
    </div>

    <div class="grid-2">
      <div>
        <div class="card">
          <div class="card-head"><h2 class="card-title">Validation Model Comparison (Time-Split)</h2></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Model</th><th>Val Accuracy</th><th>Val Macro-F1</th><th>Val Weighted-F1</th></tr></thead>
              <tbody>
                ${ne.intent_model_comparison
                  .map(
                    (m) => `<tr><td><strong>${esc(m.model)}</strong></td><td>${(m.val_accuracy * 100).toFixed(2)}%</td><td>${(m.val_macro_f1 * 100).toFixed(2)}%</td><td>${(m.val_weighted_f1 * 100).toFixed(2)}%</td></tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h2 class="card-title">Per-Class Test F1 Score</h2></div>
          <div id="chart-f1" class="chart-box" style="min-height:360px;"></div>
        </div>
      </div>

      <div class="card">
        <div class="card-head"><h2 class="card-title">Holdout Test Confusion Matrix</h2></div>
        <div id="chart-cm" class="chart-box" style="min-height:520px;"></div>
      </div>
    </div>

    <div class="grid-2-wide">
      <div class="card">
        <div class="card-head">
          <h2 class="card-title">PSI Drift Monitor</h2>
          <span class="pill ${dCls}">${esc(dr.overall_status)}</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Feature</th><th>Type</th><th>PSI Score</th><th>Status</th></tr></thead>
            <tbody>
              ${dr.checks
                .map(
                  (c) => `<tr>
                    <td><code>${esc(c.feature)}</code></td>
                    <td>${esc(c.type)}</td>
                    <td>${esc(c.psi)}</td>
                    <td><span class="pill ${c.status === "Stable" ? "ok" : c.status === "Moderate Drift" ? "warn" : "crit"}">${esc(c.status)}</span></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
        <div style="margin-top:10px;font-size:0.75rem;color:${COLORS.muted};">
          Reference: ${esc(dr.reference_window)} | Current: ${esc(dr.current_window)} | OOV Token Rate: ${(dr.oov_token_rate * 100).toFixed(2)}%
        </div>
      </div>
      <div class="card">
        <div class="card-head"><h2 class="card-title">Predicted Intent Mix Shift (pp)</h2></div>
        <div id="chart-drift" class="chart-box" style="min-height:300px;"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h2 class="card-title">CX Intervention Impact (Pre vs Post Difference-in-Differences)</h2></div>
      <div class="table-wrap" style="margin-bottom:14px;">
        <table>
          <thead><tr><th>Action</th><th>Issue Area</th><th>Metric</th><th>Treated Pre</th><th>Treated Post</th><th>Control Pre</th><th>Control Post</th><th>Simulated Recovery</th></tr></thead>
          <tbody>
            ${APP_DATA.did
              .map(
                (r) => `<tr>
                  <td><strong>${esc(r.action_id)}</strong></td>
                  <td>${esc(r.issue_area)}</td>
                  <td>${esc(r.metric_name)}</td>
                  <td>${esc(r.treat_pre_pct)}%</td>
                  <td>${esc(r.treat_post_pct)}%</td>
                  <td>${esc(r.ctrl_pre_pct)}%</td>
                  <td>${esc(r.ctrl_post_pct)}%</td>
                  <td><span class="pill ok">${r.did_impact_pp > 0 ? "+" : ""}${esc(r.did_impact_pp)} pp</span></td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
      <div id="chart-did" class="chart-box" style="min-height:290px;"></div>
    </div>
  `;

  const pc = ne.intent_per_class.slice().sort((a, b) => a.f1 - b.f1);
  Plotly.newPlot(
    "chart-f1",
    [{ x: pc.map((r) => r.f1), y: pc.map((r) => r.intent), type: "bar", orientation: "h", marker: { color: COLORS.indigo }, text: pc.map((r) => r.f1.toFixed(3)), textposition: "outside" }],
    baseLayout(360, { margin: { l: 165, r: 44, t: 18, b: 36 }, xaxis: { range: [0.7, 1.07], gridcolor: "#e2e8f0" } }),
    PLOT_CFG
  );

  const cm = APP_DATA.confusion_matrix;
  Plotly.newPlot(
    "chart-cm",
    [{ z: cm.values, x: cm.labels, y: cm.labels, type: "heatmap", colorscale: [[0, "#f8fafc"], [0.3, "#bfdbfe"], [0.7, COLORS.cobalt], [1, COLORS.ink]], texttemplate: "%{z}" }],
    baseLayout(520, { margin: { l: 155, r: 20, t: 20, b: 120 }, xaxis: { tickangle: -40, tickfont: { size: 10 } }, yaxis: { tickfont: { size: 10 } } }),
    PLOT_CFG
  );

  const ds = APP_DATA.drift_shift.slice().sort((a, b) => a.delta_pp - b.delta_pp);
  Plotly.newPlot(
    "chart-drift",
    [{ x: ds.map((r) => r.intent), y: ds.map((r) => r.delta_pp), type: "bar", marker: { color: ds.map((r) => (r.delta_pp >= 0 ? COLORS.crimson : COLORS.teal)) }, text: ds.map((r) => (r.delta_pp > 0 ? "+" : "") + r.delta_pp.toFixed(1)), textposition: "outside" }],
    baseLayout(300, { margin: { l: 44, r: 16, t: 24, b: 105 }, xaxis: { tickangle: -35, tickfont: { size: 10 } } }),
    PLOT_CFG
  );

  Plotly.newPlot(
    "chart-did",
    [
      { x: APP_DATA.did.map((r) => r.action_id), y: APP_DATA.did.map((r) => r.treat_pre_pct), name: "Treated Pre %", type: "bar", marker: { color: "#94a3b8" } },
      { x: APP_DATA.did.map((r) => r.action_id), y: APP_DATA.did.map((r) => r.treat_post_pct), name: "Treated Post %", type: "bar", marker: { color: COLORS.indigo } },
    ],
    baseLayout(290, { barmode: "group", yaxis: { title: "Metric % (Lower is Better)", gridcolor: "#e2e8f0" } }),
    PLOT_CFG
  );
}

// ---------------- Navigation & Bootstrap ----------------
function setView(view) {
  STATE.view = view;
  for (const link of document.querySelectorAll(".sim-route a, .nav-btn")) {
    if ((link.dataset.view || link.hash?.slice(1)) === view) link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  }
  document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  document.getElementById("crumb-label").textContent = VIEW_LABELS[view] || view;
  if (compactLayout.matches) setSidebar(false);
  const root = document.getElementById("view-root");
  if (view === "exec") renderExec(root);
  else if (view === "copilot") renderCopilot(root);
  else if (view === "spikes") renderSpikes(root);
  else if (view === "sla") renderSla(root);
  else if (view === "ml") renderMl(root);
  for (const region of root.querySelectorAll(".table-wrap,.evidence-pre")) {
    region.tabIndex = 0;
    region.setAttribute("role", "region");
    region.setAttribute("aria-label", region.closest(".card").querySelector("h2")?.textContent || "Analysis table");
  }
  window.scrollTo({ top: 0, behavior: "instant" });
}

const compactLayout = window.matchMedia("(max-width: 860px)");
function setSidebar(open) {
  document.getElementById("sidebar").hidden = !open;
  document.getElementById("menu-btn").setAttribute("aria-expanded", String(open));
}
async function init() {
  document.querySelectorAll(".nav-btn").forEach((btn) => btn.addEventListener("click", () => {
    if (location.hash === "#" + btn.dataset.view) setSidebar(!compactLayout.matches);
    else location.hash = btn.dataset.view;
  }));
  document.getElementById("menu-btn").addEventListener("click", () => setSidebar(document.getElementById("sidebar").hidden));

  setSidebar(!compactLayout.matches);
  compactLayout.addEventListener("change", () => setSidebar(!compactLayout.matches));
  new ResizeObserver(() => {
    document.querySelectorAll(".js-plotly-plot").forEach(chart => window.Plotly?.Plots.resize(chart));
  }).observe(document.querySelector(".main"));

  try {
    const [dataRes, modelRes] = await Promise.all([
      fetch("data/dashboard_data.json"),
      fetch("data/triage_models_lite.json"),
    ]);
    APP_DATA = await dataRes.json();
    MODELS = await modelRes.json();

    document.getElementById("sb-f1").textContent = `${(APP_DATA.nlp_eval.intent_test_metrics.macro_f1 * 100).toFixed(1)}%`;
    document.getElementById("sb-inc").textContent = `${APP_DATA.spike_eval.incidents_detected}/${APP_DATA.spike_eval.incidents_total}`;
    document.getElementById("sb-lead").textContent = `${APP_DATA.spike_eval.avg_days_earlier_than_monthly_review.toFixed(0)} days`;
    const badge = document.getElementById("sb-drift-badge");
    const ds = APP_DATA.drift_report.overall_status;
    badge.className = "sb-badge " + (ds === "Stable" ? "ok" : ds === "Moderate Drift" ? "warn" : "crit");
    badge.innerHTML = `<span class="dot"></span>${esc(ds)}`;

    function renderRoute() {
      const key = location.hash.slice(1);
      setView(Object.hasOwn(VIEW_LABELS,key) ? key : "exec");
    }
    window.addEventListener("hashchange",renderRoute);
    renderRoute();
  } catch (err) {
    document.getElementById("view-root").innerHTML = `<div class="card"><strong>Failed to load analytics assets.</strong><p>${esc(err.message)}</p></div>`;
  }
}

window.addEventListener("DOMContentLoaded", init);
