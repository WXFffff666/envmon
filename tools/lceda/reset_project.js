// 把 EnvMon-v2 工程重置成「一块板」的干净状态。
//
// 背景：上一版 createProject + openProject 之后工程里已经自带了一块 Board1，
// 我又调了一次 createBoard()，于是多出一对「Schematic1 + PCB1_1」。
// 两块 Board 同名 "Board1"，按名字删除会误伤，所以整工程重建最稳。
//
// 用法：
//   python tools/lceda/lceda.py js tools/lceda/reset_project.js \
//     --args '{"oldUuid":"2d41..."}' --timeout 180000
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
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

// ---------- 1. 删掉旧工程（同名的重复 Board 让按名删除不可靠）
if (A.oldUuid) {
  out.deleted = await step('deleteProject',
    () => eda.dmt_Project.deleteProject(A.oldUuid));
  out.stillThere = await step('getProjectInfo after delete',
    () => eda.dmt_Project.getProjectInfo(A.oldUuid));
}

// ---------- 2. 重建
const projectUuid = await eda.dmt_Project.createProject(
  A.friendlyName || '环境监测器 EnvMon-v2',
  A.projectName || 'EnvMon-v2',
  undefined, undefined,
  A.description || 'DIY 环境监测器：SHT40 温湿度 + SGP40 VOC + '
    + 'ESP32-C3-MINI-1，板框 61x55mm 双面板，巴法云转米家。');
if (!projectUuid) throw new Error('createProject 返回空值');
out.projectUuid = projectUuid;

// ---------- 3. 打开并等树就绪
out.readyAfterCreate = await eda.dmt_Project.waitForReady(projectUuid, 60000);
out.opened = await eda.dmt_Project.openProject(projectUuid);
out.readyAfterOpen = await eda.dmt_Project.waitForReady(projectUuid, 60000);

// ---------- 4. 先量再建：工程若已自带文档，就不要再 createBoard
const boards0 = await eda.dmt_Board.getAllBoardsInfo();
out.boardsAfterOpen = Array.isArray(boards0) ? boards0.length : String(boards0);

if (!Array.isArray(boards0) || boards0.length === 0) {
  const n = await eda.dmt_Board.createBoard();
  out.createdBoard = n;
  out.readyAfterBoard = await eda.dmt_Project.waitForReady(projectUuid, 60000);
} else {
  out.createdBoard = '(skip: 工程已自带文档)';
}

// ---------- 5. 回读最终状态
await step('boards', () => eda.dmt_Board.getAllBoardsInfo());
await step('schematics', () => eda.dmt_Schematic.getAllSchematicsInfo());
await step('pcbs', () => eda.dmt_Pcb.getAllPcbsInfo());

return out;
