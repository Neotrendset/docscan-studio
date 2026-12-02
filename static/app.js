const state = {
  file: null,
  jobId: null,
  result: null,
  currentPage: 0,
  languages: [],
  catalog: [],
  selectedLangs: new Set(),
};

const els = {
  dropZone: document.getElementById("dropZone"),
  fileInput: document.getElementById("fileInput"),
  selectedFileName: document.getElementById("selectedFileName"),
  autoPerspective: document.getElementById("autoPerspective"),
  autoDeskew: document.getElementById("autoDeskew"),
  manualAngle: document.getElementById("manualAngle"),
  clearAngleBtn: document.getElementById("clearAngleBtn"),
  enhanceMode: document.getElementById("enhanceMode"),
  doOcr: document.getElementById("doOcr"),
  languageChips: document.getElementById("languageChips"),
  processBtn: document.getElementById("processBtn"),
  reprocessBtn: document.getElementById("reprocessBtn"),
  emptyState: document.getElementById("emptyState"),
  loadingBanner: document.getElementById("loadingBanner"),
  loadingText: document.getElementById("loadingText"),
  errorBanner: document.getElementById("errorBanner"),
  resultsArea: document.getElementById("resultsArea"),
  pageSelect: document.getElementById("pageSelect"),
  pageCountLabel: document.getElementById("pageCountLabel"),
  dlPdfBtn: document.getElementById("dlPdfBtn"),
  dlPngBtn: document.getElementById("dlPngBtn"),
  dlZipBtn: document.getElementById("dlZipBtn"),
  dlTxtBtn: document.getElementById("dlTxtBtn"),
  issueBadges: document.getElementById("issueBadges"),
  mSkew: document.getElementById("mSkew"),
  mApplied: document.getElementById("mApplied"),
  mPerspective: document.getElementById("mPerspective"),
  mSize: document.getElementById("mSize"),
  mQuality: document.getElementById("mQuality"),
  previewGrid: document.getElementById("previewGrid"),
  beforeImg: document.getElementById("beforeImg"),
  afterImg: document.getElementById("afterImg"),
  ocrCard: document.getElementById("ocrCard"),
  ocrStats: document.getElementById("ocrStats"),
  ocrOutput: document.getElementById("ocrOutput"),
  copyPageOcrBtn: document.getElementById("copyPageOcrBtn"),
  copyAllOcrBtn: document.getElementById("copyAllOcrBtn"),
  openLangModalBtn: document.getElementById("openLangModalBtn"),
  closeLangModalBtn: document.getElementById("closeLangModalBtn"),
  langModal: document.getElementById("langModal"),
  installedLangList: document.getElementById("installedLangList"),
  catalogLangList: document.getElementById("catalogLangList"),
  customInstallForm: document.getElementById("customInstallForm"),
  customCode: document.getElementById("customCode"),
  customName: document.getElementById("customName"),
  uploadLangForm: document.getElementById("uploadLangForm"),
  uploadCode: document.getElementById("uploadCode"),
  uploadName: document.getElementById("uploadName"),
  uploadFile: document.getElementById("uploadFile"),
  langModalStatus: document.getElementById("langModalStatus"),
};

function showError(msg) {
  els.errorBanner.textContent = msg;
  els.errorBanner.hidden = false;
}

function clearError() {
  els.errorBanner.hidden = true;
  els.errorBanner.textContent = "";
}

function setLoading(isLoading, msg = "문서를 검토하고 보정하는 중입니다...") {
  els.loadingBanner.hidden = !isLoading;
  els.loadingText.textContent = msg;
  els.processBtn.disabled = isLoading || !state.file;
  els.reprocessBtn.disabled = isLoading || !state.jobId;
}

async function fetchLanguages() {
  const res = await fetch("/api/languages");
  const data = await res.json();
  state.languages = data.languages || [];
  state.catalog = data.catalog || [];

  if (state.selectedLangs.size === 0) {
    for (const lang of state.languages) {
      if (lang.installed && lang.default_selected) {
        state.selectedLangs.add(lang.code);
      }
    }
    if (state.selectedLangs.size === 0) {
      const firstInstalled = state.languages.find((l) => l.installed);
      if (firstInstalled) state.selectedLangs.add(firstInstalled.code);
    }
  }

  renderLanguageChips();
  renderLanguageModal();
}

