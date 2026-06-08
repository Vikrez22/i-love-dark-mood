// ── Theme definitions (mirrors backend) ──────────────────────
const THEMES = [
  {
    key: "midnight",
    name: "Midnight",
    colors: {
      bg: "#121219",
      surface: "#191920",
      surface2: "#22222b",
      border: "#30303a",
      accent: "#8a78ff",
      accentDim: "#443a82",
      accentGlow: "rgba(138, 120, 255, 0.18)",
      text1: "#e6e6d9",
      text2: "#a4a4bc",
      text3: "#68687b",
    },
  },
  {
    key: "warm",
    name: "Warm Dark",
    colors: {
      bg: "#19130f",
      surface: "#221a15",
      surface2: "#2b211a",
      border: "#46362b",
      accent: "#e0a85d",
      accentDim: "#735127",
      accentGlow: "rgba(224, 168, 93, 0.16)",
      text1: "#ebe0cd",
      text2: "#b8a58b",
      text3: "#766653",
    },
  },
  {
    key: "sepia",
    name: "Sepia",
    colors: {
      bg: "#1f170d",
      surface: "#281f13",
      surface2: "#322717",
      border: "#514329",
      accent: "#d8b36b",
      accentDim: "#6e5a32",
      accentGlow: "rgba(216, 179, 107, 0.16)",
      text1: "#dec68e",
      text2: "#aa9566",
      text3: "#766847",
    },
  },
  {
    key: "terminal",
    name: "Terminal",
    colors: {
      bg: "#091208",
      surface: "#0f1c0e",
      surface2: "#142613",
      border: "#294227",
      accent: "#77f07a",
      accentDim: "#2e6a31",
      accentGlow: "rgba(119, 240, 122, 0.14)",
      text1: "#99f299",
      text2: "#78bd78",
      text3: "#527052",
    },
  },
  {
    key: "slate",
    name: "Slate",
    colors: {
      bg: "#171c22",
      surface: "#20262e",
      surface2: "#29313b",
      border: "#3d4854",
      accent: "#8fc7ff",
      accentDim: "#3c607e",
      accentGlow: "rgba(143, 199, 255, 0.15)",
      text1: "#e0e6ed",
      text2: "#a2b0bf",
      text3: "#657382",
    },
  },
];

// ── State ─────────────────────────────────────────────────────
let selectedFile = null;
let currentJobId = null;
let eventSource  = null;
let isProcessing = false;

// ── DOM refs ──────────────────────────────────────────────────
const dropZone      = document.getElementById("drop-zone");
const fileInput     = document.getElementById("file-input");
const dropIdle      = document.getElementById("drop-idle");
const dropReady     = document.getElementById("drop-ready");
const dropFilename  = document.getElementById("drop-filename");
const themeSelect   = document.getElementById("theme-select");
const convertBtn    = document.getElementById("convert-btn");
const progressWrap  = document.getElementById("progress-wrap");
const progressBar   = document.getElementById("progress-bar");
const progressText  = document.getElementById("progress-text");
const progressPct   = document.getElementById("progress-pct");
const errorMsg      = document.getElementById("error-msg");
const resetBtn      = document.getElementById("reset-btn");

// ── Init ──────────────────────────────────────────────────────
function init() {
  // Populate theme select
  THEMES.forEach(t => {
    const opt = document.createElement("option");
    opt.value = t.key;
    opt.textContent = t.name;
    themeSelect.appendChild(opt);
  });

  // Drop zone events
  dropZone.addEventListener("click",    onDropZoneClick);
  dropZone.addEventListener("keydown",  e => { if (e.key === "Enter" || e.key === " ") onDropZoneClick(); });
  dropZone.addEventListener("dragover", onDragOver);
  dropZone.addEventListener("dragleave",onDragLeave);
  dropZone.addEventListener("drop",     onDrop);

  fileInput.addEventListener("change",  onFileInputChange);
  convertBtn.addEventListener("click",  handleConvert);
  resetBtn.addEventListener("click",    resetState);
  themeSelect.addEventListener("change", () => applyTheme(themeSelect.value));
  applyTheme(themeSelect.value || THEMES[0].key);
}

function applyTheme(themeKey) {
  const theme = THEMES.find(t => t.key === themeKey) || THEMES[0];
  const root = document.documentElement;
  root.style.setProperty("--bg", theme.colors.bg);
  root.style.setProperty("--surface", theme.colors.surface);
  root.style.setProperty("--surface-2", theme.colors.surface2);
  root.style.setProperty("--border", theme.colors.border);
  root.style.setProperty("--border-hover", theme.colors.accentDim);
  root.style.setProperty("--accent", theme.colors.accent);
  root.style.setProperty("--accent-dim", theme.colors.accentDim);
  root.style.setProperty("--accent-glow", theme.colors.accentGlow);
  root.style.setProperty("--text-1", theme.colors.text1);
  root.style.setProperty("--text-2", theme.colors.text2);
  root.style.setProperty("--text-3", theme.colors.text3);
}

