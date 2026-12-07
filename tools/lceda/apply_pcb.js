// PCB 操作执行器：按 op 列表调 pcb_* 接口，逐条回报。
//
// 与 apply_ops.js 分工相同：Python 算坐标与顺序，这里只负责调 API 并把成败如实带回。
// PCB 的返回值有两类：
//   · 返回**图元对象**（如 pcb_PrimitivePolyline.create）—— 要用 getState_* 取字段；
//   · 返回**普通值**（如 pcb_Drc.check、pcb_Document.importChanges）。
// 下面统一用 val() 兜住，不让某个接口的返回形状差异把整批搞崩。
//
// 坐标单位：PCB 一律 **mil**（easyeda-format.md：PCB 文档用 mil）。
// 1 mm = 39.3701 mil。
//
// args: { ops: [ {...}, ... ] }
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const ops = A.ops || [];
const results = [];

function val(v, getter) {
  if (v && typeof v === 'object' && typeof v[getter] === 'function') return v[getter]();
  return undefined;
}

// designator -> primitiveId（batch 内缓存）
let compMap = null;
async function ensureCompMap() {
  if (compMap) return compMap;
  const all = await eda.pcb_PrimitiveComponent.getAll();
  compMap = {};
  for (const c of all || []) {
    const des = val(c, 'getState_Designator');
    const id = val(c, 'getState_PrimitiveId');
    if (des && id) compMap[des] = id;
  }
  return compMap;
}

const MM = 39.3701;

