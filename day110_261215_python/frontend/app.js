const DEFAULT_MARKET_DOC = `[2026년 12월 국장(코스피·코스닥) 시황 리포트]

코스피는 2,520선 부근에서 외국인 수급 전환 여부에 따라 등락을 반복하고 있으며, 원/달러 환율 1,380원대 강세가 수출 대형주 실적 기대를 지지하고 있습니다.

반도체 섹터는 HBM4 수요 확대와 메모리 감산 효과로 삼성전자와 SK하이닉스 등 대형주 중심으로 저가 매수세가 유입되고 있어 단기 유망 섹터로 꼽힙니다.

자동차 및 조선·방산 섹터는 북미 하이브리드 판매 호조와 달러 강세 수혜로 현대차, 한화에어로스페이스 등의 실적 개선 흐름이 이어지고 있습니다.

2차전지 섹터는 글로벌 전기차 수요 둔화(캐즘) 우려로 단기 변동성이 확대되어 있어 추격 매수보다는 실적 확인 후 분할 접근이 권장됩니다.

국내 주식 매매 시 증권거래세(코스피·코스닥 시장별 세율 적용)와 위탁수수료가 부과되며, 배당소득세는 15.4%가 원천징수됩니다.

리스크 요인으로는 미국 FOMC 금리 동결 장기화 우려와 연말 대주주 양도소득세 회피성 매도 물량이 있으므로, 현금 비중을 최소 20% 유지하며 분할 매수하는 전략이 안전합니다.`;

const STORAGE_KEYS = {
  SESSIONS: "krx_rag_sessions_v1",
  ACTIVE_THREAD: "krx_rag_active_thread_v1",
  API_BASE: "krx_rag_api_base_v1",
};

const DEFAULT_SESSIONS = ["room-1", "room-2"];

// DOM Elements
const sidebar = document.getElementById("sidebar");
const sidebarBackdrop = document.getElementById("sidebarBackdrop");
const openSidebarBtn = document.getElementById("openSidebarBtn");
const closeSidebarBtn = document.getElementById("closeSidebarBtn");

const newSessionForm = document.getElementById("newSessionForm");
const newThreadInput = document.getElementById("newThreadInput");
const sessionListEl = document.getElementById("sessionList");

const fillSampleBtn = document.getElementById("fillSampleBtn");
const ingestTextEl = document.getElementById("ingestText");
const ingestBtn = document.getElementById("ingestBtn");
const ingestStatus = document.getElementById("ingestStatus");
const apiBaseInput = document.getElementById("apiBase");

const endpointSelect = document.getElementById("endpointSelect");
const activeThreadLabel = document.getElementById("activeThreadLabel");
const totalMsgCountEl = document.getElementById("totalMsgCount");
const lastSyncTimeEl = document.getElementById("lastSyncTime");
const syncDot = document.getElementById("syncDot");
const sessionModeNotice = document.getElementById("sessionModeNotice");
const clearViewBtn = document.getElementById("clearViewBtn");
const refreshHistoryBtn = document.getElementById("refreshHistoryBtn");
const toggleApiLogBtn = document.getElementById("toggleApiLogBtn");
const deleteSessionBtn = document.getElementById("deleteSessionBtn");

const apiInspector = document.getElementById("apiInspector");
const apiInspectorTitle = document.getElementById("apiInspectorTitle");
const apiInspectorBody = document.getElementById("apiInspectorBody");
const closeApiLogBtn = document.getElementById("closeApiLogBtn");

const chatMessages = document.getElementById("chatMessages");
const chatForm = document.getElementById("chatForm");
const questionInput = document.getElementById("questionInput");
const sendBtn = document.getElementById("sendBtn");
const toastContainer = document.getElementById("toastContainer");

let state = {
  sessions: [],
  activeThread: "room-1",
  totalMessages: 0,
  isSending: false,
};

// ===== Utilities =====
function getDefaultApiBase() {
  if (window.location.protocol === "http:" || window.location.protocol === "https:") {
    return window.location.origin;
  }
  return "http://127.0.0.1:8000";
}

