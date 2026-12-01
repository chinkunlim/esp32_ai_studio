const STORAGE_MODEL = "esp32_studio_model";

const modelSelect = document.getElementById("modelSelect");
const modelMeta = document.getElementById("modelMeta");
const budgetGuardCheckbox = document.getElementById("budgetGuardCheckbox");
const portSelect = document.getElementById("portSelect");
const refreshPortsBtn = document.getElementById("refreshPortsBtn");
const portStatus = document.getElementById("portStatus");
const promptInput = document.getElementById("promptInput");
const generateBtn = document.getElementById("generateBtn");
const refineBtn = document.getElementById("refineBtn");
const codeEditor = document.getElementById("codeEditor");
const oledBadge = document.getElementById("oledBadge");
const downloadCodeBtn = document.getElementById("downloadCodeBtn");
const copyCodeBtn = document.getElementById("copyCodeBtn");
const costBar = document.getElementById("costBar");
const uploadBtn = document.getElementById("uploadBtn");
const readSerialBtn = document.getElementById("readSerialBtn");
const fixErrorBtn = document.getElementById("fixErrorBtn");
const saveProgramBtn = document.getElementById("saveProgramBtn");
const savedProgramsList = document.getElementById("savedProgramsList");
const savedCount = document.getElementById("savedCount");
const clearLogBtn = document.getElementById("clearLogBtn");
const consoleOutput = document.getElementById("consoleOutput");
const inputPinoutBody = document.getElementById("inputPinoutBody");
const outputPinoutBody = document.getElementById("outputPinoutBody");
const liveInputBtn = document.getElementById("liveInputBtn");
const allOffBtn = document.getElementById("allOffBtn");
const hwCheckSummary = document.getElementById("hwCheckSummary");
const hwCheckBtn = document.getElementById("hwCheckBtn");
const boardNameEl = document.getElementById("boardName");
const statusPill = document.getElementById("statusPill");
const tabPromptBtn = document.getElementById("tabPromptBtn");
const tabGpioBtn = document.getElementById("tabGpioBtn");
const tabPromptPanel = document.getElementById("tabPromptPanel");
const tabGpioPanel = document.getElementById("tabGpioPanel");
const saveProgramModal = document.getElementById("saveProgramModal");
const closeSaveModalBtn = document.getElementById("closeSaveModalBtn");
const cancelSaveModalBtn = document.getElementById("cancelSaveModalBtn");
const confirmSaveProgramBtn = document.getElementById("confirmSaveProgramBtn");
const saveProgramNameInput = document.getElementById("saveProgramNameInput");

// Settings page / modal elements
const keyStatusText = document.getElementById("keyStatusText");
const openSettingsBtn = document.getElementById("openSettingsBtn");
const openSettingsInlineBtn = document.getElementById("openSettingsInlineBtn");
const settingsModal = document.getElementById("settingsModal");
const closeSettingsBtn = document.getElementById("closeSettingsBtn");
const settingsStatusBanner = document.getElementById("settingsStatusBanner");
const settingsApiKeyInput = document.getElementById("settingsApiKeyInput");
const toggleSettingsKeyBtn = document.getElementById("toggleSettingsKeyBtn");
const saveSettingsBtn = document.getElementById("saveSettingsBtn");
const clearSettingsBtn = document.getElementById("clearSettingsBtn");
const testOpenaiInlineBtn = document.getElementById("testOpenaiInlineBtn");
const testOpenaiModalBtn = document.getElementById("testOpenaiModalBtn");

let allModels = [];
let lastSerialError = "";
let apiKeyConfigured = false;
let connectedPort = "";
let isBusyWithSerial = false;
let portScanInFlight = false;
let liveInputActive = false;
let liveInputTimer = null;
let liveInputTick = 0;
let sessionCostUsd = 0;

function setStatus(text, type = "") {
  statusPill.textContent = text;
  statusPill.className = `status-pill ${type}`.trim();
}

function appendLog(text) {
  if (consoleOutput.textContent === "等待操作...") {
    consoleOutput.textContent = "";
  }
  consoleOutput.textContent += (consoleOutput.textContent ? "\n" : "") + text;
  consoleOutput.scrollTop = consoleOutput.scrollHeight;
}

