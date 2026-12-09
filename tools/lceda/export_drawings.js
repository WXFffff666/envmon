// 从 EDA 导出真实的原理图 / PCB 图（不是脚本手绘的示意图）。
//
// 为什么必须从 EDA 导：hardware/out/schematic.png 是 make_schematic.py 手绘的示意图，
// 实测它画的 U1 只有 10 个脚（真实 53 个）、J1 只有 6 个脚（真实 20 个），
// SW1 还标着 GPIO0（已改 GPIO3）—— 照那张图接线会出错。
// EDA 里的图才是工程本体，导出它才能保证文档和实物一致。
//
// 用法：
//   python tools/lceda/lceda.py js tools/lceda/export_drawings.js \
//     --args '{"projectId":"...","schematicName":"SCH-EnvMon","pageName":"P1",
//              "pcbUuid":"...","outDir":"D:/Works/envmon_export"}' --timeout 600000
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const OUT = { steps: [] };
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('e' + Math.random(), ms, r));

async function step(name, fn) {
  try {
    const v = await fn();
    OUT.steps.push({ name, ok: true, value: v });
    return v;
  } catch (e) {
    OUT.steps.push({ name, ok: false, error: String((e && e.message) || e) });
    return undefined;
  }
}

async function saveBlob(uri, blob, fileName) {
  const f = new File([blob], fileName, { type: blob.type || 'image/png' });
  return await eda.sys_FileSystem.saveFileToFileSystem(uri, f);
}

if (!A.projectId || !A.schematicName || !A.pageName) {
  return { fatal: '缺少 projectId / schematicName / pageName' };
}
const outDir = A.outDir || 'D:/Works/envmon_export';

// ---------------- 原理图：整页渲染成 PNG + SVG
const pageUuid = await step('pageUuid', async () => {
  const ss = await eda.dmt_Schematic.getAllSchematicsInfo();
  const s = (ss || []).find(x => x.name === A.schematicName);
  return s && s.page && s.page[0] ? s.page[0].uuid : undefined;
});
OUT.pageUuid = pageUuid;

if (pageUuid) {
  const tabId = await step('openPage', () => eda.dmt_EditorControl.openDocument(pageUuid));
  await sleep(1500);
  await step('waitReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000));
  await step('activatePage', () => eda.dmt_EditorControl.activateDocument(tabId));
  await sleep(1500);
  await step('consistent', () => eda.sch_Document.waitForAllDocsConsistent(60000));

  // 整页区域：A4 横版 10mil 单位，x 0..1169，y -28..800（plan_sch.py 实测标定）
  // region 的字段名是 minX/minY/maxX/maxY（不是 x/y/width/height）
  for (const fmt of ['png', 'svg']) {
    await step('sch_' + fmt, async () => {
      const r = await eda.sch_Document.renderRegion({
        projectId: A.projectId,
        schematicName: A.schematicName,
        pageName: A.pageName,
        region: { minX: 0, minY: -30, maxX: 1170, maxY: 800 },
        width: 2400,
        format: fmt,
      });
      if (!r || !r.ok) throw new Error(JSON.stringify(r && r.error));
      const blob = r.value;
      const saved = await saveBlob(`${outDir}/eda_schematic.${fmt}`, blob,
                                  `eda_schematic.${fmt}`);
      return { saved, size: blob.size, type: blob.type };
    });
  }
}

// ---------------- PCB：画布截图（PCB 侧没有 renderRegion）
if (A.pcbUuid) {
  const ptab = await step('openPcb', () => eda.dmt_EditorControl.openDocument(A.pcbUuid));
  await sleep(2000);
  await step('waitPcbReady', () => eda.dmt_EditorControl.waitForDocumentReady(ptab, 60000));
  await step('activatePcb', () => eda.dmt_EditorControl.activateDocument(ptab));
  await sleep(2000);
  await step('zoomBoard', () => eda.pcb_Document.zoomToBoardOutline());
  await sleep(1500);

  await step('pcb_png', async () => {
    const blob = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(ptab);
    if (!blob) throw new Error('getCurrentRenderedAreaImage 返回空');
    const saved = await saveBlob(`${outDir}/eda_pcb.png`, blob, 'eda_pcb.png');
    return { saved, size: blob.size, type: blob.type };
  });
}

// ---------------- 生产数据 + 3D 模型（用户要下单就能用）
if (A.pcbUuid) {
  for (const [kind, fn, ext] of [
    ['gerber', 'getGerberFile', 'zip'],
    ['pickplace', 'getPickAndPlaceFile', 'csv'],
    ['bom', 'getBomFile', 'csv'],
    ['netlist', 'getNetlistFile', 'txt'],
    ['pdf', 'getPdfFile', 'pdf'],
    ['model3d', 'get3DFile', 'zip'],
    ['shell3d', 'get3DShellFile', 'zip'],
    ['dxf', 'getDxfFile', 'dxf'],
  ]) {
    await step('mfg_' + kind, async () => {
      const f = await eda.pcb_ManufactureData[fn]();
      if (!f) return { skipped: '返回空' };
      const saved = await saveBlob(`${outDir}/EnvMon_${kind}.${ext}`, f, f.name);
      return { saved, name: f.name, size: f.size };
    });
  }
}

return OUT;
