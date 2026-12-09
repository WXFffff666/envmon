// 问 EDA 内存：原理图页上现在到底有多少器件 / 导线。
//
// 为什么必须问 EDA 而不是读 .esch2：.esch2 是日志，删除动作不会把历史记录从文件里抹掉，
// 文件里留着 31 条 COMPONENT / 132 条 WIRE 并不代表它们还活着（remove 已报「图元不存在」）。
// 真实状态只能问运行中的编辑器。
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const pageUuid = args.pageUuid;

const out = {};
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('q' + Math.random(), ms, r));

async function guard(name, fn) {
  try { out[name] = await fn(); }
  catch (e) { out[name + '_error'] = String((e && e.message) || e); }
}

const tabId = await eda.dmt_EditorControl.openDocument(pageUuid);
await sleep(1200);
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
await eda.dmt_EditorControl.activateDocument(tabId);
await sleep(1200);
await eda.sch_Document.waitForAllDocsConsistent(60000);

await guard('canvasComponents', () => eda.sch_PrimitiveComponent.getAllPrimitiveId(pageUuid));
await guard('canvasWires', () => eda.sch_PrimitiveWire.getAllPrimitiveId(pageUuid));
await guard('canvasComponentsAll', async () => {
  const all = await eda.sch_PrimitiveComponent.getAll(pageUuid);
  return (all || []).map(c => {
    try {
      const st = c.getState_Designator ? c.getState_Designator() : null;
      return st || '?';
    } catch (e) { return '?'; }
  });
});
await guard('netlist', async () => {
  const nl = await eda.sch_Netlist.getNetlist('JLCEDA');
  if (!nl) return null;
  const comps = nl.components || {};
  return { components: Object.keys(comps).length };
});

return out;