function openSettingsModal() {
  settingsModal.classList.remove("hidden");
  settingsApiKeyInput.focus();
}

function closeSettingsModal() {
  settingsModal.classList.add("hidden");
}

function renderApiKeyStatus(data) {
  apiKeyConfigured = Boolean(data.configured);
  if (apiKeyConfigured) {
    keyStatusText.textContent = `已設定 (${data.masked_key})`;
    keyStatusText.className = "key-status-text ok";
    settingsStatusBanner.textContent = `目前狀態：已儲存於 ${data.env_file}（${data.masked_key}）`;
  } else {
    keyStatusText.textContent = "尚未設定（請點右側設定）";
    keyStatusText.className = "key-status-text missing";
    settingsStatusBanner.textContent = `目前狀態：${data.env_file} 尚未設定 OPENAI_API_KEY`;
  }
}

async function loadSettings() {
  try {
    const res = await fetch("/api/settings");
    const data = await res.json();
    renderApiKeyStatus(data);
  } catch (err) {
    appendLog(`[錯誤] 無法讀取設定狀態：${err.message}`);
  }
}

async function saveApiKey(newKey) {
  saveSettingsBtn.disabled = true;
  clearSettingsBtn.disabled = true;
  try {
    const res = await fetch("/api/settings/api-key", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_key: newKey }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "儲存失敗");
    renderApiKeyStatus(data);
    settingsApiKeyInput.value = "";
    appendLog(data.configured ? `[設定] 已將 API Key 安全儲存至 ${data.env_file}` : `[設定] 已清除 ${data.env_file} 中的 API Key`);
    setStatus(data.configured ? "API Key 已儲存" : "已清除 API Key", "ok");
  } catch (err) {
    setStatus("設定失敗", "err");
    appendLog(`[設定錯誤] ${err.message}`);
  } finally {
    saveSettingsBtn.disabled = false;
    clearSettingsBtn.disabled = false;
  }
}

async function testOpenAIConnection() {
  testOpenaiInlineBtn.disabled = true;
  testOpenaiModalBtn.disabled = true;
  setStatus("測試 ChatGPT API 連線中...", "busy");
  settingsStatusBanner.textContent = "🔄 正在驗證 OpenAI API Key 連線...";
  try {
    const res = await fetch("/api/settings/test-openai", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "測試請求失敗");
    if (data.ok) {
      setStatus("ChatGPT API 連線通過", "ok");
      settingsStatusBanner.textContent = `✅ ${data.message}`;
      appendLog(`[OpenAI] ${data.message}`);
    } else {
      setStatus("API 連線失敗", "err");
      settingsStatusBanner.textContent = `❌ ${data.message}`;
      appendLog(`[OpenAI 失敗] ${data.message}`);
    }
  } catch (err) {
    setStatus("API 連線錯誤", "err");
    settingsStatusBanner.textContent = `❌ 測試失敗：${err.message}`;
    appendLog(`[OpenAI 錯誤] ${err.message}`);
  } finally {
    testOpenaiInlineBtn.disabled = false;
    testOpenaiModalBtn.disabled = false;
  }
}

function renderModels() {
  const budgetOnly = budgetGuardCheckbox.checked;
  const savedModel = localStorage.getItem(STORAGE_MODEL);
  const currentValue = modelSelect.value || savedModel;

  modelSelect.innerHTML = "";
  const visibleModels = allModels.filter((m) => !budgetOnly || m.tier === "budget");

  for (const m of visibleModels) {
    const opt = document.createElement("option");
    opt.value = m.id;
    opt.textContent = m.label;
    modelSelect.appendChild(opt);
  }

  const matched = visibleModels.find((m) => m.id === currentValue);
  if (matched) {
    modelSelect.value = matched.id;
  } else {
    const def = visibleModels.find((m) => m.is_default) || visibleModels[0];
    if (def) modelSelect.value = def.id;
  }
  updateModelMeta();
}

