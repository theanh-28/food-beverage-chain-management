const notice = document.querySelector("#notice");
const resultTable = document.querySelector("#result-table");
const emptyState = document.querySelector("#empty-state");

function showNotice(message, kind = "info") {
  notice.textContent = message;
  notice.className = `alert alert-${kind}`;
}

function renderRows(rows) {
  if (!rows.length) { emptyState.textContent = "Operation đã chạy nhưng không trả dòng dữ liệu."; return; }
  const columns = Object.keys(rows[0]);
  resultTable.querySelector("thead").innerHTML = `<tr>${columns.map((column) => `<th>${column}</th>`).join("")}</tr>`;
  resultTable.querySelector("tbody").innerHTML = rows.map((row) => `<tr>${columns.map((column) => `<td>${row[column] ?? ""}</td>`).join("")}</tr>`).join("");
  emptyState.classList.add("d-none");
  resultTable.classList.remove("d-none");
}

async function checkReady() {
  const badge = document.querySelector("#connection-status");
  try {
    const response = await fetch("/ready");
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail?.message || "Database chưa sẵn sàng");
    badge.textContent = payload.status === "ready" ? "PostgreSQL sẵn sàng" : "Preview Mode";
    badge.className = `badge ${payload.status === "ready" ? "text-bg-success" : "text-bg-warning"}`;
  } catch (error) { badge.textContent = "Database chưa sẵn sàng"; badge.className = "badge text-bg-danger"; }
}

document.querySelectorAll(".operation-form").forEach((form) => form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector("button");
  const params = Object.fromEntries(new FormData(form).entries());
  button.disabled = true; button.textContent = "Đang gửi…";
  try {
    const response = await fetch(`/api/operations/${form.dataset.operation}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ params }) });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail?.message || "Không thể thực thi operation");
    showNotice(`Đã thực thi ${payload.operation}.`, "success"); renderRows(payload.rows);
  } catch (error) { showNotice(error.message, "warning"); }
  finally { button.disabled = false; button.textContent = "Gửi yêu cầu"; }
}));

checkReady();
