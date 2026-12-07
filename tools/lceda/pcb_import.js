// 打开 PCB → 从原理图导入变更 → 回读器件/网络/叠层，确认导进去了什么。
//
// 关键前提（doc api → PCB_Document.importChanges）：
//   · 画布类接口要求文档已打开并激活；
//   · 传 force=true 才会跳过"导入更新"弹窗并等导入完成（CLI 必须这样用，否则会被弹窗卡住）；
//   · 返回 false 表示导入失败，或这块 PCB 是没有关联原理图的游离 PCB。
//
// 用法：
//   python tools/lceda/lceda.py js tools/lceda/pcb_import.js
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const OUT = { version: 'pcb-import-1', steps: [] };
OUT.pcbUuid = A.pcbUuid;
OUT.schUuid = A.schUuid;
if (!OUT.pcbUuid) return { fatal: 'args.pcbUuid 必传（读 tools/lceda/project.json）' };

async function step(name, fn) {
  try {
    const v = await fn();
    const rec = { name, ok: true };
    if (v !== undefined) rec.value = v;
    OUT.steps.push(rec);
    return v;
  } catch (e) {
    OUT.steps.push({ name, ok: false, error: String((e && e.message) || e) });
    return undefined;
  }
}

function prop(obj, getter) {
  try { return obj && typeof obj[getter] === 'function' ? obj[getter]() : undefined; }
  catch (e) { return undefined; }
}

const tabId = await step('openPcb', () => eda.dmt_EditorControl.openDocument(OUT.pcbUuid));
if (!tabId) return { ...OUT, error: 'openDocument 失败，检查 pcbUuid' };
await step('waitReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000));

await step('setCopperLayers2', () => eda.pcb_Layer.setTheNumberOfCopperLayers(2));
await step('stackup', () => eda.pcb_Layer.getStackup());

const imported = await step('importChanges', () => eda.pcb_Document.importChanges(OUT.schUuid, true));
OUT.imported = imported;

await step('nets', async () => {
  const names = await eda.pcb_Net.getAllNetsName();
  OUT.netNames = (names || []).slice(0, 60);
  OUT.netCount = (names || []).length;
  return true;
});

await step('components', async () => {
  const all = await eda.pcb_PrimitiveComponent.getAll();
  OUT.components = (all || []).map(c => ({
    primitiveId: prop(c, 'getState_PrimitiveId'),
    designator: prop(c, 'getState_Designator'),
    name: prop(c, 'getState_Name'),
    x: prop(c, 'getState_X'),
    y: prop(c, 'getState_Y'),
    rotation: prop(c, 'getState_Rotation'),
    layer: prop(c, 'getState_Layer'),
    pads: (prop(c, 'getState_Pads') || []).length,
  }));
  OUT.componentCount = OUT.components.length;
  return true;
});

await step('boardLine', () => eda.pcb_Primitive.getPrimitiveBoardLine());

return OUT;
