// Trạng thái và cấu hình trang nhân sự/sản phẩm. busy ngăn ghi lặp;
// serial và editorSerial ngăn phản hồi cũ ghi vào lựa chọn hoặc biểu mẫu sửa mới.
const api = window.businessApi;
const isHr = document.body.dataset.page === "employees";
const state = {
  branches: [],
  employees: [],
  products: [],
  ingredients: [],
  assignments: [],
  selected: null,
  editing: null,
  busy: false,
  serial: 0,
  editorSerial: 0,
};
const $ = (selector) => document.querySelector(selector);
const element = (tag, text, className) => {
  const node = document.createElement(tag);
  node.textContent = text == null ? "" : String(text);
  if (className) node.className = className;
  return node;
};
const labels = {
  HOAT_DONG: "Hoạt động",
  NGUNG_HOAT_DONG: "Ngừng hoạt động",
  DANG_LAM: "Đang làm",
  NGUNG_LAM: "Ngừng làm",
  DANG_BAN: "Đang bán",
  NGUNG_BAN: "Ngừng bán",
  DANG_DUNG: "Đang dùng",
  NGUNG_DUNG: "Ngừng dùng",
  DO_UONG: "Đồ uống",
  DO_AN_VAT: "Đồ ăn vặt",
  TOPPING: "Topping",
};
function selectOptions(node, rows, key, label, empty = "Tất cả") {
  const current = node.value;
  node.replaceChildren(new Option(empty, ""));
  rows.forEach((row) =>
    node.add(new Option(`${row[key]} — ${row[label]}`, row[key])),
  );
  node.value = current;
}
function render(container, columns, rows, actions = []) {
  // Dữ liệu trả từ SQL được đặt bằng textContent, không ghép HTML từ hàng dữ liệu.
  container.replaceChildren();
  if (!rows.length) {
    container.append(
      element("p", "Chưa có dữ liệu phù hợp.", "text-muted p-3 mb-0"),
    );
    return;
  }
  const wrapper = element("div", "", "table-responsive");
  const table = element("table", "", "table table-hover align-middle mb-0");
  const head = element("thead");
  const hrow = element("tr");
  columns.forEach(([label]) => hrow.append(element("th", label)));
  if (actions.length) hrow.append(element("th", "Thao tác"));
  head.append(hrow);
  const body = element("tbody");
  rows.forEach((item) => {
    const row = element("tr");
    columns.forEach(([, value]) => row.append(element("td", value(item))));
    if (actions.length) {
      const cell = element("td");
      actions.forEach(([label, run]) => {
        const button = element(
          "button",
          label,
          "btn btn-sm btn-outline-primary me-2",
        );
        button.type = "button";
        button.addEventListener("click", () => run(item));
        cell.append(button);
      });
      row.append(cell);
    }
    body.append(row);
  });
  table.append(head, body);
  wrapper.append(table);
  container.append(wrapper);
}
function formField(
  name,
  label,
  value = "",
  options = null,
  required = false,
  type = "text",
) {
  const wrap = element("div", "", "col-md-6");
  const caption = element("label", label, "form-label");
  const field = options
    ? element("select", "", "form-select")
    : element("input", "", "form-control");
  field.name = name;
  field.required = required;
  if (!options) {
    field.type = type;
    field.value = value ?? "";
  } else {
    options.forEach(([code, text]) => field.add(new Option(text, code)));
    field.value = value ?? "";
  }
  wrap.append(caption, field);
  return wrap;
}
const statusOptions = (values) =>
  values.map((code) => [code, labels[code] || code]);
