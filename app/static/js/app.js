const notice = document.querySelector("#notice");
const resultTable = document.querySelector("#result-table");
const emptyState = document.querySelector("#empty-state");

function showNotice(message, kind = "info") {
  notice.textContent = message;
  notice.className = `alert alert-${kind}`;
}

function clearResults(message = "Đang chờ kết quả từ API.") {
  resultTable.classList.add("d-none");
  resultTable.querySelector("thead").replaceChildren();
  resultTable.querySelector("tbody").replaceChildren();
  emptyState.textContent = message;
  emptyState.classList.remove("d-none");
}

function appendCell(row, value, header = false) {
  const cell = document.createElement(header ? "th" : "td");
  cell.textContent = value == null ? "" : String(value);
  row.append(cell);
}

function renderRows(rows) {
  clearResults();
  if (!rows.length) { emptyState.textContent = "Operation đã chạy nhưng không trả dòng dữ liệu."; return; }
  const columns = Object.keys(rows[0]);
  const heading = document.createElement("tr");
  columns.forEach((column) => appendCell(heading, column, true));
  resultTable.querySelector("thead").append(heading);
  rows.forEach((item) => {
    const row = document.createElement("tr");
    columns.forEach((column) => appendCell(row, item[column]));
    resultTable.querySelector("tbody").append(row);
  });
  emptyState.classList.add("d-none");
  resultTable.classList.remove("d-none");
}

function convertField(field) {
  const value = field.value.trim();
  if (value === "") return null;
  if (field.dataset.type === "integer") return Number.parseInt(value, 10);
  if (field.dataset.type === "decimal") return value;
  if (field.dataset.type === "boolean") return value === "true";
  if (field.dataset.type === "json" || field.dataset.type === "lines") return JSON.parse(value);
  return value;
}

function formParams(form) {
  return Object.fromEntries([...form.elements]
    .filter((field) => field.name && !field.disabled)
    .map((field) => [field.name, convertField(field)]));
}

async function checkReady() {
  const badge = document.querySelector("#connection-status");
  try {
    const response = await fetch("/ready");
    const payload = await response.json();
    if (!response.ok) throw new Error();
    badge.textContent = payload.status === "ready" ? "PostgreSQL sẵn sàng" : "Preview Mode";
    badge.className = `badge ${payload.status === "ready" ? "text-bg-success" : "text-bg-warning"}`;
  } catch {
    badge.textContent = "Database chưa sẵn sàng";
    badge.className = "badge text-bg-danger";
  }
}

document.querySelectorAll(".operation-form").forEach((form) => form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector("button");
  const originalLabel = button.textContent;
  let params;
  try { params = formParams(form); } catch { showNotice("Trường JSON phải có định dạng hợp lệ.", "warning"); return; }
  button.disabled = true;
  button.textContent = "Đang gửi…";
  clearResults("Đang thực thi operation…");
  try {
    const response = await fetch(`/api/operations/${form.dataset.operation}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ params }) });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail?.message || "Không thể thực thi operation");
    showNotice(`Đã thực thi ${payload.operation}.`, "success");
    renderRows(payload.rows);
  } catch (error) {
    clearResults("Không có kết quả do operation gặp lỗi.");
    showNotice(error.message, "warning");
  } finally { button.disabled = false; button.textContent = originalLabel; }
}));

checkReady();
