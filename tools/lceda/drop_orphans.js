// 清掉 deleteBoard 留下的游离文档：没有 parentBoardName 的原理图 / PCB。
//
// 背景：DMT_Board.deleteBoard 只删板子这个节点，**不连带删**它下面那对
// 原理图/PCB —— 删完它们会变成游离文档（parentBoardName 为 undefined），
// 留在工程树里继续占位，还会让后续按名字取文档时命中错对象。
//
// 用法：
//   python tools/lceda/lceda.py js tools/lceda/drop_orphans.js
const out = { removed: [] };

async function sweep(kind, listFn, delFn, idKey) {
  const list = (await listFn()) || [];
  for (const item of list.filter(Boolean)) {
    if (item.parentBoardName) continue;        // 有归属，留着
    try {
      const ok = await delFn(item[idKey]);
      out.removed.push({ kind, name: item.name, uuid: item[idKey], ok: !!ok });
    } catch (e) {
      out.removed.push({ kind, name: item.name, error: String((e && e.message) || e) });
    }
    await eda.dmt_Project.waitForReady(undefined, 20000).catch(() => false);
  }
}

await sweep('schematic', () => eda.dmt_Schematic.getAllSchematicsInfo(),
  u => eda.dmt_Schematic.deleteSchematic(u), 'uuid');
await sweep('pcb', () => eda.dmt_Pcb.getAllPcbsInfo(),
  u => eda.dmt_Pcb.deletePcb(u), 'uuid');

await eda.dmt_Project.waitForReady(undefined, 20000).catch(() => false);

const boards = ((await eda.dmt_Board.getAllBoardsInfo()) || []).filter(Boolean);
const schs = ((await eda.dmt_Schematic.getAllSchematicsInfo()) || []).filter(Boolean);
const pcbs = ((await eda.dmt_Pcb.getAllPcbsInfo()) || []).filter(Boolean);
out.after = {
  boards: boards.map(b => b.name),
  schematics: schs.map(s => ({ name: s.name, parent: s.parentBoardName })),
  pcbs: pcbs.map(p => ({ name: p.name, parent: p.parentBoardName })),
};
return out;