function updateModelMeta() {
  const selected = allModels.find((m) => m.id === modelSelect.value);
  if (!selected) {
    modelMeta.textContent = "";
    return;
  }
  modelMeta.textContent = `輸入 $${selected.input_cost_per_1m}/1M · 輸出 $${selected.output_cost_per_1m}/1M · ${selected.description}`;
  localStorage.setItem(STORAGE_MODEL, selected.id);
}

function updateOledBadge() {
  const usesOled = /(?:^|\n)\s*(?:import|from)\s+ssd1306\b/.test(codeEditor.value);
  oledBadge.classList.toggle("hidden", !usesOled);
  const hasCode = Boolean(codeEditor.value.trim());
  refineBtn.disabled = !hasCode;
  saveProgramBtn.disabled = !hasCode;
}

let savedProgramsCache = [];

async function loadSavedPrograms() {
  try {
    const res = await fetch("/api/programs");
    const items = await res.json();
    savedProgramsCache = Array.isArray(items) ? items : [];
    savedCount.textContent = String(savedProgramsCache.length);
    if (!savedProgramsCache.length) {
      savedProgramsList.textContent = "尚未保留任何程式";
      return;
    }
    savedProgramsList.innerHTML = "";
    for (const item of savedProgramsCache) {
      const div = document.createElement("div");
      div.className = "saved-item";
      const timeLabel = item.saved_at ? item.saved_at.slice(0, 16).replace("T", " ") : "";
      div.innerHTML =
        `<div class="saved-item-info">` +
        `<span class="saved-item-title">${item.name}</span>` +
        `<span class="saved-item-meta">${item.model || "manual"} · ${timeLabel} · ${item.folder_path}</span>` +
        `</div>` +
        `<div class="saved-item-actions">` +
        `<button type="button" class="btn-secondary btn-xs load-saved-btn" data-slug="${item.slug}">載入</button>` +
        `<button type="button" class="btn-ghost btn-xs del-saved-btn" data-slug="${item.slug}">刪除</button>` +
        `</div>`;
      savedProgramsList.appendChild(div);
    }
  } catch (err) {
    appendLog(`[錯誤] 無法載入已保留程式：${err.message}`);
  }
}

function switchLeftTab(tab) {
  const isPrompt = tab === "prompt";
  tabPromptBtn.classList.toggle("active", isPrompt);
  tabGpioBtn.classList.toggle("active", !isPrompt);
  tabPromptBtn.setAttribute("aria-selected", String(isPrompt));
  tabGpioBtn.setAttribute("aria-selected", String(!isPrompt));
  tabPromptPanel.classList.toggle("hidden", !isPrompt);
  tabGpioPanel.classList.toggle("hidden", isPrompt);
}

function openSaveModal() {
  if (!codeEditor.value.trim()) {
    alert("目前沒有可保留的程式碼！");
    return;
  }
  saveProgramNameInput.value = promptInput.value.trim().slice(0, 28) || "esp32_program";
  saveProgramModal.classList.remove("hidden");
  saveProgramNameInput.focus();
  saveProgramNameInput.select();
}

function closeSaveModal() {
  saveProgramModal.classList.add("hidden");
}

async function saveCurrentProgram() {
  const code = codeEditor.value.trim();
  const name = saveProgramNameInput.value.trim();
  if (!code || !name) {
    saveProgramNameInput.focus();
    return;
  }

  confirmSaveProgramBtn.disabled = true;
  try {
    const res = await fetch("/api/programs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        code: codeEditor.value,
        prompt: promptInput.value.trim(),
        model: modelSelect.value,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "保留失敗");
    appendLog(`[保留] 已將「${data.name}」存進資料夾：${data.folder_path}`);
    setStatus("程式已保留到資料夾", "ok");
    closeSaveModal();
    await loadSavedPrograms();
  } catch (err) {
    setStatus("保留失敗", "err");
    appendLog(`[保留錯誤] ${err.message}`);
  } finally {
    confirmSaveProgramBtn.disabled = false;
  }
}

