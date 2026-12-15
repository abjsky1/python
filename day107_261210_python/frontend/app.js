const DEFAULT_MARKET_DOC = `[2026년 12월 국장(코스피·코스닥) 시황 리포트]

코스피는 2,520선 부근에서 외국인 수급 전환 여부에 따라 등락을 반복하고 있으며, 원/달러 환율 1,380원대 강세가 수출 대형주 실적 기대를 지지하고 있습니다.

반도체 섹터는 HBM4 수요 확대와 메모리 감산 효과로 삼성전자와 SK하이닉스 등 대형주 중심으로 저가 매수세가 유입되고 있어 단기 유망 섹터로 꼽힙니다.

자동차 및 조선·방산 섹터는 북미 하이브리드 판매 호조와 달러 강세 수혜로 현대차, 한화에어로스페이스 등의 실적 개선 흐름이 이어지고 있습니다.

2차전지 섹터는 글로벌 전기차 수요 둔화(캐즘) 우려로 단기 변동성이 확대되어 있어 추격 매수보다는 실적 확인 후 분할 접근이 권장됩니다.

국내 주식 매매 시 증권거래세(코스피·코스닥 시장별 세율 적용)와 위탁수수료가 부과되며, 배당소득세는 15.4%가 원천징수됩니다.

리스크 요인으로는 미국 FOMC 금리 동결 장기화 우려와 연말 대주주 양도소득세 회피성 매도 물량이 있으므로, 현금 비중을 최소 20% 유지하며 분할 매수하는 전략이 안전합니다.`;

const apiBaseInput = document.getElementById("apiBase");
const ingestTextEl = document.getElementById("ingestText");
const fillSampleBtn = document.getElementById("fillSampleBtn");
const ingestBtn = document.getElementById("ingestBtn");
const ingestStatus = document.getElementById("ingestStatus");
const endpointSelect = document.getElementById("endpointSelect");
const chatMessages = document.getElementById("chatMessages");
const chatForm = document.getElementById("chatForm");
const questionInput = document.getElementById("questionInput");
const sendBtn = document.getElementById("sendBtn");

function getApiBase() {
  return apiBaseInput.value.trim().replace(/\/+$/, "");
}

fillSampleBtn.addEventListener("click", () => {
  ingestTextEl.value = DEFAULT_MARKET_DOC;
  ingestStatus.textContent = "기본 시황 문서가 입력되었습니다.";
  ingestStatus.classList.remove("error");
});

ingestBtn.addEventListener("click", async () => {
  const contents = ingestTextEl.value.trim();
  if (!contents) {
    ingestStatus.textContent = "임베딩할 문서를 먼저 입력하세요.";
    ingestStatus.classList.add("error");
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
  } catch (err) {
    ingestStatus.textContent = `저장 실패: ${err.message}`;
    ingestStatus.classList.add("error");
  } finally {
    ingestBtn.disabled = false;
  }
});

function appendMessage(role, text, extra = {}) {
  const wrapper = document.createElement("div");
  wrapper.className = `msg ${role === "user" ? "msg-user" : "msg-bot"}`;

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.textContent = role === "user" ? "나" : "AI";

  const body = document.createElement("div");
  body.className = "msg-body";

  const textBox = document.createElement("div");
  textBox.className = "msg-text";
  textBox.textContent = text;
  body.appendChild(textBox);

  // /agent 에서 사용도구 배열을 반환한 경우 실행된 툴 목록 시각화
  if (Array.isArray(extra.usedTools)) {
    const toolBox = document.createElement("div");
    toolBox.className = "tool-box";

    const title = document.createElement("div");
    title.className = "tool-box-title";
    title.textContent =
      extra.usedTools.length > 0
        ? `실행된 @tool (${extra.usedTools.length}회)`
        : "실행된 @tool 없음 (LLM 직접 응답)";
    toolBox.appendChild(title);

    extra.usedTools.forEach((tool) => {
      const item = document.createElement("div");
      item.className = "tool-item";

      const badge = document.createElement("span");
      badge.className = "tool-badge";
      badge.textContent = tool["도구명"] || tool.name || "unknown_tool";

      const args = document.createElement("span");
      args.className = "tool-args";
      const inputArgs = tool["입력인자"] ?? tool.args ?? {};
      args.textContent = `인자: ${JSON.stringify(inputArgs)}`;

      item.appendChild(badge);
      item.appendChild(args);
      toolBox.appendChild(item);
    });

    body.appendChild(toolBox);
  }

  // /rag, /chain, /search 에서 참고문서(청크)를 반환한 경우 표시
  if (Array.isArray(extra.chunks) && extra.chunks.length > 0) {
    const chunkBox = document.createElement("div");
    chunkBox.className = "chunk-box";
    chunkBox.textContent = extra.chunks
      .map(
        (c) =>
          `[청크 ${c["청크번호"]} | 유사도 ${Number(c["유사도"]).toFixed(3)}] ${c["원문"]}`
      )
      .join("\n");
    body.appendChild(chunkBox);
  }

  wrapper.appendChild(avatar);
  wrapper.appendChild(body);
  chatMessages.appendChild(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return wrapper;
}

async function sendQuestion(question) {
  const trimmed = question.trim();
  if (!trimmed) return;

  const endpoint = endpointSelect.value;
  appendMessage("user", trimmed);
  questionInput.value = "";
  sendBtn.disabled = true;

  const loadingEl = appendMessage("bot", `${endpoint} 요청 처리 중...`);

  try {
    const res = await fetch(`${getApiBase()}${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contents: trimmed }),
    });

    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }

    const data = await res.json();
    loadingEl.remove();

    if (typeof data === "string") {
      appendMessage("bot", data);
    } else if (endpoint === "/search") {
      const results = data["결과"] || [];
      appendMessage("bot", `유사도 검색 결과 ${results.length}건입니다.`, {
        chunks: results,
      });
    } else {
      const answerText = data["답변"] ?? JSON.stringify(data, null, 2);
      appendMessage("bot", answerText, {
        usedTools: data["사용도구"],
        chunks: data["참고문서"],
      });
    }
  } catch (err) {
    loadingEl.remove();
    appendMessage(
      "bot",
      `오류가 발생했습니다: ${err.message}\nFastAPI 서버 실행 여부와 AppStart.py의 CORS 설정을 확인하세요.`
    );
  } finally {
    sendBtn.disabled = false;
    questionInput.focus();
  }
}

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendQuestion(questionInput.value);
});

questionInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendQuestion(questionInput.value);
  }
});

document.querySelectorAll(".preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const q = btn.getAttribute("data-question");
    endpointSelect.value = "/agent";
    sendQuestion(q);
  });
});
