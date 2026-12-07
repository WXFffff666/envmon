// 只读探针：摸清当前编辑器状态，不改任何东西。
//
// 用法：
//   lceda-pro invoke --session <SID> --code-file tools/lceda/probe.js
//
// invoke 的 --code 是一段 async 函数的函数体，返回值原样回传给 CLI。
// 注意：ok:true 只代表代码跑通了，不代表业务成功——所以这里把每个调用
// 单独 try/catch，把异常也当作数据返回，不让一个失败拖垮整份报告。
const out = { version: 'probe-1' };

async function guard(name, fn) {
  try {
    out[name] = await fn();
  } catch (e) {
    out[name + '_error'] = String((e && e.message) || e);
  }
}

// 当前打开、且拥有最后输入焦点的文档所属工程
await guard('currentProject', () => eda.dmt_Project.getCurrentProjectInfo());

// 工程在磁盘上的根路径（半离线/离线模式下才有意义）
await guard('projectPaths', () => eda.sys_FileSystem.getProjectsPaths());

// 工作区里所有工程 UUID
await guard('allProjects', () => eda.dmt_Project.getAllProjectsUuid());

// 已打开的板子/原理图（空数组说明还没建文档）
await guard('boards', () => eda.dmt_Board.getAllBoardsInfo());
await guard('schematics', () => eda.dmt_Schematic.getAllSchematicsInfo());

return out;