function openEditor(kind, record = null) {
  // Mỗi biểu mẫu chỉnh sửa được dựng từ bản ghi đã chọn; dữ liệu người dùng chỉ gửi qua
  // operation Registry tương ứng khi lưu.
  if (!api.isReady() || state.busy) return;
  state.editorSerial++;
  state.editing = { kind, record };
  const fields = $("#editor-fields");
  fields.replaceChildren();
  $("#editor-extra").replaceChildren();
  $("#management-form")
    .querySelector("[type=submit]")
    .classList.remove("d-none");
  const add = (...args) => fields.append(formField(...args));
  const value = (key) => record?.[key] ?? "";
  $("#editor-title").textContent =
    `${record ? "Chỉnh sửa" : "Thêm"} ${kind === "branch" ? "chi nhánh" : kind === "employee" ? "nhân viên" : kind === "assignment" ? "phân công" : kind === "product" ? "sản phẩm" : kind === "ingredient" ? "nguyên liệu" : "công thức"}`;
  if (kind === "branch") {
    add("branch_id", "Mã chi nhánh", value("branch_id"), null, true);
    add("name", "Tên chi nhánh", value("name"), null, !record);
    add("address", "Địa chỉ", value("address"), null, !record);
    add("phone", "Điện thoại", value("phone"), null, !record, "tel");
    add(
      "opened_on",
      "Ngày khai trương",
      value("opened_on"),
      null,
      !record,
      "date",
    );
    add(
      "status",
      "Trạng thái",
      value("status") || "HOAT_DONG",
      statusOptions(["HOAT_DONG", "NGUNG_HOAT_DONG"]),
    );
    if (record)
      add("manager_id", "Người phụ trách", value("manager_id"), [
        ["", "Giữ nguyên"],
        ...state.employees.map((e) => [
          e.employee_id,
          `${e.employee_id} — ${e.name}`,
        ]),
      ]);
    else {
      const title = element(
        "h4",
        "Hồ sơ người phụ trách mới",
        "h6 col-12 mt-3",
      );
      fields.append(title);
      employeeFields(add, "manager_", null, true);
    }
  } else if (kind === "employee") employeeFields(add, "", record);
  else if (kind === "assignment") {
    add(
      "employee_id",
      "Nhân viên",
      value("employee_id"),
      state.employees.map((e) => [
        e.employee_id,
        `${e.employee_id} — ${e.name}`,
      ]),
      true,
    );
    add(
      "branch_id",
      "Chi nhánh",
      value("branch_id"),
      state.branches.map((b) => [b.branch_id, b.name]),
      true,
    );
    add("work_date", "Ngày", value("work_date"), null, true, "date");
    add("start_time", "Bắt đầu", value("start_time"), null, true, "time");
    add("end_time", "Kết thúc", value("end_time"), null, true, "time");
    add("task", "Nhiệm vụ", value("task"), null, true);
  } else if (kind === "product") {
    add("product_id", "Mã sản phẩm", value("product_id"), null, true);
    add("name", "Tên", value("name"), null, !record);
    add("size", "Kích cỡ", value("size"), null, !record);
    add(
      "type",
      "Loại",
      value("type") || "DO_UONG",
      statusOptions(["DO_UONG", "DO_AN_VAT", "TOPPING"]),
    );
    add("price", "Giá bán", value("price"), null, !record, "text");
    add("description", "Mô tả", value("description"));
    add(
      "status",
      "Trạng thái",
      value("status") || "DANG_BAN",
      statusOptions(["DANG_BAN", "NGUNG_BAN"]),
    );
  } else if (kind === "ingredient") {
    add("ingredient_id", "Mã nguyên liệu", value("ingredient_id"), null, true);
    add("name", "Tên", value("name"), null, !record);
    add("unit", "Đơn vị", value("unit"), null, !record);
    add("storage", "Bảo quản", value("storage"));
    add(
      "status",
      "Trạng thái",
      value("status") || "DANG_DUNG",
      statusOptions(["DANG_DUNG", "NGUNG_DUNG"]),
    );
  } else recipeEditor(record);
  if (record && kind !== "recipe") {
    const key = fields.querySelector(
      `[name=${kind === "branch" ? "branch_id" : kind === "employee" || kind === "assignment" ? "employee_id" : `${kind}_id`}]`,
    );
    if (key.tagName === "SELECT") key.disabled = true;
    else key.readOnly = true;
  }
  $("#editor").classList.remove("d-none");
  $("#editor").scrollIntoView({ behavior: "smooth" });
}
function employeeFields(add, prefix, record, manager = false) {
  const v = (key) => record?.[key] ?? "";
  add(`${prefix}employee_id`, "Mã nhân viên", v("employee_id"), null, true);
  add(`${prefix}name`, "Họ tên", v("name"), null, !record);
  add(`${prefix}phone`, "Điện thoại", v("phone"), null, !record, "tel");
  add(`${prefix}email`, "Email", v("email"), null, !record, "email");
  add(
    `${prefix}start_date`,
    "Ngày vào làm",
    v("start_date"),
    null,
    !record,
    "date",
  );
  add(
    `${prefix}status`,
    "Trạng thái",
    v("status") || "DANG_LAM",
    statusOptions(["DANG_LAM", "NGUNG_LAM"]),
  );
  add(`${prefix}role`, "Chức vụ", v("role"), null, !record);
  add(`${prefix}salary`, "Lương", v("salary"), null, !record);
  if (!manager) {
    add(
      `${prefix}branch_id`,
      "Chi nhánh",
      v("branch_id"),
      state.branches.map((b) => [b.branch_id, b.name]),
      true,
    );
    add(`${prefix}manager_id`, "Cấp trên", v("manager_id"), [
      ["", "Không có"],
      ...state.employees
        .filter((e) => e.employee_id !== v("employee_id"))
        .map((e) => [e.employee_id, `${e.employee_id} — ${e.name}`]),
    ]);
  }
}
function recipeEditor(record) {
  const extra = $("#editor-extra");
  const list = element("div");
  extra.append(list);
  const addLine = (line = {}) => {
    const row = element("div", "", "row g-2 align-items-end mb-2 recipe-row");
    const ingredient = formField(
      "ingredient_id",
      "Nguyên liệu",
      line.ingredient_id,
      state.ingredients.map((i) => [i.ingredient_id, `${i.name} (${i.unit})`]),
      true,
    );
    const quantity = formField(
      "quantity",
      "Định lượng",
      line.quantity,
      null,
      true,
    );
    const remove = element("button", "Bỏ dòng", "btn btn-outline-danger");
    remove.type = "button";
    remove.addEventListener("click", () => row.remove());
    const col = element("div", "", "col-md-2");
    col.append(remove);
    row.append(ingredient, quantity, col);
    list.append(row);
  };
  (record?.lines?.length ? record.lines : [{}]).forEach(addLine);
  const button = element(
    "button",
    "Thêm nguyên liệu",
    "btn btn-outline-primary mt-2",
  );
  button.type = "button";
  button.addEventListener("click", () => addLine());
  extra.append(button);
}
function values(form) {
  return Object.fromEntries(new FormData(form));
}
function changed(current, original, keys, nullable = []) {
  // Cập nhật một phần: trường không đổi được bỏ khỏi dữ liệu gửi đi; NULL tường minh có
  // nghĩa khác với trường không được truyền vào trong function JSONB của HR/Inventory.
  const result = {};
  keys.forEach((key) => {
    if (original && String(original[key] ?? "") === String(current[key] ?? ""))
      return;
    if (current[key] === "" && nullable.includes(key)) result[key] = null;
    else if (current[key] !== "") result[key] = current[key];
  });
  return result;
}
async function submit(event) {
  // Không gửi thao tác ghi đồng thời; sau khi ghi, tải lại dữ liệu từ SQL.
  event.preventDefault();
  if (state.busy) return;
  const { kind, record } = state.editing;
  const form = event.currentTarget;
  const input = values(form);
  let id, params;
  try {
    if (kind === "branch") {
      id = "hr.save_branch";
      const branch = changed(input, record, [
        "branch_id",
        "name",
        "address",
        "phone",
        "opened_on",
        "status",
      ]);
      branch.branch_id = input.branch_id;
      if (!record) {
        const manager = {};
        Object.keys(input)
          .filter((key) => key.startsWith("manager_"))
          .forEach((key) => {
            manager[key.slice(8)] = input[key];
          });
        manager.branch_id = branch.branch_id;
        manager.manager_id = null;
        manager.salary = api.decimal(manager.salary, 2, 14);
        branch.manager = manager;
      } else if (input.manager_id && input.manager_id !== record.manager_id)
        branch.manager = { employee_id: input.manager_id };
      params = { branch };
    }
    if (kind === "employee") {
      id = "hr.save_employee";
      const employee = changed(
        input,
        record,
        [
          "employee_id",
          "name",
          "phone",
          "email",
          "start_date",
          "status",
          "role",
          "salary",
          "branch_id",
          "manager_id",
        ],
        ["manager_id"],
      );
      employee.employee_id = input.employee_id;
      if (employee.salary !== undefined)
        employee.salary = api.decimal(employee.salary, 2, 14);
      params = { employee };
    }
    if (kind === "assignment") {
      id = "hr.save_assignment";
      const assignment = changed(input, record, [
        "employee_id",
        "branch_id",
        "work_date",
        "start_time",
        "end_time",
        "task",
      ]);
      assignment.employee_id = record ? record.employee_id : input.employee_id;
      if (record) assignment.assignment_no = record.assignment_no;
      params = { assignment };
    }
    if (kind === "product") {
      id = "inventory.save_product";
      const product = changed(
        input,
        record,
        [
          "product_id",
          "name",
          "size",
          "type",
          "price",
          "description",
          "status",
        ],
        ["description"],
      );
      product.product_id = input.product_id;
      if (product.price !== undefined)
        product.price = api.decimal(product.price, 2, 14);
      params = { product };
    }
    if (kind === "ingredient") {
      id = "inventory.save_ingredient";
      const ingredient = changed(
        input,
        record,
        ["ingredient_id", "name", "unit", "storage", "status"],
        ["storage"],
      );
      ingredient.ingredient_id = input.ingredient_id;
      params = { ingredient };
    }
    if (kind === "recipe") {
      id = "inventory.save_recipe";
      const lines = [...form.querySelectorAll(".recipe-row")].map((row) => ({
        ingredient_id: row.querySelector("[name=ingredient_id]").value,
        quantity: api.decimal(
          row.querySelector("[name=quantity]").value,
          3,
          14,
        ),
      }));
      if (
        !lines.length ||
        new Set(lines.map((line) => line.ingredient_id)).size !== lines.length
      )
        throw new Error("Công thức cần nguyên liệu không trùng lặp.");
      params = { product_id: record.product_id, lines };
    }
    state.busy = true;
    const button = form.querySelector("[type=submit]");
    button.disabled = true;
    button.textContent = "Đang lưu…";
    try {
      await api.call(id, params);
      api.message(
        "Đã lưu thành công. Đang tải lại dữ liệu chính thức…",
        "success",
      );
      $("#editor").classList.add("d-none");
      try {
        await load();
        if (kind === "recipe") await showRecipe(record.product_id);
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
async function load() {
  // Đánh dấu phản hồi theo lượt tải để lựa chọn mới không bị phản hồi cũ đè.
  if (!api.isReady()) return;
  const serial = ++state.serial;
  if (isHr) {
    const [branches, employees, assignments] = await Promise.all([
      api.call("hr.list_branches"),
      api.call("hr.list_employees"),
      api.call("hr.list_assignments"),
    ]);
    if (serial !== state.serial) return;
    Object.assign(state, { branches, employees, assignments });
    selectOptions($("#employee-branch"), branches, "branch_id", "name");
    selectOptions($("#assignment-branch"), branches, "branch_id", "name");
    selectOptions($("#assignment-employee"), employees, "employee_id", "name");
    renderHr();
    await loadTree(serial);
  } else {
    const [products, ingredients] = await Promise.all([
      api.call("inventory.list_products"),
      api.call("inventory.list_ingredients"),
    ]);
    if (serial !== state.serial) return;
    Object.assign(state, { products, ingredients });
    selectOptions(
      $("#recipe-product"),
      products,
      "product_id",
      "name",
      "Chọn sản phẩm",
    );
    renderCatalog();
  }
}
function renderHr() {
  const search = $("#branch-search").value.toLowerCase(),
    status = $("#branch-status").value;
  render(
    $("#branch-list"),
    [
      ["Mã", (r) => r.branch_id],
      ["Tên", (r) => r.name],
      ["Địa chỉ", (r) => r.address],
      ["Điện thoại", (r) => r.phone],
      ["Khai trương", (r) => r.opened_on],
      [
        "Phụ trách",
        (r) =>
          state.employees.find((e) => e.employee_id === r.manager_id)?.name ||
          r.manager_id,
      ],
      ["Trạng thái", (r) => labels[r.status]],
    ],
    state.branches.filter(
      (r) =>
        (!status || r.status === status) &&
        `${r.branch_id} ${r.name}`.toLowerCase().includes(search),
    ),
    [["Sửa", (r) => openEditor("branch", r)]],
  );
  const branch = $("#employee-branch").value,
    term = $("#employee-search").value.toLowerCase();
  render(
    $("#employee-list"),
    [
      ["Mã", (r) => r.employee_id],
      ["Họ tên", (r) => r.name],
      ["Chi nhánh", (r) => r.branch_id],
      ["Chức vụ", (r) => r.role],
      ["Lương", (r) => api.money(r.salary)],
      ["Trạng thái", (r) => labels[r.status]],
    ],
    state.employees.filter(
      (r) =>
        (!branch || r.branch_id === branch) &&
        `${r.employee_id} ${r.name}`.toLowerCase().includes(term),
    ),
    [
      ["Chi tiết", employeeDetail],
      ["Sửa", (r) => openEditor("employee", r)],
    ],
  );
  const date = $("#assignment-date").value,
    ab = $("#assignment-branch").value,
    ae = $("#assignment-employee").value;
  render(
    $("#assignment-list"),
    [
      ["Nhân viên", (r) => r.employee_id],
      ["Chi nhánh", (r) => r.branch_id],
      ["Ngày", (r) => r.work_date],
      ["Ca", (r) => `${r.start_time} – ${r.end_time}`],
      ["Nhiệm vụ", (r) => r.task],
    ],
    state.assignments.filter(
      (r) =>
        (!date || r.work_date === date) &&
        (!ab || r.branch_id === ab) &&
        (!ae || r.employee_id === ae),
    ),
    [["Sửa", (r) => openEditor("assignment", r)]],
  );
}
async function employeeDetail(record) {
  const serial = ++state.serial,
    editorSerial = ++state.editorSerial;
  try {
    const [details, permissions] = await Promise.all([
      api.call("hr.employee_detail", { employee_id: record.employee_id }),
      api.call("hr.list_permissions", { employee_id: record.employee_id }),
    ]);
    if (serial !== state.serial || editorSerial !== state.editorSerial) return;
    const detail = details[0];
    const current = permissions.map((r) => r.permission);
    const section = $("#editor");
    section.classList.remove("d-none");
    $("#editor-title").textContent = `Chi tiết ${detail.name}`;
    $("#editor-fields").replaceChildren();
    $("#editor-extra").replaceChildren();
    const box = $("#editor-extra");
    for (const [label, key] of [
      ["Mã", "employee_id"],
      ["Họ tên", "name"],
      ["Điện thoại", "phone"],
      ["Email", "email"],
      ["Ngày vào làm", "start_date"],
      ["Trạng thái", "status"],
      ["Chức vụ", "role"],
      ["Lương", "salary"],
      ["Chi nhánh", "branch_id"],
      ["Cấp trên", "manager_id"],
    ])
      box.append(
        element("p", `${label}: ${detail[key] ?? "Không có"}`, "mb-1"),
      );
    box.append(element("h4", "Quyền thao tác", "h6 mt-3"));
    const checks = [...new Set([...current, "SELL", "NHAP_HANG"])].map(
      (permission) => {
        const label = element("label", "", "form-check me-3");
        const input = element("input", "", "form-check-input");
        input.type = "checkbox";
        input.checked = current.includes(permission);
        input.value = permission;
        label.append(
          input,
          element("span", ` ${permission}`, "form-check-label"),
        );
        box.append(label);
        return input;
      },
    );
    const save = element(
      "button",
      "Lưu toàn bộ quyền",
      "btn btn-primary d-block mt-3",
    );
    save.type = "button";
    box.append(save);
    save.addEventListener("click", async () => {
      if (state.busy) return;
      state.busy = true;
      save.disabled = true;
      try {
        await api.call("hr.save_permissions", {
          employee_id: record.employee_id,
          permissions: checks
            .filter((item) => item.checked)
            .map((item) => ({ permission: item.value })),
        });
        const reread = await api.call("hr.list_permissions", {
          employee_id: record.employee_id,
        });
        api.message(`Đã lưu ${reread.length} quyền.`, "success");
      } catch (error) {
        api.message(error.message, "danger");
      } finally {
        state.busy = false;
        save.disabled = false;
      }
    });
    $("#management-form")
      .querySelector("[type=submit]")
      .classList.add("d-none");
    section.scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    api.message(error.message, "danger");
  }
}
async function loadTree(serial = ++state.serial) {
  try {
    const rows = await api.call("hr.management_tree");
    if (serial !== state.serial) return;
    render(
      $("#tree-list"),
      [
        [
          "Nhân viên",
          (r) =>
            `${"· ".repeat(r.depth)}${state.employees.find((e) => e.employee_id === r.employee_id)?.name || r.employee_id}`,
        ],
        ["Cấp", (r) => r.depth],
        ["Đường dẫn", (r) => r.path.join(" → ")],
      ],
      rows,
    );
  } catch (error) {
    api.message(error.message, "danger");
  }
}
function renderCatalog() {
  const status = $("#product-status").value,
    type = $("#product-type").value,
    term = $("#product-search").value.toLowerCase();
  render(
    $("#product-list"),
    [
      ["Mã", (r) => r.product_id],
      ["Tên", (r) => r.name],
      ["Kích cỡ", (r) => r.size],
      ["Loại", (r) => labels[r.type]],
      ["Giá", (r) => api.money(r.price)],
      ["Trạng thái", (r) => labels[r.status]],
    ],
    state.products.filter(
      (r) =>
        (!status || r.status === status) &&
        (!type || r.type === type) &&
        `${r.product_id} ${r.name}`.toLowerCase().includes(term),
    ),
    [
      ["Xem", (r) => showRecipe(r.product_id)],
      ["Sửa", (r) => openEditor("product", r)],
    ],
  );
  render(
    $("#ingredient-list"),
    [
      ["Mã", (r) => r.ingredient_id],
      ["Tên", (r) => r.name],
      ["Đơn vị", (r) => r.unit],
      ["Bảo quản", (r) => r.storage || "—"],
      ["Trạng thái", (r) => labels[r.status]],
    ],
    state.ingredients,
    [["Sửa", (r) => openEditor("ingredient", r)]],
  );
}
async function showRecipe(id) {
  state.selected = null;
  $("#edit-recipe").disabled = true;
  $("#recipe-product").value = id;
  document.querySelector('[data-tab="recipes"]').click();
  const serial = ++state.serial;
  $("#recipe-list").replaceChildren(
    element(
      "p",
      id ? "Đang tải công thức…" : "Chọn sản phẩm để xem công thức.",
      "text-muted p-3",
    ),
  );
  if (!id) return;
  try {
    const rows = await api.call("inventory.product_detail", { product_id: id });
    if (serial !== state.serial || $("#recipe-product").value !== id) return;
    state.selected = {
      product_id: id,
      lines: rows
        .filter((r) => r.ingredient_id)
        .map((r) => ({ ingredient_id: r.ingredient_id, quantity: r.quantity })),
    };
    $("#edit-recipe").disabled = false;
    render(
      $("#recipe-list"),
      [
        [
          "Nguyên liệu",
          (r) =>
            state.ingredients.find((i) => i.ingredient_id === r.ingredient_id)
              ?.name || r.ingredient_id,
        ],
        ["Định lượng", (r) => r.quantity],
        ["Đơn vị", (r) => r.unit],
      ],
      rows.filter((r) => r.ingredient_id),
    );
  } catch (error) {
    if (serial === state.serial) {
      $("#recipe-list").replaceChildren(
        element("p", "Không tải được công thức.", "text-danger p-3"),
      );
      api.message(error.message, "danger");
    }
  }
}
document.querySelectorAll("[data-tab]").forEach((button) =>
  button.addEventListener("click", () => {
    if (!button.classList.contains("active")) {
      state.serial++;
      state.editorSerial++;
    }
    document
      .querySelectorAll("[data-tab]")
      .forEach((item) => item.classList.toggle("active", item === button));
    document
      .querySelectorAll(".management-section")
      .forEach((section) =>
        section.classList.toggle("d-none", section.id !== button.dataset.tab),
      );
  }),
);
document
  .querySelectorAll("[data-new]")
  .forEach((button) =>
    button.addEventListener("click", () => openEditor(button.dataset.new)),
  );
document
  .querySelectorAll(".filters input, .filters select")
  .forEach((field) =>
    field.addEventListener("input", () =>
      isHr ? renderHr() : renderCatalog(),
    ),
  );
$("#close-editor").addEventListener("click", () => {
  state.editorSerial++;
  $("#editor").classList.add("d-none");
});
$("#management-form").addEventListener("submit", submit);
if (isHr) $("#refresh-tree").addEventListener("click", () => loadTree());
else {
  $("#edit-recipe").disabled = true;
  $("#recipe-product").addEventListener("change", (event) =>
    showRecipe(event.target.value),
  );
  $("#edit-recipe").addEventListener("click", () => {
    if (state.selected) openEditor("recipe", state.selected);
  });
}
document
  .querySelectorAll("[data-new], #management-form [type=submit]")
  .forEach((button) => {
    button.disabled = true;
  });
api.checkReady().then((ready) => {
  document
    .querySelectorAll("[data-new], #management-form [type=submit]")
    .forEach((button) => {
      button.disabled = !ready;
    });
  if (ready) load().catch((error) => api.message(error.message, "danger"));
});