async function loadModelsAndPinout() {
  try {
    const res = await fetch("/api/models");
    const data = await res.json();
    boardNameEl.textContent = data.board_name;
    allModels = data.models || [];
    renderModels();

    inputPinoutBody.innerHTML = "";
    outputPinoutBody.innerHTML = "";
    for (const row of data.pinout || []) {
      const tr = document.createElement("tr");
      tr.dataset.gpio = row.gpio;
      tr.dataset.key = row.key;
      if (row.direction === "input") {
        tr.innerHTML = `<td>${row.component}</td><td><code>${row.board_label}</code> · <code>${row.gpio}</code></td><td class="hw-cell">—</td>`;
        inputPinoutBody.appendChild(tr);
      } else {
        const controls =
          row.key === "buzzer"
            ? `<button type="button" class="btn-ghost btn-xs out-test-btn" data-target="buzzer" data-action="test">🔊 逼一聲</button>`
            : `<button type="button" class="btn-ghost btn-xs out-test-btn" data-target="${row.key}" data-action="on">開 / 測試</button>` +
              `<button type="button" class="btn-ghost btn-xs out-test-btn" data-target="${row.key}" data-action="off">關</button>`;
        tr.innerHTML =
          `<td>${row.component}</td>` +
          `<td><code>${row.board_label}</code> · <code>${row.gpio}</code></td>` +
          `<td><div class="out-actions">${controls}<span class="hw-cell"></span></div></td>`;
        outputPinoutBody.appendChild(tr);
      }
    }
  } catch (err) {
    appendLog(`[錯誤] 無法載入模型清單：${err.message}`);
  }
}

function pauseLiveInputIfActive() {
  if (liveInputActive) {
    toggleLiveInputMonitor();
  }
}

async function checkHardware(portOverride = "") {
  const port = portOverride || portSelect.value;
  if (!port) {
    hwCheckSummary.textContent = "請先接上 ESP32 序列埠";
    hwCheckSummary.className = "hw-check-summary warn";
    return;
  }
  pauseLiveInputIfActive();
  if (isBusyWithSerial) return;
  isBusyWithSerial = true;
  hwCheckBtn.disabled = true;
  hwCheckSummary.textContent = "🔄 正在檢測板載 GPIO 與感測器...";
  hwCheckSummary.className = "hw-check-summary";

  try {
    const res = await fetch("/api/ports/hardware-check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ port }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "硬體檢查失敗");

    hwCheckSummary.textContent = data.success ? `✅ ${data.summary}` : `⚠️ ${data.summary}`;
    hwCheckSummary.className = `hw-check-summary ${data.success ? "ok" : "warn"}`;

    const byGpio = new Map((data.items || []).map((item) => [item.gpio, item]));
    for (const tr of [...inputPinoutBody.querySelectorAll("tr"), ...outputPinoutBody.querySelectorAll("tr")]) {
      const cell = tr.querySelector(".hw-cell");
      const match = byGpio.get(tr.dataset.gpio || "");
      if (!cell || !match) continue;
      if (match.status === "ok") {
        cell.innerHTML = `<span class="hw-badge-ok">✅ ${match.detail}</span>`;
      } else if (match.status === "warn") {
        cell.innerHTML = `<span class="hw-badge-warn">⚠️ ${match.detail}</span>`;
      } else {
        cell.innerHTML = `<span class="hw-badge-err">❌ ${match.detail}</span>`;
      }
    }
    appendLog(`[硬體檢查] ${data.summary}`);
  } catch (err) {
    hwCheckSummary.textContent = `❌ 檢查失敗：${err.message}`;
    hwCheckSummary.className = "hw-check-summary warn";
    appendLog(`[硬體檢查錯誤] ${err.message}`);
  } finally {
    hwCheckBtn.disabled = false;
    isBusyWithSerial = false;
  }
}

function renderLiveInputCell(key, value) {
  const tr = inputPinoutBody.querySelector(`tr[data-key="${key}"]`);
  if (!tr) return;
  const cell = tr.querySelector(".hw-cell");
  if (!cell) return;

  if (key === "pot" || key === "light") {
    const num = Number(value) || 0;
    const pct = Math.max(0, Math.min(100, Math.round((num / 4095) * 100)));
    cell.innerHTML =
      `<div class="adc-meter-wrap">` +
      `<div class="adc-meter"><div class="adc-meter-fill" style="width:${pct}%"></div></div>` +
      `<code>${num}</code></div>`;
  } else if (key === "btn_a" || key === "btn_b" || key === "ir") {
    const pressed = Number(value) === 0;
    cell.innerHTML = pressed
      ? `<span class="btn-pressed">按下 / 觸發 (0)</span>`
      : `<span class="btn-released">放開 / 待機 (1)</span>`;
  } else if (key === "dht11" && value && typeof value === "object") {
    cell.innerHTML = `<span class="hw-badge-ok">🌡️ ${value.t}°C / 💧 ${value.h}%</span>`;
  }
}

async function pollInputsOnce() {
  const port = portSelect.value;
  if (!liveInputActive || !port) return;
  if (isBusyWithSerial) {
    liveInputTimer = setTimeout(pollInputsOnce, 120);
    return;
  }
  isBusyWithSerial = true;
  liveInputTick += 1;
  const includeDht = liveInputTick % 5 === 1;
  try {
    const res = await fetch("/api/ports/inputs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ port, include_dht: includeDht }),
    });
    const data = await res.json();
    if (res.ok && data.success && data.readings) {
      for (const [k, v] of Object.entries(data.readings)) {
        renderLiveInputCell(k, v);
      }
    }
  } catch {
    // Ignore transient polling errors
  } finally {
    isBusyWithSerial = false;
    if (liveInputActive) {
      liveInputTimer = setTimeout(pollInputsOnce, 50);
    }
  }
}

