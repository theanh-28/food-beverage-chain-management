// Trang SQL status hiển thị metadata và kết quả operation, không tự suy diễn nghiệp vụ.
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
  cell.textContent =
    value == null
      ? ""
      : typeof value === "object"
        ? JSON.stringify(value)
        : String(value);
  row.append(cell);
}

function renderRows(rows) {
  clearResults();
  if (!rows.length) {
    emptyState.textContent = "Operation đã chạy nhưng không trả dòng dữ liệu.";
    return;
  }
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
  // Chuyển đổi theo kiểu Registry đã gắn vào biểu mẫu; giá trị rỗng là NULL tường minh.
  const value = field.value.trim();
  if (value === "") return null;
  if (field.dataset.type === "integer") {
    if (!/^-?\d+$/.test(value)) {
      throw new Error("Số nguyên chỉ gồm chữ số và dấu trừ ở đầu.");
    }
    const integer = Number(value);
    if (!Number.isSafeInteger(integer)) {
      throw new Error("Số nguyên vượt quá miền giá trị an toàn.");
    }
    return integer;
  }
  if (field.dataset.type === "decimal") return value;
  if (field.dataset.type === "boolean") {
    if (value !== "true" && value !== "false")
      throw new Error("Boolean phải là true hoặc false");
    return value === "true";
  }
  if (field.dataset.type === "json" || field.dataset.type === "lines") {
    try {
      return JSON.parse(value);
    } catch {
      throw new Error("JSON không hợp lệ.");
    }
  }
  return value;
}

function formParams(form) {
  // Bỏ qua các trường đang bị vô hiệu hóa để không gửi tham số ngoài biểu mẫu đang hoạt động.
  return Object.fromEntries(
    [...form.elements]
      .filter((field) => field.name && !field.disabled)
      .map((field) => [field.name, convertField(field)]),
  );
}

async function checkReady() {
  const badge = document.querySelector("#connection-status");
  try {
    const response = await fetch("/ready");
    const payload = await response.json();
    if (!response.ok) throw new Error();
    badge.textContent =
      payload.status === "ready" ? "PostgreSQL sẵn sàng" : "Preview Mode";
    badge.className = `badge ${payload.status === "ready" ? "text-bg-success" : "text-bg-warning"}`;
  } catch {
    badge.textContent = "Database chưa sẵn sàng";
    badge.className = "badge text-bg-danger";
  }
}

document.querySelectorAll(".operation-form").forEach((form) =>
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    const originalLabel = button.textContent;
    let params;
    try {
      params = formParams(form);
    } catch (error) {
      clearResults("Dữ liệu nhập không hợp lệ.");
      showNotice(
        error.message || "Trường JSON phải có định dạng hợp lệ.",
        "warning",
      );
      return;
    }
    button.disabled = true;
    button.textContent = "Đang gửi…";
    clearResults("Đang thực thi operation…");
    try {
      const response = await fetch(
        `/api/operations/${form.dataset.operation}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ params }),
        },
      );
      const payload = await response.json();
      if (!response.ok)
        throw new Error(
          payload.detail?.message || "Không thể thực thi operation",
        );
      showNotice(`Đã thực thi ${payload.operation}.`, "success");
      renderRows(payload.rows);
    } catch (error) {
      clearResults("Không có kết quả do operation gặp lỗi.");
      showNotice(error.message, "warning");
    } finally {
      button.disabled = false;
      button.textContent = originalLabel;
    }
  }),
);

checkReady();

async function setupOperationPicker() {
  const picker = document.querySelector("#operation-picker");
  if (!picker) return;
  let status;
  try {
    const response = await fetch("/api/system/status");
    if (!response.ok) throw new Error("Không tải được metadata operation.");
    status = await response.json();
  } catch (error) {
    showNotice(error.message, "danger");
    return;
  }
  const form = document.querySelector("#generated-operation-form");
  const fields = document.querySelector("#generated-fields");
  picker.addEventListener("change", () => {
    const operation = status.operations.find(
      (item) => item.id === picker.value,
    );
    fields.replaceChildren();
    if (!operation) {
      form.classList.add("d-none");
      return;
    }
    form.dataset.operation = operation.id;
    operation.params.forEach((spec) => {
      const wrapper = document.createElement("div");
      wrapper.className = "col-md-4";
      const label = document.createElement("label");
      label.className = "form-label";
      label.textContent = `${spec.name}${spec.required ? " *" : ""}`;
      const input = document.createElement(
        spec.type === "json" || spec.type === "lines" ? "textarea" : "input",
      );
      input.className = "form-control";
      input.name = spec.name;
      input.dataset.type = spec.type;
      input.required = spec.required;
      input.placeholder = spec.type;
      wrapper.append(label, input);
      fields.append(wrapper);
    });
    form.classList.remove("d-none");
  });
}

setupOperationPicker();
