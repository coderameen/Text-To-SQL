const chatArea = document.getElementById("chat-area");
const composer = document.getElementById("composer");
const input = document.getElementById("question-input");
const sendBtn = document.getElementById("send-btn");

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function addMessage(role, html) {
  const wrapper = document.createElement("div");
  wrapper.className = `message ${role}`;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = html;
  wrapper.appendChild(bubble);
  chatArea.appendChild(wrapper);
  chatArea.scrollTop = chatArea.scrollHeight;
  return wrapper;
}

function addTypingIndicator() {
  return addMessage(
    "assistant",
    '<span class="typing-dots"><span></span><span></span><span></span></span>'
  );
}

function buildResultTable(columns, rows) {
  if (!columns.length || !rows.length) return "";
  const head = columns.map((c) => `<th>${escapeHtml(c)}</th>`).join("");
  const body = rows
    .slice(0, 20)
    .map(
      (row) =>
        `<tr>${columns.map((c) => `<td>${escapeHtml(row[c] ?? "")}</td>`).join("")}</tr>`
    )
    .join("");
  return `<table class="result-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

function renderAssistantResponse(data) {
  let html = `<div>${escapeHtml(data.answer)}</div>`;

  if (data.error && !data.row_count) {
    html += `<div class="meta error-detail">${escapeHtml(data.error)}</div>`;
  }

  const metaParts = [`${data.elapsed_ms} ms`];
  if (data.row_count) metaParts.push(`${data.row_count} row(s)${data.truncated ? "+" : ""}`);
  html += `<div class="meta">${metaParts.join(" · ")}</div>`;

  if (data.sql) {
    const table = buildResultTable(data.columns || [], data.rows || []);
    html += `
      <details class="details-block">
        <summary>View generated SQL${data.row_count ? " & data" : ""}</summary>
        <pre class="sql-block">${escapeHtml(data.sql)}</pre>
        ${table}
      </details>`;
  }
  return html;
}

composer.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = input.value.trim();
  if (!question) return;

  addMessage("user", escapeHtml(question));
  input.value = "";
  sendBtn.disabled = true;

  const typingEl = addTypingIndicator();

  try {
    const res = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const data = await res.json();
    typingEl.remove();

    if (!res.ok) {
      addMessage("assistant error", escapeHtml(data.detail || "Something went wrong."));
    } else {
      addMessage(data.error && !data.row_count ? "assistant error" : "assistant", renderAssistantResponse(data));
    }
  } catch (err) {
    typingEl.remove();
    addMessage("assistant error", "Network error — could not reach the server.");
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
});