function toggleLiveInputMonitor() {
  if (!portSelect.value) {
    alert("請先接上 ESP32 序列埠！");
    return;
  }
  liveInputActive = !liveInputActive;
  liveInputBtn.classList.toggle("active", liveInputActive);
  liveInputBtn.textContent = liveInputActive ? "⏹️ 停止即時監控" : "🎛️ 開啟即時監控";
  if (liveInputActive) {
    appendLog("[輸入監控] 已開啟即時監控，請轉動可變電阻、遮光或按壓按鍵 A/B 觀察變化。");
    pollInputsOnce();
  } else if (liveInputTimer) {
    clearTimeout(liveInputTimer);
    liveInputTimer = null;
    appendLog("[輸入監控] 已停止即時監控。");
  }
}

async function triggerOutputTest(target, action) {
  const port = portSelect.value;
  if (!port) {
    alert("請先接上 ESP32 序列埠！");
    return;
  }
  const wasLive = liveInputActive;
  if (wasLive) toggleLiveInputMonitor();

  isBusyWithSerial = true;
  setStatus("執行輸出測試中...", "busy");
  try {
    const res = await fetch("/api/ports/output-test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ port, target, action }),
    });
    const data = await res.json();
    if (!res.ok || !data.success) {
      throw new Error(data.message || data.detail || "測試失敗");
    }
    setStatus(data.message, "ok");
    appendLog(`[輸出測試] ${data.message}`);
  } catch (err) {
    setStatus("輸出測試失敗", "err");
    appendLog(`[輸出測試錯誤] ${err.message}`);
  } finally {
    isBusyWithSerial = false;
  }
}

async function probePort(port) {
  if (!port) {
    connectedPort = "";
    portStatus.textContent = "🟡 等待接上 ESP32...";
    portStatus.className = "port-status";
    return;
  }
  portStatus.textContent = `🔄 正在自動連線 ${port}...`;
  portStatus.className = "port-status";
  try {
    const res = await fetch("/api/ports/probe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ port }),
    });
    const data = await res.json();
    if (res.ok && data.connected) {
      connectedPort = port;
      portStatus.textContent = `🟢 ${data.message}`;
      portStatus.className = "port-status connected";
      appendLog(`[設備] ${data.message} (${port})`);
      setStatus("ESP32 已連線", "ok");
      await checkHardware(port);
    } else {
      connectedPort = "";
      const msg = data.message || "MicroPython 無回應";
      portStatus.textContent = `🔴 ${msg}`;
      portStatus.className = "port-status error";
    }
  } catch (err) {
    connectedPort = "";
    portStatus.textContent = `🔴 連線檢查失敗：${err.message}`;
    portStatus.className = "port-status error";
  }
}

