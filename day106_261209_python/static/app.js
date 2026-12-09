const apiBaseUrlInput = document.getElementById("apiBaseUrl");
const ingestInput = document.getElementById("ingestInput");
const ingestBtn = document.getElementById("ingestBtn");
const ingestStatus = document.getElementById("ingestStatus");
const ingestCharCount = document.getElementById("ingestCharCount");
const fillSampleBtn = document.getElementById("fillSampleBtn");
const syncQuestionsBtn = document.getElementById("syncQuestionsBtn");

const searchInput = document.getElementById("searchInput");
const searchBtn = document.getElementById("searchBtn");
const searchStatus = document.getElementById("searchStatus");
const searchResult = document.getElementById("searchResult");

const ragInput = document.getElementById("ragInput");
const ragBtn = document.getElementById("ragBtn");
const ragStatus = document.getElementById("ragStatus");
const ragResult = document.getElementById("ragResult");

const chainInput = document.getElementById("chainInput");
const chainBtn = document.getElementById("chainBtn");
const chainStatus = document.getElementById("chainStatus");
const chainResult = document.getElementById("chainResult");

// FastAPI에서 직접 서빙된 경우 현재 origin 사용, file:// 또는 Live Server인 경우 127.0.0.1:8000 기본값 사용
if (window.location.protocol.startsWith("http") && window.location.port === "8000") {
  apiBaseUrlInput.value = window.location.origin;
}

