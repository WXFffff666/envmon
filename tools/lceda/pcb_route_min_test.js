// 决定性实验：造一个"有真实网络"的最小板，看自动布线能不能布通。
//
// 为什么之前那次实验无效：拿两个同型号电阻放 PCB 上，它们之间没有网络，
// 自动布线 totalNetsCount=0，什么也没证明。
//
// 这次走完整链路：新建原理图 → 放两个电阻 → 画一段导线把 R1.2 和 R2.1 连起来
// （这会生成一个真实网络）→ 新建 PCB → 用 Board 关联 → 从原理图导入 → 自动布线。
// 无论结果如何都会删掉这三份临时文档。
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const LIB = A.libraryUuid || '0819f05c4eef4c71ace90d822a990e87';
const DEV = A.deviceName || '0603WAF1002T5E';       // C25804 10k 0603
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
const unwrap = v => (v && typeof v === 'object' && 'ok' in v) ? (v.ok ? v.value : { __err: v.error }) : v;

// ---- 1. 临时原理图
const schUuid = await step('createSchematic', () => eda.dmt_Schematic.createSchematic());
if (!schUuid) return out;
await ready(); await sleep(600);

const info = await eda.dmt_Schematic.getSchematicInfo(schUuid);
out.schematic = { name: info.name, page: (info.page || []).map(p => p.name) };
const S = info.name, G = info.page[0].name;
const ident = () => ({ projectId: A.projectId, schematicName: S, pageName: G });

// ⚠️ 必须先把图页打开并等它就绪：
// 上一次实验漏了这步，结果 `sch_SourcePin.getGeometry` 返回空数组，
// 拿不到引脚坐标 → 导线没画 → PCB 上 0 个网络 → 布线测试毫无意义。
await step('openSchPage', async () => {
  const t = await eda.dmt_EditorControl.openDocument(info.page[0].uuid);
  if (!t) throw new Error('openDocument 返回 undefined');
  const ok = await eda.dmt_EditorControl.waitForDocumentReady(t, 60000);
  return { tabId: t, ready: !!ok };
});
await sleep(500);

// ---- 2. 放两个电阻
const r1 = await step('placeR1', () => unwrap(eda.sch_SourcePrimitiveComponent.add({
  ...ident(), libraryUuid: LIB, name: DEV, x: 200, y: 300, designator: 'R1',
})));
const r2 = await step('placeR2', () => unwrap(eda.sch_SourcePrimitiveComponent.add({
  ...ident(), libraryUuid: LIB, name: DEV, x: 400, y: 300, designator: 'R2',
})));
out.placed = { r1, r2 };
if (!r1 || !r2 || r1.__err || r2.__err) return out;

// ---- 3. 量两个电阻引脚的真实坐标，画一段导线把它们连起来
// `sch_Source*` 是强制异步落盘的：刚 add 完立刻 getGeometry 会拿到空数组
// （实测连续两次都返回 []），必须等一会儿再读，且读不到就重试。
const pinOf = async (primitiveId) => {
  for (let i = 0; i < 8; i++) {
    const g = unwrap(await eda.sch_SourcePin.getGeometry({ ...ident(), primitiveId }));
    if (Array.isArray(g) && g.length) return g;
    await sleep(800);
  }
  return [];
};
await sleep(1500);
const p1 = await step('geomR1', () => pinOf(r1.primitiveId));
const p2 = await step('geomR2', () => pinOf(r2.primitiveId));
out.pins = {
  r1: (p1 || []).map(p => [p.pinNumber, p.x, p.y]),
  r2: (p2 || []).map(p => [p.pinNumber, p.x, p.y]),
};

const a = (p1 || []).find(p => String(p.pinNumber) === '2');
const b = (p2 || []).find(p => String(p.pinNumber) === '1');
if (a && b) {
  await step('wire', () => unwrap(eda.sch_SourcePrimitiveWire.add({
    ...ident(), line: [a.x, a.y, b.x, b.y], net: 'TESTNET',
  })));
}

// ---- 4. 临时 PCB + 关联 + 导入
const pcbUuid = await step('createPcb', () => eda.dmt_Pcb.createPcb());
if (!pcbUuid) return out;
await ready(); await sleep(600);

const boardName = await step('createBoard', () => eda.dmt_Board.createBoard(schUuid, pcbUuid));
out.boardName = boardName;
await ready(); await sleep(800);

const tabId = await step('openPcb', () => eda.dmt_EditorControl.openDocument(pcbUuid));
if (tabId) {
  await step('waitReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000));
  await step('activate', () => eda.dmt_EditorControl.activateDocument(tabId));
}
await step('layers', () => eda.pcb_Layer.setTheNumberOfCopperLayers(2));

await step('outline', async () => {
  const poly = eda.pcb_MathPolygon.createPolygon(['R', 0, 0, 1181, 1181, 0, 79]);
  const pl = await eda.pcb_PrimitivePolyline.create('', 11, poly, 4, false);
  return pl ? pl.getState_PrimitiveId() : null;
});

const imported = await step('importChanges', () => eda.pcb_Document.importChanges(schUuid, true));
out.imported = imported;

await step('nets', async () => (await eda.pcb_Net.getAllNetsName() || []));

// ---- 5. 自动布线
await step('route', () => eda.pcb_Document.autoRouting({ layers: [1, 2], optimization: 1 }));

// ---- 6. 清理
await step('cleanup', async () => {
  await eda.dmt_Board.deleteBoard(boardName).catch(() => false);
  await ready();
  await eda.dmt_Pcb.deletePcb(pcbUuid).catch(() => false);
  await ready();
  await eda.dmt_Schematic.deleteSchematic(schUuid).catch(() => false);
  await ready();
  return true;
});

return out;