function getApiBase() {
  return apiBaseInput.value.trim().replace(/\/+$/, "") || getDefaultApiBase();
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatInlineMarkdown(escapedLine) {
  return escapedLine
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
}

function renderMarkdownSafe(rawText) {
  const escaped = escapeHtml(rawText || "");
  const lines = escaped.split(/\r?\n/);
  const htmlParts = [];
  let inUl = false;
  let inOl = false;

  const closeLists = () => {
    if (inUl) {
      htmlParts.push("</ul>");
      inUl = false;
    }
    if (inOl) {
      htmlParts.push("</ol>");
      inOl = false;
    }
  };

  for (const line of lines) {
    const trimmed = line.trim();

    if (!trimmed) {
      closeLists();
      continue;
    }

    if (trimmed.startsWith("### ")) {
      closeLists();
      htmlParts.push(`<h4>${formatInlineMarkdown(trimmed.slice(4))}</h4>`);
      continue;
    }
    if (trimmed.startsWith("## ") || trimmed.startsWith("# ")) {
      closeLists();
      const content = trimmed.replace(/^#+\s+/, "");
      htmlParts.push(`<h3>${formatInlineMarkdown(content)}</h3>`);
      continue;
    }

    const ulMatch = trimmed.match(/^[-*]\s+(.*)$/);
    if (ulMatch) {
      if (inOl) {
        htmlParts.push("</ol>");
        inOl = false;
      }
      if (!inUl) {
        htmlParts.push("<ul>");
        inUl = true;
      }
      htmlParts.push(`<li>${formatInlineMarkdown(ulMatch[1])}</li>`);
      continue;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.*)$/);
    if (olMatch) {
      if (inUl) {
        htmlParts.push("</ul>");
        inUl = false;
      }
      if (!inOl) {
        htmlParts.push("<ol>");
        inOl = true;
      }
      htmlParts.push(`<li>${formatInlineMarkdown(olMatch[1])}</li>`);
      continue;
    }

    closeLists();
    htmlParts.push(`<p>${formatInlineMarkdown(trimmed)}</p>`);
  }

  closeLists();
  return htmlParts.join("") || `<p>${escaped}</p>`;
}

function showToast(message, isError = false) {
  const toast = document.createElement("div");
  toast.className = `toast${isError ? " toast-error" : ""}`;
  toast.textContent = message;
  toastContainer.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 3200);
}

function setSyncStatus(status) {
  syncDot.classList.remove("offline", "loading");
  if (status === "offline") syncDot.classList.add("offline");
  if (status === "loading") syncDot.classList.add("loading");
}

function formatNowTime() {
  return new Date().toLocaleTimeString("ko-KR", { hour12: false });
}

function updateApiInspector(label, payload) {
  apiInspectorTitle.textContent = `${label} (${formatNowTime()})`;
  apiInspectorBody.textContent = JSON.stringify(payload, null, 2);
}

function appendHistoryBanner(text) {
  const banner = document.createElement("div");
  banner.className = "history-notice-banner";
  banner.textContent = text;
  chatMessages.appendChild(banner);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function autoResizeTextarea() {
  questionInput.style.height = "auto";
  questionInput.style.height = `${Math.min(questionInput.scrollHeight, 140)}px`;
}

// ===== Storage & Session Management =====
function loadLocalConfig() {
  const savedApiBase = localStorage.getItem(STORAGE_KEYS.API_BASE);
  apiBaseInput.value = savedApiBase || getDefaultApiBase();

  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEYS.SESSIONS) || "null");
    state.sessions = Array.isArray(parsed) && parsed.length > 0 ? parsed : [...DEFAULT_SESSIONS];
  } catch {
    state.sessions = [...DEFAULT_SESSIONS];
  }

  const savedActive = localStorage.getItem(STORAGE_KEYS.ACTIVE_THREAD);
  if (savedActive && savedActive.trim()) {
    state.activeThread = savedActive.trim();
    if (!state.sessions.includes(state.activeThread)) {
      state.sessions.unshift(state.activeThread);
    }
  } else {
    state.activeThread = state.sessions[0];
  }
  saveLocalSessions();
}