function getApiUrl(path) {
  const base = apiBaseUrlInput.value.trim().replace(/\/+$/, "");
  return `${base}${path}`;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

async function postJson(endpoint, payload) {
  const response = await fetch(getApiUrl(endpoint), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { raw: text };
  }

  if (!response.ok) {
    const detail = data?.detail || data?.raw || `HTTP ${response.status} 오류`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }

  return data;
}

function formatSimilarity(sim) {
  if (typeof sim !== "number" || Number.isNaN(sim)) return "-";
  return `${(sim * 100).toFixed(1)}% (${sim.toFixed(4)})`;
}

function renderChunkList(chunks, title = "조회된 청크") {
  if (!Array.isArray(chunks) || chunks.length === 0) {
    return `<p class="chunk-list-title">${escapeHtml(title)} (0건)</p><div class="answer-box">저장된 벡터 데이터가 없거나 일치하는 청크가 없습니다.</div>`;
  }

  const itemsHtml = chunks
    .map(
      (chunk) => `
      <div class="chunk-item">
        <div class="chunk-meta">
          <span class="chunk-no">청크 #${escapeHtml(String(chunk["청크번호"] ?? "-"))}</span>
          <span class="chunk-sim">유사도 ${escapeHtml(formatSimilarity(chunk["유사도"]))}</span>
        </div>
        <p class="chunk-content">${escapeHtml(chunk["원문"] ?? "")}</p>
      </div>
    `
    )
    .join("");

  return `
    <p class="chunk-list-title">${escapeHtml(title)} (${chunks.length}건)</p>
    <div class="chunk-list">${itemsHtml}</div>
  `;
}

function extractAnswerText(answer) {
  if (typeof answer === "string") return answer;
  if (Array.isArray(answer)) {
    return answer
      .map((item) => (typeof item === "string" ? item : item?.text ?? JSON.stringify(item)))
      .join("\n");
  }
  if (answer && typeof answer === "object") {
    return answer.text ?? JSON.stringify(answer, null, 2);
  }
  return String(answer ?? "");
}

function setIngestStatus(type, message) {
  ingestStatus.className = `status-pill ${type}`;
  ingestStatus.textContent = message;
}

// 글자 수 표시
ingestInput.addEventListener("input", () => {
  ingestCharCount.textContent = `${ingestInput.value.length}자`;
});

// 샘플 학습 문장 입력
fillSampleBtn.addEventListener("click", () => {
  ingestInput.value = [
    "사내 복지 제도 안내: 임직원에게는 매년 120만원의 자기계발비가 지원되며, 도서 구입 및 온라인 강의 수강에 사용할 수 있습니다.",
    "유연근무제 운영: 오전 8시부터 10시 사이에 자유롭게 출근할 수 있으며, 주 40시간 근무를 원칙으로 합니다. 매주 수요일은 패밀리 데이로 1시간 조기 퇴근이 권장됩니다.",
    "휴가 규정: 연차 휴가는 입사 1년 차에 월 1일씩 최대 11일이 부여되며, 2년 차부터는 기본 15일이 제공됩니다. 여름 휴가 3일은 연차와 별도로 유급 지원됩니다."
  ].join("\n\n");
  ingestCharCount.textContent = `${ingestInput.value.length}자`;
  ingestInput.focus();
});

// Search 질문을 RAG, Chain 입력창에 복사
syncQuestionsBtn.addEventListener("click", () => {
  const q = searchInput.value;
  ragInput.value = q;
  chainInput.value = q;
});

// 1. Ingest 실행
ingestBtn.addEventListener("click", async () => {
  const contents = ingestInput.value.trim();
  if (!contents) {
    setIngestStatus("error", "저장할 학습 문장을 입력해 주세요.");
    ingestInput.focus();
    return;
  }

  ingestBtn.disabled = true;
  setIngestStatus("loading", "청킹 및 벡터 저장 중...");

  try {
    const data = await postJson("/ingest", { contents });
    const savedCount = data["저장건수"] ?? 0;
    setIngestStatus("success", `저장 완료! 총 ${savedCount}개의 청크가 벡터 DB에 저장되었습니다.`);
  } catch (err) {
    setIngestStatus("error", `저장 실패: ${err.message}`);
  } finally {
    ingestBtn.disabled = false;
  }
});

// 2. 질문 실행 공통 핸들러
async function runQuery({ inputEl, btnEl, statusEl, resultEl, endpoint, mode }) {
  const contents = inputEl.value.trim();
  if (!contents) {
    statusEl.className = "result-meta err";
    statusEl.textContent = "질문 필요";
    resultEl.className = "result-body";
    resultEl.innerHTML = `<div class="error-box">질문을 입력한 후 버튼을 눌러 주세요.</div>`;
    inputEl.focus();
    return;
  }

  btnEl.disabled = true;
  statusEl.className = "result-meta";
  statusEl.textContent = "요청 중...";
  resultEl.className = "result-body empty";
  resultEl.textContent = "서버 응답을 기다리는 중입니다...";

  const startedAt = performance.now();

  try {
    const data = await postJson(endpoint, { contents });
    const elapsedSec = ((performance.now() - startedAt) / 1000).toFixed(2);

    statusEl.className = "result-meta ok";
    statusEl.textContent = `완료 (${elapsedSec}초)`;
    resultEl.className = "result-body";

    if (mode === "search") {
      resultEl.innerHTML = `
        <div class="answer-box">
          <div class="answer-label">질문</div>
          <p class="answer-text">${escapeHtml(data["질문"] ?? contents)}</p>
        </div>
        ${renderChunkList(data["결과"], "유사도 상위 청크")}
      `;
    } else {
      const answerText = extractAnswerText(data["답변"]);
      resultEl.innerHTML = `
        <div class="answer-box">
          <div class="answer-label">AI 답변</div>
          <p class="answer-text">${escapeHtml(answerText)}</p>
        </div>
        ${renderChunkList(data["참고문서"], "참고문서")}
      `;
    }
  } catch (err) {
    statusEl.className = "result-meta err";
    statusEl.textContent = "오류 발생";
    resultEl.className = "result-body";
    resultEl.innerHTML = `<div class="error-box">요청 실패: ${escapeHtml(err.message)}</div>`;
  } finally {
    btnEl.disabled = false;
  }
}

searchBtn.addEventListener("click", () => {
  runQuery({
    inputEl: searchInput,
    btnEl: searchBtn,
    statusEl: searchStatus,
    resultEl: searchResult,
    endpoint: "/search",
    mode: "search",
  });
});

ragBtn.addEventListener("click", () => {
  runQuery({
    inputEl: ragInput,
    btnEl: ragBtn,
    statusEl: ragStatus,
    resultEl: ragResult,
    endpoint: "/rag",
    mode: "rag",
  });
});

chainBtn.addEventListener("click", () => {
  runQuery({
    inputEl: chainInput,
    btnEl: chainBtn,
    statusEl: chainStatus,
    resultEl: chainResult,
    endpoint: "/chain",
    mode: "chain",
  });
});

// Ctrl+Enter로 각 입력창에서 바로 실행 지원
ingestInput.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "Enter") ingestBtn.click();
});
searchInput.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "Enter") searchBtn.click();
});
ragInput.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "Enter") ragBtn.click();
});
chainInput.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "Enter") chainBtn.click();
});
