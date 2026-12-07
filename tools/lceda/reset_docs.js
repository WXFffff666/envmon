// 彻底重置工程文档：删干净 → 重建一对 板子+原理图+PCB → 改成正式名字 → 输出 project.json 要用的 id。
//
// 为什么必须删干净：
//   `DMT_Board.deleteBoard` 只删板子节点，**不连带删**它的原理图/PCB（会留成游离文档）；
//   `sch_SourcePrimitiveComponent.remove` 的 `withWires` 默认 false，**不删走线**。
//   两次踩坑的后果是同一个页面上叠了多轮构建的导线：旧线的坐标和新线重合，
//   源数据层判定网络名冲突，最后落到自动网名 $1Nxxx 上——实测 U1 的 18 个 GND 脚
//   就是这么变成孤立网络的。所以这里不走"局部清理"，直接重建文档。
//
// 用法：
//   python tools/lceda/lceda.py js tools/lceda/reset_docs.js
const BOARD = 'EnvMon';
const SCH = 'SCH-EnvMon';
const PCB = 'PCB-EnvMon';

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

// ---- 1. 删 PCB（先删 PCB，避免原理图被 PCB 反向引用）
const pcbs = ((await eda.dmt_Pcb.getAllPcbsInfo()) || []).filter(Boolean);
out.pcbsBefore = pcbs.map(p => p.name);
for (const p of pcbs) {
  await step('deletePcb:' + p.name, () => eda.dmt_Pcb.deletePcb(p.uuid));
  await ready();
  await sleep(700);
}

// ---- 2. 删原理图（按 uuid，名字可能重复）
const schs = ((await eda.dmt_Schematic.getAllSchematicsInfo()) || []).filter(Boolean);
out.schematicsBefore = schs.map(s => ({ name: s.name, parent: s.parentBoardName }));
for (const s of schs) {
  await step('deleteSchematic:' + s.name, () => eda.dmt_Schematic.deleteSchematic(s.uuid));
  await ready();
  await sleep(700);
}

// ---- 3. 删板子
const boards = ((await eda.dmt_Board.getAllBoardsInfo()) || []).filter(Boolean);
out.boardsBefore = boards.map(b => b.name);
for (const b of boards) {
  await step('deleteBoard:' + b.name, () => eda.dmt_Board.deleteBoard(b.name));
  await ready();
  await sleep(700);
}

await ready();
await sleep(1200);

await step('afterCleanup', async () => {
  const b = ((await eda.dmt_Board.getAllBoardsInfo()) || []).filter(Boolean);
  const s = ((await eda.dmt_Schematic.getAllSchematicsInfo()) || []).filter(Boolean);
  const p = ((await eda.dmt_Pcb.getAllPcbsInfo()) || []).filter(Boolean);
  out.cleaned = { boards: b.map(x => x.name), schematics: s.map(x => x.name), pcbs: p.map(x => x.name) };
  return true;
});

// ---- 4. 重建一对（createBoard 无参会同时建原理图 + PCB 并关联）
const boardName = await step('createBoard', () => eda.dmt_Board.createBoard());
out.newBoardName = boardName;
await ready();
await sleep(1500);

const boards2 = ((await eda.dmt_Board.getAllBoardsInfo()) || []).filter(Boolean);
if (!boards2.length) { out.error = '重建后没有板子'; return out; }
const b2 = boards2[0];
const s2 = b2.schematic;
const p2 = b2.pcb;

// ---- 5. 打开图页再改名（改名只对已打开的文档生效）
async function openReady(docUuid) {
  const tabId = await eda.dmt_EditorControl.openDocument(docUuid);
  if (!tabId) throw new Error('openDocument 返回 undefined: ' + docUuid);
  const ok = await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
  return { tabId, ready: !!ok };
}

if (s2 && s2.page && s2.page.length) {
  await step('openSchematicPage', () => openReady(s2.page[0].uuid));
  await sleep(600);
  await step('modifySchematicName', () => eda.dmt_Schematic.modifySchematicName(s2.uuid, SCH));
  await ready();
  await sleep(800);
}
if (p2) {
  await step('openPcbDoc', () => openReady(p2.uuid));
  await sleep(600);
  await step('modifyPcbName', () => eda.dmt_Pcb.modifyPcbName(p2.uuid, PCB));
  await ready();
  await sleep(800);
}
await step('modifyBoardName', () => eda.dmt_Board.modifyBoardName(b2.name, BOARD));
await ready();
await sleep(800);

// ---- 6. 回读最终 id（英文名可能被归一化成小写，一律以回读为准）
await step('final', async () => {
  const bs = ((await eda.dmt_Board.getAllBoardsInfo()) || []).filter(Boolean);
  const ss = ((await eda.dmt_Schematic.getAllSchematicsInfo()) || []).filter(Boolean);
  const ps = ((await eda.dmt_Pcb.getAllPcbsInfo()) || []).filter(Boolean);
  out.final = {
    boards: bs.map(x => ({ name: x.name, uuid: x.uuid })),
    schematics: ss.map(x => ({
      name: x.name, uuid: x.uuid, parent: x.parentBoardName,
      pages: (x.page || []).map(pg => ({ name: pg.name, uuid: pg.uuid })),
    })),
    pcbs: ps.map(x => ({ name: x.name, uuid: x.uuid, parent: x.parentBoardName })),
  };
  // 给脚本/文档直接用的扁平结果
  const sch = ss[0];
  const pcb = ps[0];
  if (sch && sch.page && sch.page[0]) {
    out.pageUuid = sch.page[0].uuid;
    out.pageName = sch.page[0].name;
    out.schematicUuid = sch.uuid;
    out.schematicName = sch.name;
  }
  if (pcb) { out.pcbUuid = pcb.uuid; out.pcbName = pcb.name; }
  if (bs[0]) out.boardName = bs[0].name;
  return true;
});

return out;