// ── File selection ────────────────────────────────────────────
function onDropZoneClick() {
  if (isProcessing) return;
  fileInput.click();
}

function onDragOver(e) {
  e.preventDefault();
  if (!isProcessing) dropZone.classList.add("dragging");
}

function onDragLeave(e) {
  if (!dropZone.contains(e.relatedTarget)) {
    dropZone.classList.remove("dragging");
  }
}

function onDrop(e) {
  e.preventDefault();
  dropZone.classList.remove("dragging");
  if (isProcessing) return;
  const file = e.dataTransfer?.files?.[0];
  if (file) setFile(file);
}

function onFileInputChange(e) {
  const file = e.target.files?.[0];
  if (file) setFile(file);
}

function setFile(file) {
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    showError("Only PDF files are supported.");
    return;
  }
  selectedFile = file;
  dropFilename.textContent = file.name;
  dropIdle.hidden  = true;
  dropReady.hidden = false;
  dropZone.classList.add("has-file");
  convertBtn.disabled = false;
  hideError();
  resetBtn.hidden = true;
  progressWrap.hidden = true;
}

// ── Convert ───────────────────────────────────────────────────
async function handleConvert() {
  if (!selectedFile || isProcessing) return;

  isProcessing = true;
  convertBtn.disabled = true;
  document.getElementById("btn-label").textContent = "Converting…";
  hideError();
  showProgress(0, 0, 0);

  const formData = new FormData();
  formData.append("file", selectedFile);
  formData.append("theme", themeSelect.value);

  try {
    const res = await fetch("/api/convert", { method: "POST", body: formData });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Upload failed" }));
      throw new Error(err.detail || "Upload failed");
    }
    const { job_id } = await res.json();
    currentJobId = job_id;
    listenProgress(job_id);
  } catch (err) {
    showError(err.message);
    resetProcessing();
  }
}

function listenProgress(jobId) {
  if (eventSource) eventSource.close();
  eventSource = new EventSource(`/api/progress/${jobId}`);

  eventSource.onmessage = (e) => {
    const data = JSON.parse(e.data);

    if (data.status === "processing" || data.status === "queued") {
      showProgress(data.percent, data.page, data.total);

    } else if (data.status === "done") {
      eventSource.close();
      showProgress(100, data.total, data.total);
      onConversionDone(data.download_url, jobId);

    } else if (data.status === "error") {
      eventSource.close();
      showError(data.message || "Conversion failed.");
      resetProcessing();
    }
  };

  eventSource.onerror = () => {
    eventSource.close();
    showError("Lost connection to conversion process. Please try again.");
    resetProcessing();
  };
}

function onConversionDone(downloadUrl, jobId) {
  progressText.textContent = "Done!";
  progressPct.textContent  = "100%";
  document.getElementById("btn-label").textContent = "Convert";

  // Trigger download
  const a = document.createElement("a");
  a.href = downloadUrl;
  a.style.display = "none";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);

  isProcessing = false;
  resetBtn.hidden = false;
}

// ── Progress UI ───────────────────────────────────────────────
function showProgress(percent, page, total) {
  progressWrap.hidden = false;
  progressBar.style.width = `${Math.min(percent, 100)}%`;
  progressPct.textContent  = `${Math.round(percent)}%`;

  if (percent === 0) {
    progressText.textContent = "Starting…";
  } else if (total > 0) {
    progressText.textContent = `Page ${page} of ${total}`;
  } else {
    progressText.textContent = "Processing…";
  }
}

// ── Error UI ──────────────────────────────────────────────────
function showError(msg) {
  errorMsg.textContent = `⚠ ${msg}`;
  errorMsg.hidden = false;
}

function hideError() {
  errorMsg.hidden = true;
  errorMsg.textContent = "";
}

// ── Reset ─────────────────────────────────────────────────────
function resetProcessing() {
  isProcessing = false;
  convertBtn.disabled = !selectedFile;
  document.getElementById("btn-label").textContent = "Convert";
}

function resetState() {
  if (eventSource) { eventSource.close(); eventSource = null; }
  if (currentJobId) {
    fetch(`/api/job/${currentJobId}`, { method: "DELETE" }).catch(() => {});
    currentJobId = null;
  }

  selectedFile = null;
  isProcessing = false;

  fileInput.value = "";
  dropIdle.hidden  = false;
  dropReady.hidden = true;
  dropZone.classList.remove("has-file", "dragging");

  convertBtn.disabled = true;
  document.getElementById("btn-label").textContent = "Convert";

  progressWrap.hidden = true;
  progressBar.style.width = "0%";

  resetBtn.hidden = true;
  hideError();
}

// ── Boot ──────────────────────────────────────────────────────
init();