function renderLanguageChips() {
  els.languageChips.innerHTML = "";
  for (const lang of state.languages) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "lang-chip";
    if (!lang.installed) {
      chip.classList.add("disabled");
      chip.title = "언어팩이 아직 설치되지 않았습니다. 상단 '언어 추가 / 관리'에서 설치하세요.";
    } else if (state.selectedLangs.has(lang.code)) {
      chip.classList.add("selected");
    }
    chip.textContent = `${lang.native_name} (${lang.code})`;
    chip.addEventListener("click", () => {
      if (!lang.installed) return;
      if (state.selectedLangs.has(lang.code)) {
        if (state.selectedLangs.size > 1) state.selectedLangs.delete(lang.code);
      } else {
        state.selectedLangs.add(lang.code);
      }
      renderLanguageChips();
    });
    els.languageChips.appendChild(chip);
  }
}

function renderLanguageModal() {
  els.installedLangList.innerHTML = "";
  for (const lang of state.languages) {
    const row = document.createElement("div");
    row.className = "lang-row-item";
    row.innerHTML = `
      <div>
        <strong>${lang.native_name}</strong>
        <div class="hint">${lang.name} (${lang.code})</div>
      </div>
      <span class="badge ${lang.installed ? "badge-ok" : "badge-warn"}">
        ${lang.installed ? "설치됨" : "미설치"}
      </span>
    `;
    if (!lang.installed) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-primary btn-sm";
      btn.textContent = "설치";
      btn.addEventListener("click", () => installLang(lang.code, lang.name, lang.native_name));
      row.appendChild(btn);
    }
    els.installedLangList.appendChild(row);
  }

  els.catalogLangList.innerHTML = "";
  for (const item of state.catalog) {
    const row = document.createElement("div");
    row.className = "lang-row-item";
    row.innerHTML = `
      <div>
        <strong>${item.native_name}</strong>
        <div class="hint">${item.name} (${item.code})</div>
      </div>
    `;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-secondary btn-sm";
    btn.textContent = "+ 추가";
    btn.addEventListener("click", () => installLang(item.code, item.name, item.native_name));
    row.appendChild(btn);
    els.catalogLangList.appendChild(row);
  }
}

async function installLang(code, name = "", nativeName = "") {
  els.langModalStatus.textContent = `'${code}' 언어팩을 다운로드/설치 중입니다...`;
  const form = new FormData();
  form.append("code", code);
  form.append("name", name);
  form.append("native_name", nativeName);
  try {
    const res = await fetch("/api/languages/install", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "설치 실패");
    els.langModalStatus.textContent = `'${code}' 언어팩이 설치되었습니다.`;
    state.selectedLangs.add(code);
    await fetchLanguages();
  } catch (err) {
    els.langModalStatus.textContent = `오류: ${err.message}`;
  }
}

