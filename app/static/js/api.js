// Cổng API chung của các trang nghiệp vụ. /ready phải xác nhận PostgreSQL và
// object SQL trước khi giao diện cho phép thao tác ghi.
window.businessApi = (() => {
  let ready = false;
  const notice = document.querySelector("#notice");
  function message(text, kind = "info") {
    notice.textContent = text;
    notice.className = `alert alert-${kind}`;
  }
  async function checkReady() {
    const badge = document.querySelector("#connection-status");
    try {
      const response = await fetch("/ready");
      const data = await response.json();
      ready = response.ok && data.status === "ready";
      badge.textContent = ready
        ? "PostgreSQL sẵn sàng"
        : data.status === "preview"
          ? "Preview Mode"
          : "Database chưa sẵn sàng";
      badge.className = `badge text-bg-${ready ? "success" : data.status === "preview" ? "warning" : "danger"}`;
    } catch {
      ready = false;
      badge.textContent = "Database chưa sẵn sàng";
      badge.className = "badge text-bg-danger";
    }
    return ready;
  }
  async function call(id, params = {}) {
    // Chỉ gửi mã operation và dữ liệu theo Registry; SQL là nguồn dữ liệu chính thức.
    if (!ready)
      throw new Error("Database chưa sẵn sàng; không thể gửi thao tác.");
    const response = await fetch(`/api/operations/${encodeURIComponent(id)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ params }),
    });
    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error("API trả dữ liệu không hợp lệ.");
    }
    if (!response.ok)
      throw new Error(data.detail?.message || `API lỗi ${response.status}`);
    return data.rows;
  }
  function decimal(value, digits, max) {
    // Kiểm tra chuyển đổi qua lại chuỗi và số trước khi dùng JSON number để không mất độ chính xác của Decimal.
    const raw = String(value).trim();
    if (!/^(0|[1-9]\d*)(\.\d+)?$/.test(raw))
      throw new Error("Giá trị thập phân không hợp lệ.");
    const [whole, fraction = ""] = raw.split(".");
    if (fraction.length > digits || whole.length > max - digits)
      throw new Error("Giá trị vượt giới hạn cột hoặc độ chính xác.");
    const number = Number(raw);
    const canonical =
      `${whole}${fraction ? `.${fraction.replace(/0+$/, "")}` : ""}`.replace(
        /\.$/,
        "",
      );
    if (!Number.isFinite(number) || String(number) !== canonical)
      throw new Error("Giá trị không thể round-trip dưới dạng JSON number.");
    return number;
  }
  function money(value) {
    // API trả Decimal dưới dạng chuỗi; định dạng hiển thị không đổi giá trị gốc.
    if (value == null || value === "") return "—";
    const [whole, fraction] = String(value).split(".");
    return `${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ".")}${fraction === undefined ? "" : `,${fraction}`} ₫`;
  }
  return { call, checkReady, message, decimal, money, isReady: () => ready };
})();