async function loadPorts(forceProbe = false) {
  if (portScanInFlight || isBusyWithSerial) return;
  portScanInFlight = true;
  try {
    const res = await fetch("/api/ports");
    const ports = await res.json();
    const prevValue = portSelect.value;
    const prevDevices = Array.from(portSelect.options).map((o) => o.value).filter(Boolean);
    const nextDevices = ports.map((p) => p.device);

    const listChanged =
      prevDevices.length !== nextDevices.length ||
      prevDevices.some((d, idx) => d !== nextDevices[idx]);

    if (listChanged || forceProbe) {
      portSelect.innerHTML = "";
      if (!ports.length) {
        const opt = document.createElement("option");
        opt.value = "";
        opt.textContent = "未偵測到 ESP32（請接上 USB）";
        portSelect.appendChild(opt);
        if (connectedPort || prevValue) {
          appendLog("[設備] ESP32 已拔除，等待重新接上...");
        }
        connectedPort = "";
        portStatus.textContent = "🟡 等待接上 ESP32...";
        portStatus.className = "port-status";
        return;
      }

      for (const p of ports) {
        const opt = document.createElement("option");
        opt.value = p.device;
        opt.textContent = p.is_likely_esp32 ? `★ ${p.device} (${p.description})` : `${p.device} (${p.description})`;
        portSelect.appendChild(opt);
      }

      // Prefer previously selected port if still present; otherwise auto-pick likely ESP32
      const stillPresent = ports.find((p) => p.device === prevValue);
      const preferred = stillPresent || ports.find((p) => p.is_likely_esp32) || ports[0];
      if (preferred) {
        portSelect.value = preferred.device;
        if (preferred.device !== connectedPort || forceProbe) {
          await probePort(preferred.device);
        }
      }
    }
  } catch (err) {
    if (forceProbe) {
      appendLog(`[錯誤] 掃描序列埠失敗：${err.message}`);
    }
  } finally {
    portScanInFlight = false;
  }
}

async function generateCode(mode = "new") {
  const isFixMode = mode === "fix";
  const isRefineMode = mode === "refine";
  const useCurrentCode = isFixMode || isRefineMode;
  const prompt = promptInput.value.trim();
  if (!apiKeyConfigured) {
    openSettingsModal();
    return;
  }
  if (isRefineMode && !codeEditor.value.trim()) {
    alert("目前編輯器內沒有程式碼可供修正！");
    return;
  }
  if (!prompt && !isFixMode) {
    alert(isRefineMode ? "請在左側輸入您想如何修正或調整目前的程式！" : "請先輸入您想讓 ESP32 執行的功能！");
    promptInput.focus();
    return;
  }

  generateBtn.disabled = true;
  refineBtn.disabled = true;
  fixErrorBtn.disabled = true;
  const statusLabel = isFixMode
    ? "AI 除錯中..."
    : isRefineMode
      ? "AI 修正目前程式中..."
      : "AI 撰寫 MicroPython 中...";
  setStatus(statusLabel, "busy");

  try {
    const res = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        prompt: prompt || "請修正目前 ESP32 程式碼的錯誤",
        model: modelSelect.value,
        allow_expensive: !budgetGuardCheckbox.checked,
        current_code: useCurrentCode ? codeEditor.value : "",
        error_context: isFixMode ? lastSerialError : "",
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "產生失敗");
    }
    codeEditor.value = data.code;
    updateOledBadge();
    sessionCostUsd += Number(data.estimated_cost_usd) || 0;
    const linesCount = data.code.split("\n").length;
    costBar.textContent =
      `模型: ${data.model} ｜ ${linesCount} 行 ｜ Token: ${data.prompt_tokens}+${data.completion_tokens} ` +
      `｜ 本次: $${data.estimated_cost_usd.toFixed(6)} ｜ 累計: $${sessionCostUsd.toFixed(6)} USD`;
    setStatus(isRefineMode ? "程式碼已修正" : "程式碼已產生", "ok");
    appendLog(`[AI] 使用 ${data.model} ${isRefineMode ? "修正" : "產生"}完成（預估 $${data.estimated_cost_usd.toFixed(6)} USD）`);
  } catch (err) {
    setStatus("產生失敗", "err");
    appendLog(`[AI 錯誤] ${err.message}`);
  } finally {
    generateBtn.disabled = false;
    refineBtn.disabled = !codeEditor.value.trim();
    fixErrorBtn.disabled = !lastSerialError;
  }
}

