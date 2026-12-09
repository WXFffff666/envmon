// 用画布层接口清空原理图图页：器件 + 导线全删。
//
// 为什么换回画布层：Source 层的 remove 在图页未激活时返回成功但实际不生效
// （实测 .esch2 一个字节都没变），而 run_plan.py 用的 add 是 Source 层、能生效 ——
// 说明 Source 写入需要图页处于激活状态。这里先激活图页再删。
//
// 之前 getAllPrimitiveId 返回空是因为图页没打开。现在打开+激活后再读。
//
// 用法：python tools/lceda/lceda.py js tools/lceda/clear_sch_canvas.js \
//        --args '{"pageUuid":"3a0e99d91e6f77b4"}' --timeout 600000
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const pageUuid = args.pageUuid;
const projectId = args.projectId;

const out = { pageUuid, steps: [] };
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('k' + Math.random(), ms, r));

async function step(name, fn) {
  try {
    const v = await fn();
    out.steps.push({ name, ok: true, value: v });
    return v;
  } catch (e) {
    out.steps.push({ name, ok: false, error: String((e && e.message) || e) });
    return undefined;
  }
}

if (!pageUuid) { out.error = '缺少 pageUuid'; return out; }

const tabId = await step('open', () => eda.dmt_EditorControl.openDocument(pageUuid));
await sleep(1000);
await step('waitReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000));
await step('activate', () => eda.dmt_EditorControl.activateDocument(tabId));
await sleep(1000);

// ---- 器件
const cids = await step('listComponents', () => eda.sch_PrimitiveComponent.getAllPrimitiveId(pageUuid));
out.componentsBefore = (cids || []).length;
let cOk = 0;
const cErr = [];
for (const id of (cids || [])) {
  try {
    const r = await eda.sch_PrimitiveComponent.delete(id);
    if (r) cOk++; else cErr.push(id);
  } catch (e) { cErr.push(id + ': ' + String((e && e.message) || e)); }
}
out.componentsDeleted = cOk;
out.componentErrors = cErr.slice(0, 10);
await sleep(1500);

// ---- 导线（分批，避免一次太多）
const wids = await step('listWires', () => eda.sch_PrimitiveWire.getAllPrimitiveId(pageUuid));
out.wiresBefore = (wids || []).length;
let wOk = 0;
const wErr = [];
for (const id of (wids || [])) {
  try {
    const r = await eda.sch_PrimitiveWire.delete(id);
    if (r) wOk++; else wErr.push(id);
  } catch (e) { wErr.push(id + ': ' + String((e && e.message) || e)); }
}
out.wiresDeleted = wOk;
out.wireErrors = wErr.slice(0, 10);
await sleep(1500);

// ---- 等画布一致 + 落盘
await step('consistent', () => eda.sch_Document.waitForAllDocsConsistent(60000));
if (projectId) {
  try {
    out.persisted = await eda.sch_SourceDocument.waitForPersistReady({
      projectId, timeoutMs: 60000,
    });
  } catch (e) { out.persistError = String((e && e.message) || e); }
}

// ---- 回读
const cAfter = await step('afterComponents', () => eda.sch_PrimitiveComponent.getAllPrimitiveId(pageUuid));
const wAfter = await step('afterWires', () => eda.sch_PrimitiveWire.getAllPrimitiveId(pageUuid));
out.componentsAfter = (cAfter || []).length;
out.wiresAfter = (wAfter || []).length;

return out;
