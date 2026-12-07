// 通用操作执行器：按 Python 给的 op 列表逐个调用 Source 接口，返回每个 op 的结果。
//
// 为什么要分批发：Windows 命令行上限约 32KB，整份计划塞不进 --args。
// 所以 Python 端按长度切批，本脚本只负责"执行这一批 + 如实汇报每一条的成败"。
//
// 关键：`eda.sch_Source*` 系列返回的是**自带信封** `{ ok, value } | { ok, error }`，
// 外层 CLI 的 ok:true 只代表"代码跑完了"。所以这里必须再看内层 ok，否则
// 写入失败会被当成成功——这正是 cli-for-ai.md 第 2 条要求的"检查每个响应的 ok"。
//
// args:
//   { projectId, schematicName, pageName,
//     ops: [ {op:'place'|'geom'|'wire'|'nc'|'compGet', ...}, ... ] }
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const P = args.projectId;
const S = args.schematicName;
const G = args.pageName;
const ops = args.ops || [];

if (!P || !S || !G) {
  return { fatal: 'projectId / schematicName / pageName 必须同时给出' };
}

const ident = () => ({ projectId: P, schematicName: S, pageName: G });

function unwrap(v) {
  // Source 接口自带 { ok, value } / { ok, error } 信封
  if (v && typeof v === 'object' && Object.prototype.hasOwnProperty.call(v, 'ok')) {
    if (v.ok === false) {
      const e = v.error || {};
      return { fail: (e.code ? e.code + ': ' : '') + (e.message || JSON.stringify(e)) };
    }
    return { value: v.value };
  }
  return { value: v };
}

const results = [];
for (let i = 0; i < ops.length; i++) {
  const o = ops[i] || {};
  const rec = { i, op: o.op, tag: o.tag || null };
  try {
    let raw;
    if (o.op === 'place') {
      const opt = {
        ...ident(),
        libraryUuid: o.libraryUuid,
        name: o.name,
        x: o.x,
        y: o.y,
        designator: o.designator,
        rotation: o.rotation || 0,
        mirror: !!o.mirror,
      };
      if (o.properties && Object.keys(o.properties).length) opt.properties = o.properties;
      if (o.subPartName) opt.subPartName = o.subPartName;
      raw = await eda.sch_SourcePrimitiveComponent.add(opt);
    } else if (o.op === 'geom') {
      raw = await eda.sch_SourcePin.getGeometry({ ...ident(), primitiveId: o.primitiveId });
    } else if (o.op === 'wire') {
      const opt = { ...ident(), line: o.line };
      if (o.net) opt.net = o.net;
      raw = await eda.sch_SourcePrimitiveWire.add(opt);
    } else if (o.op === 'nc') {
      raw = await eda.sch_SourcePin.setNoConnect({
        ...ident(), primitiveId: o.primitiveId, pinId: o.pinId,
        noConnect: o.noConnect !== false,
      });
    } else if (o.op === 'compGet') {
      raw = await eda.sch_SourcePrimitiveComponent.get({ ...ident(), primitiveId: o.primitiveId });
    } else if (o.op === 'remove') {
      raw = await eda.sch_SourcePrimitiveComponent.remove({
        ...ident(), primitiveId: o.primitiveId, withWires: !!o.withWires,
      });
    } else if (o.op === 'persist') {
      // 只解决"磁盘文件是否最新"，参数是 { projectId }
      raw = await eda.sch_SourceDocument.waitForPersistReady({ projectId: P });
    } else if (o.op === 'consistent') {
      raw = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: o.timeoutMs || 60000 });
    } else if (o.op === 'closeDoc') {
      raw = await eda.dmt_EditorControl.closeDocument(o.docUuid);
    } else if (o.op === 'activateDoc') {
      raw = await eda.dmt_EditorControl.activateDocument(o.docUuid);
    } else if (o.op === 'openDoc') {
      // 画布类接口（网表 / DRC / 导出）的前置条件：必须先把图页打开并等它就绪
      const tabId = await eda.dmt_EditorControl.openDocument(o.docUuid);
      if (!tabId) throw new Error('openDocument 返回 undefined');
      const ready = await eda.dmt_EditorControl.waitForDocumentReady(tabId, o.timeoutMs || 30000);
      raw = { tabId, ready: !!ready };
    } else if (o.op === 'label') {
      // 独立网络标签（不是导线上的网名），用来直接给引脚/端点命名
      raw = await eda.sch_SourcePrimitiveAttribute.addNetLabel({
        ...ident(), net: o.net, x: o.x, y: o.y,
        rotation: o.rotation || 0, mirror: !!o.mirror,
      });
    } else if (o.op === 'netlist') {
      // 注意：默认 'JLCEDA' 返回 JSON（连接关系在 components[].pins，没有顶层 nets），
      // 要按网络分组的文本网表必须显式传 'Protel2'
      raw = await eda.sch_Netlist.getNetlist(o.type || 'Protel2');
    } else if (o.op === 'png') {
      const file = await eda.sch_ManufactureData.getPngFile(
        o.fileName || undefined,
        o.width || o.height ? { width: o.width, height: o.height } : undefined);
      if (!file) throw new Error('getPngFile 返回空');
      const saved = await eda.sys_FileSystem.saveFileToFileSystem(o.uri, file);
      raw = { saved, name: file.name || o.fileName, size: file.size };
    } else if (o.op === 'compUpdate') {
      raw = await eda.sch_SourcePrimitiveComponent.update({ ...ident(), ...o.payload });
    } else if (o.op === 'netlistWait') {
      raw = await eda.sch_Document.waitForAllDocsConsistent();
    } else {
      throw new Error('未知 op: ' + o.op);
    }

    const u = unwrap(raw);
    if (u.fail) {
      rec.ok = false;
      rec.error = u.fail;
    } else {
      rec.ok = true;
      // consistent 这类接口自带 { ok, timeout, details } 结果对象，原样带回更有用
      rec.value = (o.op === 'consistent') ? raw : u.value;
    }
  } catch (e) {
    rec.ok = false;
    rec.error = String((e && e.message) || e);
  }
  results.push(rec);
}

return {
  done: results.length,
  okCount: results.filter(r => r.ok).length,
  failCount: results.filter(r => !r.ok).length,
  results,
};