function saveLocalSessions() {
  localStorage.setItem(STORAGE_KEYS.SESSIONS, JSON.stringify(state.sessions));
  localStorage.setItem(STORAGE_KEYS.ACTIVE_THREAD, state.activeThread);
}

function renderSessionList() {
  sessionListEl.innerHTML = "";

  state.sessions.forEach((threadId) => {
    const item = document.createElement("div");
    item.className = `session-item${threadId === state.activeThread ? " active" : ""}`;
    item.setAttribute("role", "listitem");

    const main = document.createElement("div");
    main.className = "session-item-main";
    main.addEventListener("click", () => {
      switchSession(threadId);
      closeMobileSidebar();
    });

    const dot = document.createElement("span");
    dot.className = "session-dot";

    const name = document.createElement("span");
    name.className = "session-name";
    name.textContent = threadId;
    name.title = threadId;

    main.appendChild(dot);
    main.appendChild(name);

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "session-remove-btn";
    removeBtn.textContent = "×";
    removeBtn.title = `${threadId} 세션 삭제 (DELETE /pointer)`;
    removeBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteSessionAndRemove(threadId);
    });

    item.appendChild(main);
    item.appendChild(removeBtn);
    sessionListEl.appendChild(item);
  });

  activeThreadLabel.textContent = state.activeThread;
}

function updateTotalMessageCount(count) {
  state.totalMessages = count;
  totalMsgCountEl.textContent = String(count);
}

function renderEmptyState() {
  chatMessages.innerHTML = "";
  const box = document.createElement("div");
  box.className = "empty-state";
  box.innerHTML = `
    <div class="empty-icon">AI</div>
    <h3>세션 [${escapeHtml(state.activeThread)}] 대화가 비어 있습니다</h3>
    <p>PostgreSQL 체크포인터(<code>PostgresSaver</code>)가 세션별로 대화 맥락을 기억합니다.</p>
    <div class="empty-steps">
      <div><strong>1단계:</strong> 좌측에서 <em>기본 시황 채우기 → DB에 임베딩 저장</em>을 실행하세요.</div>
      <div><strong>2단계:</strong> 질문을 입력하면 <code>POST /pointer</code>가 답변하고 이력을 저장합니다.</div>
      <div><strong>3단계:</strong> 새로고침(F5)하거나 세션을 전환해도 <code>GET /pointer</code>가 대화를 복원합니다.</div>
    </div>
  `;
  chatMessages.appendChild(box);
}

