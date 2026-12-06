// Trạng thái hiện tại của trang. busy ngăn gửi nhiều thao tác ghi cùng lúc.
// request đánh dấu lần tải dữ liệu mới nhất, tránh phản hồi đến muộn ghi đè lựa chọn.
const api = window.businessApi;
const page = document.body.dataset.page;
const $ = (selector) => document.querySelector(selector);
const state = {
  branches: [],
  employees: [],
  suppliers: [],
  ingredients: [],
  products: [],
  order: null,
  editor: null,
  busy: false,
  request: 0,
};
// Các hàm tạo phần tử DOM và bảng dùng textContent để dữ liệu từ SQL chỉ hiển thị dạng văn bản thuần.
function node(tag, text = "", className = "") {
  const item = document.createElement(tag);
  item.textContent = text == null ? "" : String(text);
  item.className = className;
  return item;
}
function options(select, rows, key, name, placeholder = "Tất cả") {
  const old = select.value;
  select.replaceChildren(new Option(placeholder, ""));
  rows.forEach((row) =>
    select.add(new Option(`${row[key]} — ${row[name]}`, row[key])),
  );
  select.value = old;
}
function table(target, headings, rows, actions = []) {
  target.replaceChildren();
  if (!rows.length) {
    target.append(node("p", "Chưa có dữ liệu phù hợp.", "text-muted p-3 mb-0"));
    return;
  }
  const wrap = node("div", "", "table-responsive"),
    grid = node("table", "", "table table-hover align-middle mb-0"),
    head = node("thead"),
    hrow = node("tr"),
    body = node("tbody");
  headings.forEach(([label]) => hrow.append(node("th", label)));
  if (actions.length) hrow.append(node("th", "Thao tác"));
  head.append(hrow);
  rows.forEach((record) => {
    const tr = node("tr");
    headings.forEach(([, value]) => tr.append(node("td", value(record))));
    if (actions.length) {
      const td = node("td");
      actions.forEach(([label, handler]) => {
        const button = node(
          "button",
          label,
          "btn btn-sm btn-outline-primary me-2",
        );
        button.type = "button";
        button.addEventListener("click", () => handler(record));
        td.append(button);
      });
      tr.append(td);
    }
    body.append(tr);
  });
  grid.append(head, body);
  wrap.append(grid);
  target.append(wrap);
}
function field(
  name,
  label,
  value = "",
  choices = null,
  required = false,
  type = "text",
) {
  const wrap = node("div", "", "col-md-6"),
    caption = node("label", label, "form-label"),
    input = choices
      ? node("select", "", "form-select")
      : node("input", "", "form-control");
  input.name = name;
  input.required = required;
  if (choices) {
    choices.forEach(([code, text]) => input.add(new Option(text, code)));
    input.value = value ?? "";
  } else {
    input.type = type;
    input.value = value ?? "";
  }
  wrap.append(caption, input);
  return wrap;
}
function choice(rows, id, label) {
  return [
    ["", "Chọn…"],
    ...rows.map((row) => [row[id], `${row[id]} — ${row[label]}`]),
  ];
}
function formValues(form) {
  return Object.fromEntries(new FormData(form));
}
// datetime-local không mang thông tin múi giờ. Giá trị mặc định và dữ liệu gửi đi dùng giờ Việt Nam,
// không phụ thuộc múi giờ của máy chạy trình duyệt.
function vietnamNow() {
  return new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Ho_Chi_Minh",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  })
    .format(new Date())
    .replace(" ", "T");
}
function vietnamTimestamp(value) {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value))
    throw new Error("Thời điểm nhập không hợp lệ.");
  const date = new Date(`${value}:00+07:00`);
  if (
    Number.isNaN(date.getTime()) ||
    new Intl.DateTimeFormat("sv-SE", {
      timeZone: "Asia/Ho_Chi_Minh",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .format(date)
      .replace(" ", "T") !== value
  )
    throw new Error("Thời điểm nhập không hợp lệ.");
  return `${value}:00+07:00`;
}
function closeEditor() {
  state.editor = null;
  $("#workflow-editor").classList.add("d-none");
}
function draftCustomer(input) {
  // Chỉ đơn giao hàng cần ba trường; trim ngăn giá trị toàn khoảng trắng.
  if (input.sales_channel !== "GIAO_HANG") return null;
  const name = input.customer_name?.trim(),
    phone = input.customer_phone?.trim(),
    delivery_address = input.delivery_address?.trim();
  if (!name || !phone || !delivery_address)
    throw new Error("Đơn giao hàng cần tên, số điện thoại và địa chỉ giao.");
  return { name, phone, delivery_address };
}
function toggleDraftCustomer() {
  // Tắt bắt buộc nhập và vô hiệu hóa cho kênh khác để trường ẩn không cản việc gửi biểu mẫu.
  const delivery =
    $("#draft-form").elements.sales_channel.value === "GIAO_HANG";
  $("#draft-customer").classList.toggle("d-none", !delivery);
  for (const input of $("#draft-customer").querySelectorAll("input")) {
    input.required = delivery;
    input.disabled = !delivery;
  }
}
function open(kind, record = null) {
  if (!api.isReady() || state.busy) return;
  // Lưu mã đơn và số dòng tại thời điểm mở biểu mẫu.
  // Việc chọn đơn khác sau đó không được thay đổi đích của thao tác thanh toán, sửa đơn hoặc sửa dòng.
  state.editor = {
    kind,
    record,
    orderId: ["line", "order", "payment"].includes(kind)
      ? state.order?.order_id
      : null,
    lineNo: kind === "line" ? record?.line_no : null,
  };
  const fields = $("#workflow-fields"),
    lines = $("#workflow-lines");
  fields.replaceChildren();
  lines.replaceChildren();
  $("#workflow-title").textContent = {
    supplier: "Nhà cung cấp",
    receipt: "Phiếu nhập",
    threshold: "Ngưỡng tồn",
    line: "Dòng đơn",
    order: "Khách hàng và giảm giá",
    payment: "Thanh toán",
  }[kind];
  const add = (...args) => fields.append(field(...args));
  const v = (key) => record?.[key] ?? "";
  if (kind === "supplier") {
    add("supplier_id", "Mã nhà cung cấp", v("supplier_id"), null, true);
    add("name", "Tên", v("name"), null, !record);
    add("phone", "Điện thoại", v("phone"), null, !record, "tel");
    add("email", "Email", v("email"));
    add("address", "Địa chỉ", v("address"), null, !record);
    add("status", "Trạng thái", v("status") || "HOP_TAC", [
      ["HOP_TAC", "Hợp tác"],
      ["NGUNG_HOP_TAC", "Ngừng hợp tác"],
    ]);
    if (record) fields.querySelector('[name="supplier_id"]').readOnly = true;
  }
  if (kind === "receipt") {
    add(
      "supplier_id",
      "Nhà cung cấp",
      "",
      choice(state.suppliers, "supplier_id", "name"),
      true,
    );
    add(
      "branch_id",
      "Chi nhánh",
      "",
      choice(state.branches, "branch_id", "name"),
      true,
    );
    add(
      "employee_id",
      "Nhân viên",
      "",
      choice(state.employees, "employee_id", "name"),
      true,
    );
    add(
      "received_at",
      "Thời điểm nhập (giờ Việt Nam)",
      vietnamNow(),
      null,
      true,
      "datetime-local",
    );
    add("note", "Ghi chú");
    addLine("receipt");
    const more = node("button", "Thêm dòng", "btn btn-outline-primary");
    more.type = "button";
    more.addEventListener("click", () => addLine("receipt"));
    lines.append(more);
  }
  if (kind === "threshold") {
    add(
      "branch_id",
      "Chi nhánh",
      v("branch_id"),
      choice(state.branches, "branch_id", "name"),
      true,
    );
    add(
      "ingredient_id",
      "Nguyên liệu",
      v("ingredient_id"),
      choice(state.ingredients, "ingredient_id", "name"),
      true,
    );
    add("minimum_threshold", "Ngưỡng", v("minimum_threshold"), null, true);
  }
  if (kind === "line") {
    if (!record) {
      add(
        "product_id",
        "Sản phẩm",
        "",
        choice(
          state.products.filter((p) => p.status === "DANG_BAN"),
          "product_id",
          "name",
        ),
        true,
      );
      add("parent_line", "Dòng món chính (chỉ topping)", "", [
        ["", "Không có"],
        ...(state.order?.lines || [])
          .filter((line) => !line.parent_line)
          .map((line) => [
            String(line.line_no),
            `${line.line_no} — ${line.product_name}`,
          ]),
      ]);
    }
    add("quantity", "Số lượng", v("quantity") || "1", null, true, "number");
    add("note", "Ghi chú", v("note"));
  }
  if (kind === "order") {
    add("sales_channel", "Kênh bán", state.order?.sales_channel, [
      ["TAI_CHO", "Tại chỗ"],
      ["MANG_DI", "Mang đi"],
      ["GIAO_HANG", "Giao hàng"],
    ]);
    add("discount_type", "Loại giảm", state.order?.discount_type, [
      ["KHONG_GIAM", "Không giảm"],
      ["PHAN_TRAM", "Phần trăm"],
      ["SO_TIEN", "Số tiền"],
    ]);
    add("discount_value", "Giá trị giảm", state.order?.discount_value || "0");
    add("customer_name", "Tên khách", state.order?.customer?.name || "");
    add(
      "customer_phone",
      "Số điện thoại khách",
      state.order?.customer?.phone || "",
    );
    add(
      "delivery_address",
      "Địa chỉ giao",
      state.order?.customer?.delivery_address || "",
    );
  }
  if (kind === "payment") {
    add("payment_method", "Phương thức", "TIEN_MAT", [
      ["TIEN_MAT", "Tiền mặt"],
      ["CHUYEN_KHOAN", "Chuyển khoản"],
    ]);
    add("reference", "Mã tham chiếu");
  }
  $("#workflow-editor").classList.remove("d-none");
  $("#workflow-editor").scrollIntoView({ behavior: "smooth" });
}
function addLine(kind) {
  const wrap = $("#workflow-lines"),
    row = node("div", "", "row g-2 align-items-end mb-2 receipt-line");
  row.append(
    field(
      "ingredient_id",
      "Nguyên liệu",
      "",
      choice(state.ingredients, "ingredient_id", "name"),
      true,
    ),
    field("quantity", "Số lượng", "", null, true),
    field("unit_price", "Đơn giá", "", null, true),
  );
  const col = node("div", "", "col-12"),
    remove = node("button", "Bỏ dòng", "btn btn-sm btn-outline-danger");
  remove.type = "button";
  remove.addEventListener("click", () => row.remove());
  col.append(remove);
  row.append(col);
  wrap.prepend(row);
}
async function save(event) {
  // Dữ liệu gửi đi được dựng theo hợp đồng tham số của từng operation, thay vì gửi toàn bộ FormData.
  // Nếu lưu thất bại, giữ biểu mẫu để người dùng chỉnh sửa; nếu đã lưu nhưng tải lại thất bại, thông báo lỗi riêng.
  event.preventDefault();
  if (state.busy || !api.isReady()) return;
  const editor = state.editor;
  if (
    !editor ||
    (["line", "order", "payment"].includes(editor.kind) &&
      (!editor.orderId ||
        editor.orderId !== state.order?.order_id ||
        (editor.kind === "line" &&
          editor.record &&
          editor.lineNo !== editor.record.line_no)))
  ) {
    api.message("Editor is no longer valid.", "danger");
    return;
  }
  const { kind, record, orderId, lineNo } = editor,
    input = formValues(event.currentTarget);
  let id, params;
  try {
    if (kind === "supplier") {
      id = "inventory.save_supplier";
      const supplier = {
        supplier_id: record?.supplier_id || input.supplier_id,
      };
      for (const key of ["name", "phone", "email", "address", "status"])
        if (!record || String(record[key] ?? "") !== input[key])
          supplier[key] = input[key] || (key === "email" ? null : input[key]);
      params = { supplier };
    }
    if (kind === "receipt") {
      id = "inventory.create_receipt";
      const rows = [
        ...$("#workflow-lines").querySelectorAll(".receipt-line"),
      ].map((row) => ({
        ingredient_id: row.querySelector('[name="ingredient_id"]').value,
        quantity: api.decimal(
          row.querySelector('[name="quantity"]').value,
          3,
          14,
        ),
        unit_price: api.decimal(
          row.querySelector('[name="unit_price"]').value,
          2,
          14,
        ),
      }));
      if (
        !rows.length ||
        new Set(rows.map((row) => row.ingredient_id)).size !== rows.length
      )
        throw new Error("Phiếu cần nguyên liệu không trùng lặp.");
      params = {
        receipt: {
          supplier_id: input.supplier_id,
          branch_id: input.branch_id,
          employee_id: input.employee_id,
          received_at: vietnamTimestamp(input.received_at),
          note: input.note || null,
        },
        lines: rows,
      };
    }
    if (kind === "threshold") {
      id = "inventory.update_threshold";
      params = {
        branch_id: input.branch_id,
        ingredient_id: input.ingredient_id,
        minimum_threshold: input.minimum_threshold,
      };
    }
    if (kind === "line") {
      const quantity = Number(input.quantity);
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > 2147483647)
        throw new Error("Số lượng phải là integer dương trong miền int4.");
      id = record ? "sales.update_line" : "sales.add_line";
      params = record
        ? {
            order_id: orderId,
            line_no: lineNo,
            quantity,
            note: input.note || null,
          }
        : {
            order_id: orderId,
            product_id: input.product_id,
            quantity,
            parent_line: input.parent_line ? Number(input.parent_line) : null,
            note: input.note || null,
          };
    }
    if (kind === "order") {
      id = "sales.update_order";
      params = {
        order_id: orderId,
        sales_channel: input.sales_channel,
        discount_type: input.discount_type,
        discount_value: input.discount_value,
        customer: {
          name: input.customer_name || null,
          phone: input.customer_phone || null,
          delivery_address: input.delivery_address || null,
        },
      };
    }
    if (kind === "payment") {
      id = "sales.pay_order";
      params = {
        order_id: orderId,
        payment_method: input.payment_method,
        reference: input.reference || null,
      };
    }
    state.busy = true;
    const button = event.currentTarget.querySelector('[type="submit"]');
    button.disabled = true;
    button.textContent = "Đang lưu…";
    try {
      await api.call(id, params);
      if (state.editor === editor) closeEditor();
      api.message("Đã lưu. Đang đọc lại dữ liệu chính thức…", "success");
      try {
        await refreshAfter(kind, orderId);
        api.message("Đã lưu và tải lại dữ liệu.", "success");
      } catch (error) {
        api.message(
          `Đã lưu, nhưng tải lại thất bại: ${error.message}`,
          "warning",
        );
      }
    } finally {
      state.busy = false;
      button.disabled = false;
      button.textContent = "Lưu";
    }
  } catch (error) {
    api.message(error.message, "danger");
  }
}
async function refreshAfter(kind, orderId = null) {
  // Đọc lại dữ liệu chính thức từ SQL sau thao tác ghi; trạng thái DOM không phải nguồn dữ liệu.
  if (page === "inventory") {
    if (kind === "supplier") await loadSuppliers();
    else if (kind === "receipt") await loadReceipts();
    else await loadStock();
  } else {
    await loadOrders();
    if (state.order && (!orderId || state.order.order_id === orderId))
      await showOrder(state.order.order_id);
  }
}
async function loadShared() {
  const [branches, employees, products, ingredients] = await Promise.all([
    api.call("hr.list_branches"),
    api.call("hr.list_employees"),
    api.call("inventory.list_products"),
    api.call("inventory.list_ingredients"),
  ]);
  Object.assign(state, { branches, employees, products, ingredients });
  for (const id of [
    "receipt-branch",
    "stock-branch",
    "draft-branch",
    "order-branch",
    "analytics-branch",
  ])
    if ($(`#${id}`))
      options(
        $(`#${id}`),
        branches,
        "branch_id",
        "name",
        id === "draft-branch" ? "Chọn chi nhánh" : "Tất cả",
      );
  if ($("#draft-employee"))
    options(
      $("#draft-employee"),
      employees,
      "employee_id",
      "name",
      "Chọn nhân viên",
    );
}
async function loadSuppliers() {
  const rows = await api.call("inventory.list_suppliers");
  state.suppliers = rows;
  table(
    $("#supplier-list"),
    [
      ["Mã", (r) => r.supplier_id],
      ["Tên", (r) => r.name],
      ["Điện thoại", (r) => r.phone],
      ["Email", (r) => r.email],
      ["Địa chỉ", (r) => r.address],
      ["Trạng thái", (r) => r.status],
    ],
    rows,
    [["Sửa", (r) => open("supplier", r)]],
  );
}
async function loadReceipts() {
  const token = ++state.request;
  const rows = await api.call("inventory.list_receipts", {
    branch_id: $("#receipt-branch").value || null,
    date_from: $("#receipt-from").value || null,
    date_to: $("#receipt-to").value || null,
  });
  if (token !== state.request) return;
  table(
    $("#receipt-list"),
    [
      ["Mã phiếu", (r) => r.receipt_id],
      ["Ngày nhập", (r) => r.received_at],
      ["Chi nhánh", (r) => r.branch_id],
      ["Nhà cung cấp", (r) => r.supplier_id],
    ],
    rows,
    [
      [
        "Chi tiết",
        async (r) => {
          try {
            const detail = (
              await api.call("inventory.receipt_detail", {
                receipt_id: r.receipt_id,
              })
            )[0];
            table(
              $("#receipt-detail"),
              [
                ["Nguyên liệu", (line) => line.ingredient_name],
                ["Số lượng", (line) => line.quantity],
                ["Đơn vị", (line) => line.unit],
                ["Đơn giá", (line) => api.money(line.unit_price)],
              ],
              detail.lines || [],
            );
          } catch (error) {
            api.message(error.message, "danger");
          }
        },
      ],
    ],
  );
}
async function loadStock() {
  const branch_id = $("#stock-branch").value || null,
    token = ++state.request;
  const [stock, low] = await Promise.all([
    api.call("inventory.list_stock", { branch_id }),
    api.call("inventory.low_stock", { branch_id }),
  ]);
  if (token !== state.request) return;
  const columns = [
    ["Chi nhánh", (r) => r.branch_id],
    ["Nguyên liệu", (r) => r.ingredient_id],
    ["Nhập", (r) => r.quantity_received],
    ["Tiêu hao", (r) => r.quantity_consumed],
    ["Tồn", (r) => r.quantity_remaining],
    ["Đơn vị", (r) => r.unit],
    ["Ngưỡng", (r) => r.minimum_threshold],
  ];
  table($("#stock-list"), columns, stock, [
    ["Sửa ngưỡng", (r) => open("threshold", r)],
  ]);
  table($("#low-list"), columns, low);
}
async function loadOrders() {
  // Mã lượt tải loại kết quả cũ nếu người dùng đổi bộ lọc trong lúc API đang trả.
  const token = ++state.request;
  const rows = await api.call("sales.list_orders", {
    branch_id: $("#order-branch").value || null,
    date_from: $("#order-from").value || null,
    date_to: $("#order-to").value || null,
    status: $("#order-status").value || null,
  });
  if (token !== state.request) return;
  table(
    $("#order-list"),
    [
      ["Mã đơn", (r) => r.order_id],
      ["Ngày", (r) => r.created_at],
      ["Chi nhánh", (r) => r.branch_id],
      ["Trạng thái", (r) => r.order_status],
      ["Thanh toán", (r) => r.payment_status],
    ],
    rows,
    [["Chi tiết", (r) => showOrder(r.order_id)]],
  );
}
async function showOrder(id, allowBusy = false) {
  // Đóng biểu mẫu sửa của đơn trước khi đổi lựa chọn, kể cả khi chi tiết về muộn.
  if (state.busy && !allowBusy && state.order?.order_id !== id) return;
  if (state.order?.order_id !== id) closeEditor();
  const token = ++state.request;
  const rows = await api.call("sales.order_detail", { order_id: id });
  if (token !== state.request) return;
  if (state.order?.order_id !== id) closeEditor();
  const order = rows[0];
  state.order = order;
  $("#order-panel").classList.remove("d-none");
  $("#order-title").textContent = `Đơn ${id}`;
  $("#order-summary").replaceChildren(
    node(
      "p",
      `Trạng thái: ${order.order_status} · Thanh toán: ${order.payment_status} · Tiền hàng: ${api.money(order.merchandise_amount)} · Giảm: ${api.money(order.actual_discount)} · Phải trả: ${api.money(order.amount_due)}`,
    ),
  );
  table(
    $("#order-lines"),
    [
      ["Dòng", (r) => r.line_no],
      ["Món", (r) => r.product_name],
      ["Số lượng", (r) => r.quantity],
      ["Đơn giá", (r) => api.money(r.unit_price)],
      ["Ghi chú", (r) => r.note],
    ],
    order.lines || [],
    order.order_status === "NHAP"
      ? [
          ["Sửa", (r) => open("line", r)],
          [
            "Xóa",
            (r) =>
              mutate("sales.delete_line", { order_id: id, line_no: r.line_no }),
          ],
        ]
      : [],
  );
  renderOrderActions(order);
}
async function mutate(id, params) {
  // Định danh trong params đã được chốt tại thao tác; busy ngăn bấm lặp.
  if (state.busy || !api.isReady()) return;
  state.busy = true;
  try {
    await api.call(id, params);
    await loadOrders();
    if (state.order?.order_id === params.order_id)
      await showOrder(params.order_id);
    api.message("Đã lưu và đọc lại dữ liệu.", "success");
  } catch (error) {
    api.message(error.message, "danger");
  } finally {
    state.busy = false;
  }
}
function renderOrderActions(order) {
  // SQL kiểm tra quy tắc chuyển trạng thái ở lớp cuối cùng; giao diện chỉ ẩn nút không phù hợp để minh họa rõ hơn.
  const area = $("#order-actions");
  area.replaceChildren();
  const action = (label, handler) => {
    const button = node(
      "button",
      label,
      "btn btn-outline-primary me-2 mb-2 mutation",
    );
    button.type = "button";
    button.addEventListener("click", handler);
    area.append(button);
  };
  if (order.order_status === "NHAP") {
    action("Thêm món / topping", () => open("line"));
    action("Sửa khách và giảm giá", () => open("order"));
    action("Xác nhận", () =>
      mutate("sales.confirm_order", {
        order_id: order.order_id,
        employee_id: order.employee_id,
      }),
    );
    action("Hủy", () =>
      mutate("sales.change_status", {
        order_id: order.order_id,
        status: "HUY",
        employee_id: order.employee_id,
      }),
    );
  }
  if (order.order_status === "DA_XAC_NHAN") {
    if (order.payment_status !== "DA_THANH_TOAN") {
      action("Thanh toán", () => open("payment"));
      action("Hủy", () =>
        mutate("sales.change_status", {
          order_id: order.order_id,
          status: "HUY",
          employee_id: order.employee_id,
        }),
      );
    } else
      action("Chế biến", () =>
        mutate("sales.change_status", {
          order_id: order.order_id,
          status: "DANG_CHE_BIEN",
          employee_id: order.employee_id,
        }),
      );
  }
  if (order.order_status === "DANG_CHE_BIEN")
    action("Hoàn tất", () =>
      mutate("sales.change_status", {
        order_id: order.order_id,
        status: "HOAN_TAT",
        employee_id: order.employee_id,
      }),
    );
}
async function loadAnalytics() {
  const branch_id = $("#analytics-branch").value || null,
    date_from = $("#analytics-from").value || null,
    date_to = $("#analytics-to").value || null,
    token = ++state.request;
  const dashboard = (
    await api.call("analytics.dashboard", { branch_id, date_from, date_to })
  )[0];
  if (token !== state.request) return;
  const metrics = $("#dashboard-metrics");
  metrics.replaceChildren();
  for (const [label, value] of [
    ["Doanh thu", api.money(dashboard.revenue)],
    ["Số đơn", dashboard.order_count],
    ["Dưới ngưỡng", dashboard.low_stock_count],
    ["Bán chạy", dashboard.top_product_name || "—"],
  ]) {
    const col = node("div", "", "col-sm-6 col-lg-3"),
      card = node("div", "", "card metric p-3 h-100");
    card.append(node("small", label), node("strong", value, "h5 mb-0"));
    col.append(card);
    metrics.append(col);
  }
  if (page !== "analytics") return;
  const [revenue, top, flow] = await Promise.all([
    api.call("analytics.revenue", {
      branch_id,
      date_from: date_from || "2000-01-01",
      date_to: date_to || "2099-12-31",
      group_by: $("#revenue-group").value,
    }),
    api.call("analytics.top_products", { branch_id, date_from, date_to }),
    api.call("analytics.inventory_flow", { branch_id, date_from, date_to }),
  ]);
  if (token !== state.request) return;
  table(
    $("#revenue-list"),
    [
      ["Ngày", (r) => r.period],
      ["Chi nhánh", (r) => r.branch_id],
      ["Kênh", (r) => r.sales_channel],
      ["Doanh thu", (r) => api.money(r.revenue)],
    ],
    revenue,
  );
  table(
    $("#top-list"),
    [
      ["Mã", (r) => r.product_id],
      ["Tên", (r) => r.product_name],
      ["Số lượng", (r) => r.quantity_sold],
      ["Tiền hàng", (r) => api.money(r.merchandise_amount)],
    ],
    top,
  );
  table(
    $("#flow-list"),
    [
      ["Nguyên liệu", (r) => r.ingredient_id],
      ["Nhập", (r) => r.received],
      ["Tiêu hao", (r) => r.consumed],
      ["Tồn", (r) => r.remaining],
      ["Đơn vị", (r) => r.unit],
    ],
    flow,
  );
}
document.querySelectorAll("[data-section]").forEach((button) =>
  button.addEventListener("click", () => {
    state.request++;
    document
      .querySelectorAll("[data-section]")
      .forEach((item) => item.classList.toggle("active", item === button));
    for (const section of ["suppliers", "receipts", "stock"])
      $(`#${section}`).classList.toggle(
        "d-none",
        section !== button.dataset.section,
      );
  }),
);
document.querySelectorAll("[data-action]").forEach((button) =>
  button.addEventListener("click", () => {
    const action = button.dataset.action;
    if (action === "new-supplier") open("supplier");
    if (action === "new-receipt") open("receipt");
    if (action === "refresh-receipts")
      loadReceipts().catch((error) => api.message(error.message, "danger"));
    if (action === "refresh-stock")
      loadStock().catch((error) => api.message(error.message, "danger"));
    if (action === "refresh-orders")
      loadOrders().catch((error) => api.message(error.message, "danger"));
    if (action === "refresh-analytics")
      loadAnalytics().catch((error) => api.message(error.message, "danger"));
    if (action === "close-editor") closeEditor();
  }),
);
$("#workflow-form").addEventListener("submit", save);
if ($("#draft-form")) {
  $("#draft-form").elements.sales_channel.addEventListener(
    "change",
    toggleDraftCustomer,
  );
  toggleDraftCustomer();
}
if ($("#draft-form"))
  $("#draft-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (state.busy || !api.isReady()) return;
    state.busy = true;
    const button = event.currentTarget.querySelector("button");
    button.disabled = true;
    try {
      const input = formValues(event.currentTarget);
      const rows = await api.call("sales.create_draft", {
        branch_id: input.branch_id,
        employee_id: input.employee_id,
        sales_channel: input.sales_channel,
        customer: draftCustomer(input),
      });
      await loadOrders();
      await showOrder(rows[0].order_id, true);
      api.message("Đã tạo đơn nháp.", "success");
    } catch (error) {
      api.message(error.message, "danger");
    } finally {
      button.disabled = false;
      state.busy = false;
    }
  });
for (const id of [
  "stock-branch",
  "order-branch",
  "order-status",
  "analytics-branch",
  "revenue-group",
])
  if ($(`#${id}`))
    $(`#${id}`).addEventListener("change", () => {
      const refresh =
        page === "inventory"
          ? loadStock
          : page === "analytics" || page === "dashboard"
            ? loadAnalytics
            : loadOrders;
      refresh().catch((error) => api.message(error.message, "danger"));
    });
document.querySelectorAll(".mutation").forEach((button) => {
  button.disabled = true;
});
api.checkReady().then(async (ready) => {
  document.querySelectorAll(".mutation").forEach((button) => {
    button.disabled = !ready;
  });
  if (!ready) return;
  try {
    await loadShared();
    if (page === "inventory") {
      await loadSuppliers();
      await loadReceipts();
      await loadStock();
    }
    if (page === "sales" || page === "orders") await loadOrders();
    if (page === "dashboard" || page === "analytics") await loadAnalytics();
  } catch (error) {
    api.message(error.message, "danger");
  }
});