async function uploadToEsp32() {
  const port = portSelect.value;
  const code = codeEditor.value.trim();
  if (!port) {
    alert("尚未選擇 ESP32 序列埠，請先接上 USB 並按「重新掃描」。");
    return;
  }
  if (!code) {
    alert("目前沒有可上傳的程式碼！");
    return;
  }

  pauseLiveInputIfActive();
  uploadBtn.disabled = true;
  isBusyWithSerial = true;
  setStatus("正在上傳到 ESP32...", "busy");
  appendLog(`[上傳] 目標序列埠 ${port}...`);

  try {
    const res = await fetch("/api/upload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ port, code: codeEditor.value }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "上傳請求失敗");
    }
    if (data.success) {
      setStatus("上傳並執行成功", "ok");
      appendLog(`[上傳成功] 已寫入：${data.uploaded_files.join(", ")}\n${data.log}`);
      if (data.log.includes("Traceback")) {
        lastSerialError = data.log;
        fixErrorBtn.disabled = false;
      }
    } else {
      setStatus("上傳失敗", "err");
      appendLog(`[上傳失敗]\n${data.log}`);
    }
  } catch (err) {
    setStatus("上傳錯誤", "err");
    appendLog(`[上傳錯誤] ${err.message}`);
  } finally {
    uploadBtn.disabled = false;
    isBusyWithSerial = false;
  }
}

async function readSerial() {
  const port = portSelect.value;
  if (!port) {
    alert("請先選擇 ESP32 序列埠。");
    return;
  }
  pauseLiveInputIfActive();
  readSerialBtn.disabled = true;
  isBusyWithSerial = true;
  setStatus("讀取序列埠中...", "busy");
  try {
    const res = await fetch("/api/serial", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ port, duration_seconds: 2.0 }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "讀取失敗");
    appendLog(`[序列埠 ${port}]\n${data.output || "(目前無輸出)"}`);
    if (data.has_error) {
      lastSerialError = data.output;
      fixErrorBtn.disabled = false;
      setStatus("偵測到執行錯誤", "err");
    } else {
      setStatus("讀取完成", "ok");
    }
  } catch (err) {
    setStatus("讀取失敗", "err");
    appendLog(`[序列埠錯誤] ${err.message}`);
  } finally {
    readSerialBtn.disabled = false;
    isBusyWithSerial = false;
  }
}

// Event listeners
openSettingsBtn.addEventListener("click", openSettingsModal);
openSettingsInlineBtn.addEventListener("click", openSettingsModal);
closeSettingsBtn.addEventListener("click", closeSettingsModal);
settingsModal.addEventListener("click", (e) => {
  if (e.target === settingsModal) closeSettingsModal();
});

toggleSettingsKeyBtn.addEventListener("click", () => {
  const isPass = settingsApiKeyInput.type === "password";
  settingsApiKeyInput.type = isPass ? "text" : "password";
  toggleSettingsKeyBtn.textContent = isPass ? "隱藏" : "顯示";
});

saveSettingsBtn.addEventListener("click", () => {
  const key = settingsApiKeyInput.value.trim();
  if (!key) {
    alert("請輸入有效的 OpenAI API Key，或點擊「清除 .env 金鑰」。");
    settingsApiKeyInput.focus();
    return;
  }
  saveApiKey(key);
});

clearSettingsBtn.addEventListener("click", () => {
  saveApiKey("");
});

testOpenaiInlineBtn.addEventListener("click", testOpenAIConnection);
testOpenaiModalBtn.addEventListener("click", testOpenAIConnection);