function appendMessage(role, text, extra = {}) {
  const emptyBox = chatMessages.querySelector(".empty-state");
  if (emptyBox) {
    emptyBox.remove();
  }

  const isUser = role === "user";
  const wrapper = document.createElement("div");
  wrapper.className = `msg ${isUser ? "msg-user" : "msg-bot"}${extra.isError ? " msg-error" : ""}`;

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.textContent = isUser ? "나" : "AI";

  const body = document.createElement("div");
  body.className = "msg-body";

  const textBox = document.createElement("div");
  textBox.className = "msg-text";

  if (extra.isLoading) {
    textBox.innerHTML = `<div class="typing-dots"><span></span><span></span><span></span></div>`;
  } else if (isUser || extra.isError) {
    textBox.textContent = text;
  } else {
    textBox.innerHTML = renderMarkdownSafe(text);
  }
  body.appendChild(textBox);

  if (Array.isArray(extra.chunks) && extra.chunks.length > 0) {
    const chunkList = document.createElement("div");
    chunkList.className = "chunk-list";
    extra.chunks.forEach((c) => {
      const card = document.createElement("div");
      card.className = "chunk-card";

      const head = document.createElement("div");
      head.className = "chunk-card-head";
      const sim = Number(c["유사도"]);
      const simText = Number.isFinite(sim) ? `${(sim * 100).toFixed(1)}% (${sim.toFixed(3)})` : "-";
      head.innerHTML = `<span>청크 #${escapeHtml(c["청크번호"])}</span><span class="chunk-sim">유사도 ${escapeHtml(simText)}</span>`;

      const content = document.createElement("div");
      content.className = "chunk-card-body";
      content.textContent = c["원문"] || "";

      card.appendChild(head);
      card.appendChild(content);
      chunkList.appendChild(card);
    });
    body.appendChild(chunkList);
  }

  if (extra.sessionId || extra.modeLabel) {
    const meta = document.createElement("div");
    meta.className = "msg-meta";
    if (extra.sessionId) {
      const pill = document.createElement("span");
      pill.className = "meta-pill";
      pill.textContent = `세션ID: ${extra.sessionId}`;
      meta.appendChild(pill);
    }
    if (extra.modeLabel) {
      const modeSpan = document.createElement("span");
      modeSpan.textContent = extra.modeLabel;
      meta.appendChild(modeSpan);
    }
    body.appendChild(meta);
  }

  wrapper.appendChild(avatar);
  wrapper.appendChild(body);
  chatMessages.appendChild(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return wrapper;
}

// ===== Pointer API: GET / DELETE / POST =====

/**
 * rag_history_pointer (GET /pointer?thread_id=...)
 * 화면 초기화 또는 세션 전환 시 DB에 저장된 대화 내역을 복원합니다.
 */
async function loadThreadHistory(threadId, notify = false) {
  setSyncStatus("loading");
  refreshHistoryBtn.disabled = true;
  chatMessages.innerHTML = `
    <div class="history-loading-box">
      <div class="typing-dots"><span></span><span></span><span></span></div>
      <span>PostgreSQL에서 세션 [<strong>${escapeHtml(threadId)}</strong>] 이력을 조회 중... (<code>GET /pointer</code>)</span>
    </div>
  `;

  try {
    const url = `${getApiBase()}/pointer?thread_id=${encodeURIComponent(threadId)}`;
    const res = await fetch(url, { method: "GET", cache: "no-store" });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }

    const data = await res.json();
    const totalCount = data["총 메세지수"] ?? 0;
    const history = Array.isArray(data["대화목록"]) ? data["대화목록"] : [];

    updateTotalMessageCount(totalCount);
    lastSyncTimeEl.textContent = formatNowTime();
    updateApiInspector(`GET /pointer?thread_id=${threadId}`, data);
    chatMessages.innerHTML = "";

    if (history.length === 0) {
      renderEmptyState();
    } else {
      history.forEach((item) => {
        const role = item["역할"] === "user" ? "user" : "assistant";
        appendMessage(role, item["내용"] || "");
      });
    }

    if (notify) {
      appendHistoryBanner(
        `GET /pointer?thread_id=${threadId} 응답 확인: DB에서 총 ${totalCount}개 메세지를 불러왔습니다 (${lastSyncTimeEl.textContent})`
      );
      showToast(`세션 '${threadId}' DB 이력 복원 완료 (${totalCount}개 메시지)`);
    }

    setSyncStatus("online");
  } catch (err) {
    setSyncStatus("offline");
    lastSyncTimeEl.textContent = "실패";
    renderEmptyState();
    updateTotalMessageCount(0);
    showToast(`대화 이력 조회 실패: ${err.message}`, true);
  } finally {
    refreshHistoryBtn.disabled = false;
  }
}

/**
 * rag_delete_pointer (DELETE /pointer?thread_id=...)
 * 대화 메모리에서 해당 thread_id 세션을 삭제합니다.
 */
async function deleteThreadMemory(threadId) {
  const url = `${getApiBase()}/pointer?thread_id=${encodeURIComponent(threadId)}`;
  const res = await fetch(url, { method: "DELETE" });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return res.json();
}

async function handleClearCurrentSession() {
  const target = state.activeThread;
  if (!confirm(`세션 '${target}'의 저장된 대화 기억을 DB에서 삭제할까요?`)) {
    return;
  }

  deleteSessionBtn.disabled = true;
  try {
    const data = await deleteThreadMemory(target);
    updateApiInspector(`DELETE /pointer?thread_id=${target}`, data);
    updateTotalMessageCount(0);
    lastSyncTimeEl.textContent = formatNowTime();
    renderEmptyState();
    showToast(`세션 '${target}' ${data["상태"] || "삭제완료"}`);
  } catch (err) {
    showToast(`세션 삭제 실패: ${err.message}`, true);
  } finally {
    deleteSessionBtn.disabled = false;
  }
}

