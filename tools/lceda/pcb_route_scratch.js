// 最小对照实验：新建一块只有 2 个电阻 + 圆角板框的 PCB，看自动布线能不能布通。
//
// 目的：把"自动布线是不是在本机/本版本根本不出结果"和"我们这块板有结构问题"分开。
// 结果无论如何都会删掉这块临时 PCB，不影响正式工程。
const out = { steps: [] };

async function step(name, fn) {
  try {
    const v = await fn();
    const rec = { name, ok: true };
    if (v !== undefined) rec.value = v;
    out.steps.push(rec);
    return v;
  } catch (e) {
    out.steps.push({ name, ok: false, error: String((e && e.message) || e) });
    return undefined;
  }
}

const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('s' + Math.random(), ms, r));
const ready = () => eda.dmt_Project.waitForReady(undefined, 30000).catch(() => false);

// 1. 建临时 PCB 并保存 uuid 以便清理
const pcbUuid = await step('createPcb', () => eda.dmt_Pcb.createPcb());
if (!pcbUuid) return out;
await ready();
await sleep(800);

const tabId = await step('openPcb', () => eda.dmt_EditorControl.openDocument(pcbUuid));
if (!tabId) return out;
await step('waitReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000));
await step('activate', () => eda.dmt_EditorControl.activateDocument(tabId));
await step('layers', () => eda.pcb_Layer.setTheNumberOfCopperLayers(2));

// 2. 板框 30×30mm 圆角
await step('outline', async () => {
  const poly = eda.pcb_MathPolygon.createPolygon(['R', 0, 0, 1181, 1181, 0, 79]);
  const pl = await eda.pcb_PrimitivePolyline.create('', 11, poly, 4, false);
  return pl ? pl.getState_PrimitiveId() : null;
});

// 3. 放两个 0603 电阻（同一器件，网络名故意留空 —— 先看能不能布线）
const comps = [];
for (const [i, x] of [[0, 200], [1, 900]]) {
  await step('place' + i, async () => {
    const devs = await eda.lib_Device.searchByProperties(
      { supplierId: 'C25804' }, undefined, undefined, undefined, 1, 1);
    const lib = await eda.lib_LibrariesList.getSystemLibraryUuid();
    const c = await eda.pcb_PrimitiveComponent.create(
      { libraryUuid: lib, uuid: devs[0].uuid }, 1, x, 600);
    comps.push(c.getState_PrimitiveId());
    return comps[comps.length - 1];
  });
}

// 4. 读一下网络情况（同器件不同实例之间通常无网络）
await step('nets', async () => (await eda.pcb_Net.getAllNetsName() || []).length);

// 5. 自动布线
await step('route', () => eda.pcb_Document.autoRouting({ layers: [1, 2], optimization: 1 }));

// 6. 清理
await step('cleanup', async () => {
  await eda.dmt_Pcb.deletePcb(pcbUuid);
  await ready();
  return true;
});

return out;
