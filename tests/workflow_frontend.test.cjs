// Chạy workflow.js thật trong VM với DOM tối thiểu; kiểm dữ liệu gửi đi và định danh
// yêu cầu, không coi đây là nghiệm thu trên trình duyệt thật.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function context() {
  const source = fs.readFileSync('app/static/js/workflow.js', 'utf8').split('document.querySelectorAll("[data-section]")')[0];
  const calls = [];
  const elements = new Map();
  const api = { isReady: () => true, call: async (id, params) => { calls.push({ id, params }); return []; }, message: () => {} };
  const document = { body: { dataset: { page: 'inventory' } }, querySelector: (selector) => elements.get(selector) };
  const sandbox = vm.createContext({ window: { businessApi: api }, document, FormData: class { constructor(form) { return Object.entries(form.values); } } });
  vm.runInContext(source, sandbox);
  return { sandbox, calls, elements, state: vm.runInContext('state', sandbox) };
}

test('delivery customer and local channel payload values', () => {
  const { sandbox } = context();
  assert.equal(vm.runInContext('draftCustomer({sales_channel:"TAI_CHO"})', sandbox), null);
  assert.equal(vm.runInContext('draftCustomer({sales_channel:"MANG_DI"})', sandbox), null);
  assert.deepEqual(JSON.parse(JSON.stringify(vm.runInContext('draftCustomer({sales_channel:"GIAO_HANG",customer_name:" A ",customer_phone:" 123 ",delivery_address:" HCM "})', sandbox))), { name: 'A', phone: '123', delivery_address: 'HCM' });
  assert.throws(() => vm.runInContext('draftCustomer({sales_channel:"GIAO_HANG",customer_name:" ",customer_phone:"123",delivery_address:"HCM"})', sandbox));
});

test('Vietnam receipt time is independent of process timezone', () => {
  const { sandbox } = context();
  assert.equal(vm.runInContext('new Date(vietnamTimestamp("2026-12-06T21:00")).toISOString()', sandbox), '2026-12-06T14:00:00.000Z');
  assert.equal(vm.runInContext('new Date(vietnamTimestamp("2026-12-07T00:30")).toISOString()', sandbox), '2026-12-06T17:30:00.000Z');
  assert.throws(() => vm.runInContext('vietnamTimestamp("2026-02-30T21:00")', sandbox));
});

test('editor for order A cannot submit against selected order B', async () => {
  const { sandbox, state, calls } = context();
  state.order = { order_id: 'B' };
  state.editor = { kind: 'payment', orderId: 'A', record: null };
  await vm.runInContext('save({preventDefault(){}, currentTarget:{values:{payment_method:"TIEN_MAT"}}})', sandbox);
  assert.equal(calls.length, 0);
});

test('all four editor mutations retain order A identity', async () => {
  for (const [kind, record, values, operation] of [
    ['line', null, { product_id: 'P1', quantity: '2', parent_line: '', note: '' }, 'sales.add_line'],
    ['line', { line_no: 7 }, { quantity: '2', note: '' }, 'sales.update_line'],
    ['order', null, { sales_channel: 'TAI_CHO', discount_type: 'KHONG_GIAM', discount_value: '0' }, 'sales.update_order'],
    ['payment', null, { payment_method: 'TIEN_MAT', reference: '' }, 'sales.pay_order'],
  ]) {
    const { sandbox, state, calls, elements } = context();
    state.order = { order_id: 'A' };
    state.editor = { kind, orderId: 'A', lineNo: record?.line_no, record };
    elements.set('#workflow-editor', { classList: { add() {} } });
    const button = { disabled: false, textContent: '' };
    const form = { values, querySelector: () => button };
    sandbox.event = { preventDefault() {}, currentTarget: form };
    await vm.runInContext('save(event)', sandbox);
    assert.equal(calls[0].id, operation);
    assert.equal(calls[0].params.order_id, 'A');
    if (record) assert.equal(calls[0].params.line_no, 7);
  }
});