async function deleteSessionAndRemove(threadId) {
  if (!confirm(`세션 '${threadId}'를 삭제하고 목록에서 제거할까요?`)) {
    return;
  }

  try {
    const data = await deleteThreadMemory(threadId);
    state.sessions = state.sessions.filter((id) => id !== threadId);
    if (state.sessions.length === 0) {
      state.sessions = ["room-1"];
    }
    if (state.activeThread === threadId) {
      state.activeThread = state.sessions[0];
    }
    saveLocalSessions();
    renderSessionList();
    await loadThreadHistory(state.activeThread, false);
    showToast(`세션 '${threadId}' ${data["상태"] || "삭제완료"}`);
  } catch (err) {
    showToast(`세션 삭제 실패: ${err.message}`, true);
  }
}

async function switchSession(threadId) {
  const cleanId = threadId.trim();
  if (!cleanId) return;

  if (!state.sessions.includes(cleanId)) {
    state.sessions.unshift(cleanId);
  }
  state.activeThread = cleanId;
  saveLocalSessions();
  renderSessionList();
  await loadThreadHistory(cleanId, false);
}

// ===== Chat Send Logic =====
async function sendQuestion(question) {
  const trimmed = question.trim();
  if (!trimmed || state.isSending) return;

  const endpoint = endpointSelect.value;
  state.isSending = true;
  sendBtn.disabled = true;

  appendMessage("user", trimmed);
  questionInput.value = "";
  autoResizeTextarea();

  const loadingEl = appendMessage("assistant", "", { isLoading: true });

  try {
    const isPointer = endpoint === "/pointer";
    const url = isPointer
      ? `${getApiBase()}/pointer?thread_id=${encodeURIComponent(state.activeThread)}`
      : `${getApiBase()}${endpoint}`;

    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contents: trimmed }),
    });

    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }

    const data = await res.json();
    loadingEl.remove();

    if (isPointer) {
      const answerText = data["답변"] ?? JSON.stringify(data, null, 2);
      updateApiInspector(`POST /pointer?thread_id=${state.activeThread}`, data);
      appendMessage("assistant", answerText, {
        sessionId: data["세션ID"] || state.activeThread,
      });
      updateTotalMessageCount(state.totalMessages + 2);
      setSyncStatus("online");
    } else if (typeof data === "string") {
      appendMessage("assistant", data, { modeLabel: endpoint });
    } else if (endpoint === "/search") {
      const results = data["결과"] || [];
      appendMessage("assistant", `유사도 검색 결과 ${results.length}건입니다.`, {
        chunks: results,
        modeLabel: endpoint,
      });
    } else {
      const answerText = data["답변"] ?? JSON.stringify(data, null, 2);
      appendMessage("assistant", answerText, {
        chunks: data["참고문서"],
        modeLabel: endpoint,
      });
    }
  } catch (err) {
    loadingEl.remove();
    setSyncStatus("offline");
    appendMessage(
      "assistant",
      `요청 처리 중 오류가 발생했습니다: ${err.message}\nFastAPI 서버(127.0.0.1:8000) 및 PostgreSQL(5433) 실행 상태를 확인하세요.`,
      { isError: true }
    );
  } finally {
    state.isSending = false;
    sendBtn.disabled = false;
    questionInput.focus();
  }
}

// ===== Document Ingest (/ingest) =====
fillSampleBtn.addEventListener("click", () => {
  ingestTextEl.value = DEFAULT_MARKET_DOC;
  ingestStatus.classList.remove("error");
  ingestStatus.textContent = "기본 시황 문서가 입력되었습니다.";
});