for (let i = 0; i < ops.length; i++) {
  const o = ops[i] || {};
  const rec = { i, op: o.op, tag: o.tag || null };
  try {
    let out;

    if (o.op === 'openDoc') {
      const tabId = await eda.dmt_EditorControl.openDocument(o.docUuid);
      if (!tabId) throw new Error('openDocument 返回 undefined');
      const ready = await eda.dmt_EditorControl.waitForDocumentReady(tabId, o.timeoutMs || 60000);
      out = { tabId, ready: !!ready };

    } else if (o.op === 'importChanges') {
      out = await eda.pcb_Document.importChanges(o.schUuid, true);

    } else if (o.op === 'copperLayers') {
      out = await eda.pcb_Layer.setTheNumberOfCopperLayers(o.layers || 2);

    } else if (o.op === 'outline') {
      // ['R', x, y, w, h, rotation, cornerRadius] —— 圆角矩形，直接就是板框
      const poly = eda.pcb_MathPolygon.createPolygon(
        ['R', o.x || 0, o.y || 0, o.w, o.h, 0, o.r || 0]);
      if (!poly) throw new Error('createPolygon 返回 undefined，检查参数');
      const pl = await eda.pcb_PrimitivePolyline.create(
        o.net || '', o.layer != null ? o.layer : 11, poly, o.lineWidth || 4, false);
      out = { primitiveId: val(pl, 'getState_PrimitiveId'), layer: val(pl, 'getState_Layer') };

    } else if (o.op === 'hole') {
      // 非金属化安装孔：焊盘外形 = 孔径，不产生环状铜
      const d = o.d;
      const pad = await eda.pcb_PrimitivePad.create(
        o.layer != null ? o.layer : 12, o.number || '', o.x, o.y, 0,
        ['ELLIPSE', d, d], '', ['ROUND', d], 0, 0, 0, !!o.metallization, 0);
      out = { primitiveId: val(pad, 'getState_PrimitiveId') };

    } else if (o.op === 'move') {
      const m = await ensureCompMap();
      const id = m[o.designator];
      if (!id) throw new Error('PCB 上没找到器件 ' + o.designator);
      const prop = { x: o.x, y: o.y };
      if (o.rotation != null) prop.rotation = o.rotation;
      await eda.pcb_PrimitiveComponent.modify(id, prop);
      out = { primitiveId: id };

    } else if (o.op === 'anchors') {
      // 读当前锚点坐标。校正算法必须用「当前锚点 + (目标中心 - 实测中心)」，
      // 直接把锚点设成目标中心是错的（封装原点不在几何中心，会一直差同一个量）。
      const m = await ensureCompMap();
      const all = await eda.pcb_PrimitiveComponent.getAll();
      const byId = {};
      for (const c of all || []) byId[val(c, 'getState_PrimitiveId')] = c;
      out = {};
      for (const ref of o.refs || []) {
        const c = byId[m[ref]];
        out[ref] = c ? { x: val(c, 'getState_X'), y: val(c, 'getState_Y'),
                         rotation: val(c, 'getState_Rotation') } : null;
      }

    } else if (o.op === 'bbox') {
      const m = await ensureCompMap();
      const ids = (o.refs || []).map(r => {
        if (!m[r]) throw new Error('PCB 上没找到器件 ' + r);
        return m[r];
      });
      const bb = await eda.pcb_Primitive.getPrimitivesBBox(ids);
      out = bb ? { minX: bb.minX, minY: bb.minY, maxX: bb.maxX, maxY: bb.maxY } : null;

    } else if (o.op === 'pour') {
      const poly = eda.pcb_MathPolygon.createComplexPolygon([
        eda.pcb_MathPolygon.createPolygon(['R', o.x || 0, o.y || 0, o.w, o.h, 0, o.r || 0]),
      ]);
      if (!poly) throw new Error('createComplexPolygon 返回 undefined');
      const p = await eda.pcb_PrimitivePour.create(
        o.net, o.layer, poly, 'solid', false, o.name || 'GND_Plane',
        o.priority != null ? o.priority : 0, o.lineWidth || 8, false);
      out = { primitiveId: val(p, 'getState_PrimitiveId'), layer: val(p, 'getState_Layer') };

    } else if (o.op === 'rebuildPour') {
      out = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();

    } else if (o.op === 'drc') {
      if (o.verbose) {
        out = await eda.pcb_Drc.checkDetailed(true, false, true);
      } else {
        out = await eda.pcb_Drc.check(true, false, false);
      }

    } else if (o.op === 'nets') {
      out = await eda.pcb_Net.getAllNetsName();

    } else if (o.op === 'unrouted') {
      // 统计还没布线的飞线数量，作为"是否布线完成"的判据
      const rl = await eda.pcb_Document.getRatlines({ page: 1, itemsOfPage: 1 });
      out = rl;

    } else if (o.op === 'autoRoute') {
      out = await eda.pcb_Document.autoRouting(o.props || undefined);

    } else if (o.op === 'cleanOutline') {
      // 只删 BOARD_OUTLINE(11) 上的折线，别碰器件焊盘与丝印
      const ids = await eda.pcb_PrimitivePolyline.getAllPrimitiveId();
      const all = await eda.pcb_PrimitivePolyline.getAll();
      const byId = {};
      for (const p of all || []) byId[val(p, 'getState_PrimitiveId')] = p;
      const victims = (ids || []).filter(id => val(byId[id], 'getState_Layer') === 11);
      out = { found: (ids || []).length, victims: victims.length,
              deleted: victims.length ? await eda.pcb_PrimitivePolyline.delete(victims) : true };

    } else if (o.op === 'activateDoc') {
      // ⚠️ 参数是 **tabId**（openDocument 的返回值），不是文档 UUID。
      // 传文档 UUID 会静默返回 false，PCB 没激活，自动布线就会"完成"但一根线不出。
      out = await eda.dmt_EditorControl.activateDocument(o.tabId || o.docUuid);

    } else if (o.op === 'startAutoRoute') {
      // 作业模型：立即返回 jobId，不阻塞；ULTRA_FAST 走极速引擎，网络范围由 engineConfig 控制。
      // 前置条件：PCB 必须是**当前激活**文档，否则作业会停在 fan-out（实测踩过）。
      out = await eda.pcb_Document.startAutoRouting(o.props || undefined);

    } else if (o.op === 'jobStatus') {
      out = await eda.pcb_Document.getAutoJobStatus(o.jobId);

    } else if (o.op === 'jobLog') {
      out = await eda.pcb_Document.getAutoJobLog(o.jobId);

    } else if (o.op === 'cancelJob') {
      out = await eda.pcb_Document.cancelAutoJob(o.jobId);

    } else if (o.op === 'signalLayers') {
      const layers = await eda.pcb_Layer.getAllLayers();
      out = (layers || [])
        .filter(l => l && (l.type === 'SIGNAL' || l.layerType === 'SIGNAL'))
        .map(l => ({ id: l.id, name: l.layerName || l.name, status: l.layerStatus }));

    } else if (o.op === 'cleanPours') {
      const ids = await eda.pcb_PrimitivePour.getAllPrimitiveId();
      out = { found: (ids || []).length,
              deleted: (ids || []).length ? await eda.pcb_PrimitivePour.delete(ids) : true };

    } else if (o.op === 'cleanHoles') {
      // 自制安装孔的特征：焊盘编号为空 且 无网络。器件封装焊盘都有编号，不会被误删。
      const ids = await eda.pcb_PrimitivePad.getAllPrimitiveId();
      const all = await eda.pcb_PrimitivePad.getAll();
      const byId = {};
      for (const p of all || []) byId[val(p, 'getState_PrimitiveId')] = p;
      const victims = (ids || []).filter(id => {
        const p = byId[id];
        if (!p) return false;
        const num = val(p, 'getState_PadNumber');
        const net = val(p, 'getState_Net');
        return (num === '' || num == null) && (net === '' || net == null);
      });
      out = { found: (ids || []).length, victims: victims.length,
              deleted: victims.length ? await eda.pcb_PrimitivePad.delete(victims) : true };

    } else if (o.op === 'snapshot') {
      // PCB 侧没有 PNG/SVG 导出接口，用画布渲染图当视觉校验（Blob 存盘）
      const blob = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(o.tabId || undefined);
      if (!blob) throw new Error('getCurrentRenderedAreaImage 返回空');
      const f = new File([blob], 'pcb_canvas.png', { type: blob.type || 'image/png' });
      const saved = await eda.sys_FileSystem.saveFileToFileSystem(o.uri, f);
      out = { saved, size: blob.size, type: blob.type };

    } else if (o.op === 'pdf') {
      const f = await eda.pcb_ManufactureData.getPdfFile(o.fileName || undefined);
      if (!f) throw new Error('getPdfFile 返回空');
      const saved = await eda.sys_FileSystem.saveFileToFileSystem(o.uri, f);
      out = { saved, name: f.name, size: f.size };

    } else if (o.op === 'gerber') {
      const f = await eda.pcb_ManufactureData.getGerberFile(o.fileName || undefined);
      if (!f) throw new Error('getGerberFile 返回空');
      const saved = await eda.sys_FileSystem.saveFileToFileSystem(o.uri, f);
      out = { saved, name: f.name, size: f.size };

    } else if (o.op === 'pickPlace') {
      const f = await eda.pcb_ManufactureData.getPickAndPlaceFile(o.fileName || undefined);
      if (!f) throw new Error('getPickAndPlaceFile 返回空');
      const saved = await eda.sys_FileSystem.saveFileToFileSystem(o.uri, f);
      out = { saved, name: f.name, size: f.size };

    } else if (o.op === 'save') {
      out = await eda.pcb_Document.save();

    } else {
      throw new Error('未知 op: ' + o.op);
    }

    rec.ok = true;
    rec.value = out;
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
  MM,
  results,
};
