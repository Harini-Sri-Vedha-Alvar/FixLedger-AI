const state = {
  assets: [],
  selectedId: null,
  detail: null,
  history: null,
  handovers: [],
  health: null,
};

const $ = (selector) => document.querySelector(selector);
const escapeHtml = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[char]));

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return body;
}

function statusPill(label, ok, detail) {
  return `<span class="pill ${ok ? "ok" : "off"}" title="${escapeHtml(detail)}">${escapeHtml(label)}: ${ok ? "ready" : "not configured"}</span>`;
}

function renderHealth() {
  const health = state.health;
  if (!health) return;
  $("#serviceStatus").innerHTML = [
    statusPill("Hindsight", health.hindsight === "configured", "Set HINDSIGHT_API_KEY to enable persistent memory."),
    statusPill("Groq", health.groq === "configured", "Set GROQ_API_KEY to enable generated handover notes."),
    '<span class="pill ok">SQLite: ready</span>',
  ].join("");
}

function renderAssets() {
  $("#assetCount").textContent = `${state.assets.length} assets`;
  $("#assetList").innerHTML = state.assets.map((asset) => `
    <button class="asset-item ${asset.id === state.selectedId ? "active" : ""}" data-asset="${escapeHtml(asset.id)}" role="listitem">
      <strong>${escapeHtml(asset.id)} · ${escapeHtml(asset.name)}</strong>
      <span>${escapeHtml(asset.location || "No location")} · ${asset.incident_count || 0} incident(s)</span>
    </button>
  `).join("");
  document.querySelectorAll("[data-asset]").forEach((button) => {
    button.addEventListener("click", () => selectAsset(button.dataset.asset));
  });
}

function renderDetail() {
  const asset = state.detail;
  if (!asset) return;
  $("#assetTitle").textContent = `${asset.id} · ${asset.name}`;
  $("#assetMeta").textContent = `${asset.location || "No location"} · status ${asset.status}`;
  $("#bankLabel").textContent = state.history?.bank_id || "Hindsight bank";

  const incidents = asset.incidents || [];
  $("#timeline").innerHTML = incidents.length
    ? incidents.map((incident) => {
        const repairs = (incident.repairs || []).map((repair) => `
          <div class="repair-line">
            <span class="tag ${repair.is_temporary ? "temp" : ""}">${repair.is_temporary ? "TEMPORARY" : "PERMANENT"}</span>
            <strong>${escapeHtml(repair.action)}</strong> by ${escapeHtml(repair.performed_by)} — ${escapeHtml(repair.outcome)}
          </div>
        `).join("");
        return `
          <article class="timeline-item">
            <header>
              <strong>${escapeHtml(incident.symptom)}</strong>
              <span class="tag">${escapeHtml(incident.status.replaceAll("_", " "))}</span>
            </header>
            <p>${escapeHtml(incident.technician)} · ${escapeHtml(incident.severity)} · ${escapeHtml(incident.occurred_at)}</p>
            ${repairs}
          </article>
        `;
      }).join("")
    : '<div class="memory-item">No incidents recorded yet for this asset.</div>';

  $("#repairIncident").innerHTML = incidents.length
    ? incidents.map((incident) => `<option value="${escapeHtml(incident.id)}">${escapeHtml(incident.id)} — ${escapeHtml(incident.symptom)}</option>`).join("")
    : '<option value="">Register an incident first</option>';

  const memories = state.history?.memories || [];
  const status = state.history?.memory_status;
  if (status !== "stored") {
    $("#memoryList").innerHTML = `<div class="memory-item">Hindsight recall is ${escapeHtml(status)}. No memories were retrieved. ${escapeHtml(state.history?.detail || "")}</div>`;
  } else {
    $("#memoryList").innerHTML = memories.length
      ? memories.map((memory) => `<div class="memory-item">${escapeHtml(memory.text)}<small>${escapeHtml(memory.type)} · ${escapeHtml(memory.mentioned_at)}</small></div>`).join("")
      : '<div class="memory-item">No prior experience recalled for this asset. Its bank is empty.</div>';
  }

  $("#handoverList").innerHTML = state.handovers.length
    ? state.handovers.map((item) => `<div class="memory-item"><strong>${escapeHtml(item.technician)} asked:</strong> ${escapeHtml(item.question)}<small>${escapeHtml(item.created_at)}</small></div>`).join("")
    : '<div class="memory-item">No handovers recorded yet. Ask a question in a new session.</div>';
}

