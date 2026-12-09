// 重建被删掉的 PCB 文档，并确认它归属 EnvMon 板子。
//
// 背景：reset_docs.js 删 PCB 之后 createBoard 失败，工程里 PCB 文档没了，
// 但磁盘上的 pcb/PCB-EnvMon.epcb2（1MB，含器件摆放/走线）还在、索引里的
// pcb 条目也还在。所以这里只补一个文档节点，不动数据。
//
// 用法：python tools/lceda/lceda.py js tools/lceda/restore_pcb.js --timeout 300000
const out = { steps: [] };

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

const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('r' + Math.random(), ms, r));
const ready = () => eda.dmt_Project.waitForReady(undefined, 30000).catch(() => false);

out.before = {
  boards: ((await eda.dmt_Board.getAllBoardsInfo()) || []).map(b => b.name),
  pcbs: ((await eda.dmt_Pcb.getAllPcbsInfo()) || []).map(p => ({ name: p.name, uuid: p.uuid })),
};

await step('createPcb', () => eda.dmt_Pcb.createPcb('EnvMon'));
await ready();
await sleep(1500);

const pcbs = ((await eda.dmt_Pcb.getAllPcbsInfo()) || []).filter(Boolean);
out.afterCreate = pcbs.map(p => ({
  name: p.name, uuid: p.uuid, parentBoardName: p.parentBoardName,
}));

if (!pcbs.length) { out.error = 'createPcb 之后仍然没有 PCB'; return out; }
const pcb = pcbs[0];

// 改名要先把文档打开
const tabId = await step('openPcb', () => eda.dmt_EditorControl.openDocument(pcb.uuid));
await sleep(800);
if (tabId) {
  await step('waitReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000));
  await step('modifyPcbName', () => eda.dmt_Pcb.modifyPcbName(pcb.uuid, 'PCB-EnvMon'));
  await ready();
  await sleep(1000);
}

out.final = {
  boards: ((await eda.dmt_Board.getAllBoardsInfo()) || []).map(b => b.name),
  pcbs: ((await eda.dmt_Pcb.getAllPcbsInfo()) || []).map(p => ({
    name: p.name, uuid: p.uuid, parentBoardName: p.parentBoardName,
  })),
};
return out;