ingestBtn.addEventListener("click", async () => {
  const contents = ingestTextEl.value.trim();
  if (!contents) {
    ingestStatus.classList.add("error");
    ingestStatus.textContent = "임베딩할 문서를 입력하세요.";
    return;
  }

  ingestBtn.disabled = true;
  ingestStatus.classList.remove("error");
  ingestStatus.textContent = "임베딩 저장 중...";

  try {
    const res = await fetch(`${getApiBase()}/ingest`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contents }),
    });

    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }

    const data = await res.json();
    const count = data["저장건수"] ?? "-";
    ingestStatus.textContent = `저장 완료 (${count}개 청크)`;
    showToast(`문서 임베딩 완료 (${count}개 청크 저장)`);
  } catch (err) {
    ingestStatus.classList.add("error");
    ingestStatus.textContent = `저장 실패: ${err.message}`;
    showToast(`임베딩 실패: ${err.message}`, true);
  } finally {
    ingestBtn.disabled = false;
  }
});

// ===== Event Listeners =====
newSessionForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  let newId = newThreadInput.value.trim();
  if (!newId) {
    newId = `room-${Date.now().toString().slice(-4)}`;
  }
  newThreadInput.value = "";
  await switchSession(newId);
  showToast(`세션 '${newId}' 활성화`);
});

clearViewBtn.addEventListener("click", () => {
  chatMessages.innerHTML = `
    <div class="empty-state">
      <div class="empty-icon">↻</div>
      <h3>브라우저 화면만 임시로 비웠습니다</h3>
      <p>PostgreSQL에 저장된 세션 [<strong>${escapeHtml(state.activeThread)}</strong>] 데이터는 그대로 남아 있습니다.</p>
      <div class="empty-steps">
        <div>상단의 <strong>↻ 이력 불러오기</strong> 버튼을 누르면 <code>GET /pointer</code>로 DB 대화 내역을 다시 복원합니다.</div>
      </div>
    </div>
  `;
  showToast("화면만 비웠습니다. '이력 불러오기'로 복원 여부를 확인해 보세요.");
});

refreshHistoryBtn.addEventListener("click", () => {
  endpointSelect.value = "/pointer";
  sessionModeNotice.classList.add("hidden");
  loadThreadHistory(state.activeThread, true);
});

toggleApiLogBtn.addEventListener("click", () => {
  apiInspector.classList.toggle("hidden");
});

closeApiLogBtn.addEventListener("click", () => {
  apiInspector.classList.add("hidden");
});

deleteSessionBtn.addEventListener("click", handleClearCurrentSession);

endpointSelect.addEventListener("change", () => {
  const isPointer = endpointSelect.value === "/pointer";
  sessionModeNotice.classList.toggle("hidden", isPointer);
  if (isPointer) {
    loadThreadHistory(state.activeThread, false);
  }
});

apiBaseInput.addEventListener("change", () => {
  localStorage.setItem(STORAGE_KEYS.API_BASE, getApiBase());
  if (endpointSelect.value === "/pointer") {
    loadThreadHistory(state.activeThread, false);
  }
});

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendQuestion(questionInput.value);
});

questionInput.addEventListener("input", autoResizeTextarea);

questionInput.addEventListener("keydown", (e) => {
  // 한글 조합 중(IME) Enter 입력 시 중복 전송 방지
  if (e.isComposing || e.keyCode === 229) return;
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendQuestion(questionInput.value);
  }
});

document.querySelectorAll(".preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const q = btn.getAttribute("data-question");
    const mode = btn.getAttribute("data-mode") || "/pointer";
    endpointSelect.value = mode;
    sessionModeNotice.classList.toggle("hidden", mode === "/pointer");
    closeMobileSidebar();
    sendQuestion(q);
  });
});

// Mobile Drawer
function openMobileSidebar() {
  sidebar.classList.add("open");
  sidebarBackdrop.classList.add("open");
}

function closeMobileSidebar() {
  sidebar.classList.remove("open");
  sidebarBackdrop.classList.remove("open");
}

openSidebarBtn.addEventListener("click", openMobileSidebar);
closeSidebarBtn.addEventListener("click", closeMobileSidebar);
sidebarBackdrop.addEventListener("click", closeMobileSidebar);

// ===== Init =====
document.addEventListener("DOMContentLoaded", () => {
  loadLocalConfig();
  renderSessionList();
  // 페이지 초기화 시 현재 thread_id의 DB 대화 내역 자동 복원 (rag_history_pointer)
  loadThreadHistory(state.activeThread, false);
});