budgetGuardCheckbox.addEventListener("change", renderModels);
modelSelect.addEventListener("change", updateModelMeta);
refreshPortsBtn.addEventListener("click", () => loadPorts(true));
portSelect.addEventListener("change", () => probePort(portSelect.value));
hwCheckBtn.addEventListener("click", () => checkHardware());
liveInputBtn.addEventListener("click", toggleLiveInputMonitor);
allOffBtn.addEventListener("click", () => triggerOutputTest("all_off", "off"));
outputPinoutBody.addEventListener("click", (e) => {
  const btn = e.target.closest(".out-test-btn");
  if (!btn) return;
  triggerOutputTest(btn.dataset.target || "", btn.dataset.action || "test");
});
codeEditor.addEventListener("input", updateOledBadge);

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    promptInput.value = chip.dataset.prompt || "";
  });
});

copyCodeBtn.addEventListener("click", async () => {
  if (!codeEditor.value) return;
  await navigator.clipboard.writeText(codeEditor.value);
  copyCodeBtn.textContent = "已複製";
  setTimeout(() => (copyCodeBtn.textContent = "複製"), 1200);
});

downloadCodeBtn.addEventListener("click", () => {
  if (!codeEditor.value.trim()) return;
  const blob = new Blob([codeEditor.value], { type: "text/x-python;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "main.py";
  a.click();
  URL.revokeObjectURL(url);
});

codeEditor.addEventListener("keydown", (e) => {
  if (e.key === "Tab") {
    e.preventDefault();
    const start = codeEditor.selectionStart;
    const end = codeEditor.selectionEnd;
    codeEditor.value = `${codeEditor.value.slice(0, start)}    ${codeEditor.value.slice(end)}`;
    codeEditor.selectionStart = codeEditor.selectionEnd = start + 4;
  }
});

promptInput.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    generateCode(codeEditor.value.trim() ? "refine" : "new");
  }
});

clearLogBtn.addEventListener("click", () => {
  consoleOutput.textContent = "";
});

generateBtn.addEventListener("click", () => generateCode("new"));
refineBtn.addEventListener("click", () => generateCode("refine"));
fixErrorBtn.addEventListener("click", () => generateCode("fix"));
saveProgramBtn.addEventListener("click", openSaveModal);
closeSaveModalBtn.addEventListener("click", closeSaveModal);
cancelSaveModalBtn.addEventListener("click", closeSaveModal);
saveProgramModal.addEventListener("click", (e) => {
  if (e.target === saveProgramModal) closeSaveModal();
});
confirmSaveProgramBtn.addEventListener("click", saveCurrentProgram);
saveProgramNameInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    saveCurrentProgram();
  }
});
tabPromptBtn.addEventListener("click", () => switchLeftTab("prompt"));
tabGpioBtn.addEventListener("click", () => switchLeftTab("gpio"));
savedProgramsList.addEventListener("click", async (e) => {
  const loadBtn = e.target.closest(".load-saved-btn");
  if (loadBtn) {
    const found = savedProgramsCache.find((p) => p.slug === loadBtn.dataset.slug);
    if (found) {
      codeEditor.value = found.code;
      if (found.prompt) promptInput.value = found.prompt;
      updateOledBadge();
      setStatus(`已載入「${found.name}」`, "ok");
      appendLog(`[載入] 已從資料夾載入「${found.name}」`);
    }
    return;
  }
  const delBtn = e.target.closest(".del-saved-btn");
  if (delBtn) {
    const slug = delBtn.dataset.slug;
    if (!slug || !window.confirm("確定要刪除此已保留的程式資料夾嗎？")) return;
    const res = await fetch(`/api/programs/${encodeURIComponent(slug)}`, { method: "DELETE" });
    if (res.ok) {
      appendLog(`[保留] 已刪除程式資料夾：${slug}`);
      await loadSavedPrograms();
    }
  }
});
uploadBtn.addEventListener("click", uploadToEsp32);
readSerialBtn.addEventListener("click", readSerial);

loadSettings();
loadModelsAndPinout();
loadSavedPrograms();
loadPorts(true);
setInterval(() => {
  if (!document.hidden) {
    loadPorts(false);
  }
}, 2500);