async function selectAsset(id) {
  state.selectedId = id;
  renderAssets();
  try {
    const [detail, history, handovers] = await Promise.all([
      api(`/api/assets/${encodeURIComponent(id)}`),
      api(`/api/assets/${encodeURIComponent(id)}/history`),
      api(`/api/assets/${encodeURIComponent(id)}/handovers`),
    ]);
    state.detail = detail;
    state.history = history;
    state.handovers = handovers;
    renderDetail();
  } catch (error) {
    $("#timeline").innerHTML = `<div class="memory-item">${escapeHtml(error.message)}</div>`;
  }
}

function showMessage(target, text, ok = true) {
  target.textContent = text;
  target.style.color = ok ? "var(--accent)" : "var(--danger)";
}

function bindTabs() {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((item) => item.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((item) => item.classList.remove("active"));
      tab.classList.add("active");
      $(`#panel-${tab.dataset.tab}`).classList.add("active");
    });
  });
}

function bindForms() {
  $("#incidentForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    const output = $("#incidentResult");
    try {
      const result = await api(`/api/assets/${encodeURIComponent(state.selectedId)}/incidents`, {
        method: "POST", body: JSON.stringify(data),
      });
      showMessage(output, `Saved ${result.incident.id} · Hindsight: ${result.memory.status}`);
      form.reset();
      await selectAsset(state.selectedId);
    } catch (error) {
      showMessage(output, error.message, false);
    }
  });

  $("#repairForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    data.is_temporary = form.elements.is_temporary.checked;
    const output = $("#repairResult");
    try {
      const result = await api(`/api/incidents/${encodeURIComponent(data.incident_id)}/repair`, {
        method: "POST", body: JSON.stringify(data),
      });
      showMessage(output, `Recorded ${result.repair.id} · Hindsight: ${result.memory.status}`);
      form.reset();
      await selectAsset(state.selectedId);
    } catch (error) {
      showMessage(output, error.message, false);
    }
  });

  $("#askForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    const output = $("#askResult");
    output.innerHTML = '<div class="memory-item">Recalling…</div>';
    try {
      const result = await api(`/api/assets/${encodeURIComponent(state.selectedId)}/ask`, {
        method: "POST", body: JSON.stringify(data),
      });
      const memories = result.memories.length
        ? result.memories.map((memory) => `<div class="memory-item">${escapeHtml(memory.text)}</div>`).join("")
        : '<div class="memory-item">No memories were recalled for this asset.</div>';
      output.innerHTML = `
        <div class="summary-box">${escapeHtml(result.summary.text)}</div>
        <div class="ask-meta">
          <span class="pill ${result.memory_status === "stored" ? "ok" : "off"}">Hindsight: ${escapeHtml(result.memory_status)}</span>
          <span class="pill ${result.summary.source === "groq" ? "ok" : "off"}">Summary: ${escapeHtml(result.summary.source)}</span>
        </div>
        ${memories}
      `;
      form.reset();
      await selectAsset(state.selectedId);
    } catch (error) {
      output.innerHTML = `<div class="memory-item">${escapeHtml(error.message)}</div>`;
    }
  });

  $("#refreshBtn").addEventListener("click", async () => {
    await loadAssets();
    if (state.selectedId) await selectAsset(state.selectedId);
  });
}

async function loadAssets() {
  state.assets = await api("/api/assets");
  if (!state.selectedId) {
    state.selectedId = state.assets.some((asset) => asset.id === "PUMP-001") ? "PUMP-001" : state.assets[0]?.id || null;
  }
  renderAssets();
}

async function init() {
  bindTabs();
  bindForms();
  try {
    state.health = await api("/api/health");
    renderHealth();
    await loadAssets();
    if (state.selectedId) await selectAsset(state.selectedId);
  } catch (error) {
    $("#assetTitle").textContent = "Could not load FixLedger";
    $("#timeline").innerHTML = `<div class="memory-item">${escapeHtml(error.message)}</div>`;
  }
}

init();