function handleFileSelect(file) {
  if (!file) return;
  const ext = file.name.split(".").pop().toLowerCase();
  if (!["pdf", "jpg", "jpeg", "png"].includes(ext)) {
    showError("지원하지 않는 파일 형식입니다. PDF, JPG, JPEG, PNG 파일만 업로드해 주세요.");
    return;
  }
  clearError();
  state.file = file;
  els.selectedFileName.textContent = `${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
  els.processBtn.disabled = false;
}

function buildFormData(includeFile) {
  const form = new FormData();
  if (includeFile && state.file) {
    form.append("file", state.file);
  }
  form.append("auto_perspective", els.autoPerspective.checked ? "true" : "false");
  form.append("auto_deskew", els.autoDeskew.checked ? "true" : "false");
  form.append("manual_angle", els.manualAngle.value.trim());
  form.append("enhance_mode", els.enhanceMode.value);
  form.append("do_ocr", els.doOcr.checked ? "true" : "false");
  form.append("languages", Array.from(state.selectedLangs).join(","));
  return form;
}

async function runProcess(isReprocess = false) {
  clearError();
  setLoading(true, isReprocess ? "설정을 다시 적용하는 중입니다..." : "문서를 검토하고 보정하는 중입니다...");
  try {
    const url = isReprocess && state.jobId ? `/api/reprocess/${state.jobId}` : "/api/process";
    const res = await fetch(url, { method: "POST", body: buildFormData(!isReprocess) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "처리에 실패했습니다.");

    state.jobId = data.job_id;
    state.result = data;
    state.currentPage = 0;

    els.emptyState.hidden = true;
    els.resultsArea.hidden = false;
    els.reprocessBtn.hidden = false;

    renderResults();
  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(false);
  }
}

function renderResults() {
  const data = state.result;
  if (!data || !data.pages || data.pages.length === 0) return;

  els.pageSelect.innerHTML = "";
  data.pages.forEach((p, idx) => {
    const opt = document.createElement("option");
    opt.value = idx;
    opt.textContent = `${idx + 1} 페이지`;
    els.pageSelect.appendChild(opt);
  });
  els.pageSelect.value = state.currentPage;
  els.pageCountLabel.textContent = `/ 총 ${data.page_count}페이지`;

  els.dlPdfBtn.href = `/api/download/${data.job_id}/pdf`;
  els.dlZipBtn.href = `/api/download/${data.job_id}/zip`;
  els.dlTxtBtn.href = `/api/download/${data.job_id}/txt`;

  renderCurrentPage();
}

function renderCurrentPage() {
  const data = state.result;
  const page = data.pages[state.currentPage];
  if (!page) return;

  const insp = page.inspection;
  els.dlPngBtn.href = `/api/download/${data.job_id}/png?page=${state.currentPage}`;

  els.issueBadges.innerHTML = "";
  for (const issue of insp.issues) {
    const badge = document.createElement("span");
    const isOk = issue.startsWith("양호");
    badge.className = `badge ${isOk ? "badge-ok" : "badge-warn"}`;
    badge.textContent = issue;
    els.issueBadges.appendChild(badge);
  }

  els.mSkew.textContent = `${insp.skew_angle >= 0 ? "+" : ""}${insp.skew_angle}°`;
  els.mApplied.textContent = `${page.applied_angle >= 0 ? "+" : ""}${page.applied_angle}°`;
  els.mPerspective.textContent = insp.perspective_detected ? "감지됨 (보정)" : "없음";
  els.mSize.textContent = `${page.corrected_size.width} × ${page.corrected_size.height}px`;
  els.mQuality.textContent = `밝기 ${insp.brightness} / 선명도 ${insp.sharpness}`;

  els.beforeImg.src = page.before_preview;
  els.afterImg.src = page.after_preview;

  if (page.ocr) {
    els.ocrCard.hidden = false;
    els.ocrStats.textContent = `인식 언어: ${page.ocr.languages_used.join(" + ")} · 단어 수: ${page.ocr.word_count}개 · 평균 신뢰도: ${page.ocr.confidence}%`;
    els.ocrOutput.value = page.ocr.text || "(인식된 텍스트가 없습니다)";
  } else {
    els.ocrCard.hidden = true;
  }
}

// Event Listeners
els.dropZone.addEventListener("click", () => els.fileInput.click());
els.dropZone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    els.fileInput.click();
  }
});
els.fileInput.addEventListener("change", (e) => handleFileSelect(e.target.files[0]));

els.dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  els.dropZone.classList.add("dragover");
});
els.dropZone.addEventListener("dragleave", () => els.dropZone.classList.remove("dragover"));
els.dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  els.dropZone.classList.remove("dragover");
  handleFileSelect(e.dataTransfer.files[0]);
});

els.clearAngleBtn.addEventListener("click", () => {
  els.manualAngle.value = "";
});

els.processBtn.addEventListener("click", () => runProcess(false));
els.reprocessBtn.addEventListener("click", () => runProcess(true));

els.pageSelect.addEventListener("change", (e) => {
  state.currentPage = Number(e.target.value);
  renderCurrentPage();
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const view = btn.dataset.view;
    els.previewGrid.className = `preview-grid view-${view}`;
  });
});

els.copyPageOcrBtn.addEventListener("click", async () => {
  await navigator.clipboard.writeText(els.ocrOutput.value);
  els.copyPageOcrBtn.textContent = "복사됨!";
  setTimeout(() => (els.copyPageOcrBtn.textContent = "현재 페이지 복사"), 1500);
});

els.copyAllOcrBtn.addEventListener("click", async () => {
  if (!state.result) return;
  await navigator.clipboard.writeText(state.result.combined_text || "");
  els.copyAllOcrBtn.textContent = "복사됨!";
  setTimeout(() => (els.copyAllOcrBtn.textContent = "전체 페이지 복사"), 1500);
});

els.openLangModalBtn.addEventListener("click", () => {
  els.langModalStatus.textContent = "";
  els.langModal.showModal();
});
els.closeLangModalBtn.addEventListener("click", () => els.langModal.close());

els.customInstallForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const code = els.customCode.value.trim();
  const name = els.customName.value.trim();
  if (!code) return;
  await installLang(code, name, name);
  els.customCode.value = "";
  els.customName.value = "";
});

els.uploadLangForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const file = els.uploadFile.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("code", els.uploadCode.value.trim());
  form.append("name", els.uploadName.value.trim());
  form.append("native_name", els.uploadName.value.trim());
  form.append("file", file);
  els.langModalStatus.textContent = "언어팩 업로드 중...";
  try {
    const res = await fetch("/api/languages/upload", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "업로드 실패");
    els.langModalStatus.textContent = `'${data.code}' 언어팩이 업로드되었습니다.`;
    state.selectedLangs.add(data.code);
    els.uploadLangForm.reset();
    await fetchLanguages();
  } catch (err) {
    els.langModalStatus.textContent = `오류: ${err.message}`;
  }
});

fetchLanguages();
