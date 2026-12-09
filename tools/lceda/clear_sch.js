// 清空原理图图页：删掉页上所有器件（连带删走线）+ 所有导线/网标，然后回读确认。
//
// 为什么不用 reset_docs.js：它会把 PCB 一起删掉，而这次 PCB 刚恢复、不能再丢。
// 这里只动原理图页，PCB 一个字节都不碰。
//
// 为什么删器件必须带 withWires：默认 false 不删走线，旧导线会留在页上，
// 新导线坐标和旧的重合 → 源数据层判网络名冲突 → 引脚落到自动网名 $1Nxxx。
//
// 用法：python tools/lceda/lceda.py js tools/lceda/clear_sch.js --timeout 300000
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const pageUuid = args.pageUuid;

const out = { pageUuid, steps: [] };
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('c' + Math.random(), ms, r));
const ready = () => eda.dmt_Project.waitForReady(undefined, 30000).catch(() => false);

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

const tabId = await step('openPage', () => eda.dmt_EditorControl.openDocument(pageUuid));
await sleep(800);
await step('waitReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000));
await step('activate', () => eda.dmt_EditorControl.activateDocument(tabId));

// ---- 1. 删所有器件
// 注意方法名是 delete（不是 remove）；getAllPrimitiveId 返回的是图元 ID 数组。
const ids = await step('getComponentIds', () => eda.sch_PrimitiveComponent.getAllPrimitiveId(pageUuid));
out.componentIdsBefore = (ids || []).length;

let removed = 0, failed = 0;
for (const id of (ids || [])) {
  try {
    const ok = await eda.sch_PrimitiveComponent.delete(id);
    if (ok) removed++; else failed++;
  } catch (e) { failed++; }
}
out.removed = removed;
out.removeFailed = failed;
await sleep(1200);

// ---- 2. 删残留导线（器件删掉后仍可能留下独立导线/网标）
let wiresRemoved = 0;
try {
  const wires = await eda.sch_PrimitiveWire.getAllPrimitiveId(pageUuid);
  out.wireIdsBefore = (wires || []).length;
  for (const id of (wires || [])) {
    try {
      const ok = await eda.sch_PrimitiveWire.delete(id);
      if (ok) wiresRemoved++;
    } catch (e) { /* 单条失败不影响整体 */ }
  }
} catch (e) {
  out.wireScanError = String((e && e.message) || e);
}
out.wiresRemoved = wiresRemoved;
await sleep(1200);

// ---- 3. 回读确认
await ready();
const left = await step('afterComponents', () => eda.sch_PrimitiveComponent.getAllPrimitiveId(pageUuid));
let leftWires = [];
try {
  leftWires = await eda.sch_PrimitiveWire.getAllPrimitiveId(pageUuid);
} catch (e) { /* 忽略 */ }
out.componentIdsAfter = (left || []).length;
out.wireIdsAfter = (leftWires || []).length;

return out;
