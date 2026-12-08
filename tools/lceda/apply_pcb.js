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
      // ['R', x, y, w, h, rotation, cornerRadius] —— 注意 TPcbSinglePolygon 规范中 (x, y) 为【左上角】，
      // 矩形向下延伸到 y - h；传入底边 o.y 时左上角必须为 (o.y || 0) + o.h！
      const poly = eda.pcb_MathPolygon.createPolygon(
        ['R', o.x || 0, (o.y || 0) + o.h, o.w, o.h, 0, o.r || 0]);
      if (!poly) throw new Error('createPolygon 返回 undefined，检查参数');
      const pl = await eda.pcb_PrimitivePolyline.create(
        o.net || '', o.layer != null ? o.layer : 11, poly, o.lineWidth || 4, false);
      out = { primitiveId: val(pl, 'getState_PrimitiveId'), layer: val(pl, 'getState_Layer') };

    } else if (o.op === 'keepout') {
      // 禁止布线/禁止铺铜区（例如 ESP32 天线净空），rules 默认 [5,6,7] = 禁走线+禁填充+禁覆铜（不禁元件以免 U1 自身报错）
      const poly = eda.pcb_MathPolygon.createPolygon(
        ['R', o.x || 0, (o.y || 0) + o.h, o.w, o.h, 0, o.r || 0]);
      if (!poly) throw new Error('createPolygon 返回 undefined');
      const reg = await eda.pcb_PrimitiveRegion.create(
        o.layer != null ? o.layer : 12, poly, o.rules || [5, 6, 7],
        o.name || 'Antenna_Keepout', o.lineWidth || 6, false);
      out = { primitiveId: val(reg, 'getState_PrimitiveId'), layer: val(reg, 'getState_Layer') };

    } else if (o.op === 'cleanKeepouts') {
      const ids = await eda.pcb_PrimitiveRegion.getAllPrimitiveId();
      out = { found: (ids || []).length,
              deleted: (ids || []).length ? await eda.pcb_PrimitiveRegion.delete(ids) : true };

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
      // 同 outline：['R', x, y, w, h, ...] 的 (x, y) 是左上角，底边为 o.y 时左上角 Y = (o.y || 0) + o.h。
      const poly = eda.pcb_MathPolygon.createPolygon(
        ['R', o.x || 0, (o.y || 0) + o.h, o.w, o.h, 0, o.r || 0]);
      if (!poly) throw new Error('createPolygon 返回 undefined');
      // preserveSilos（保留孤岛）默认给 true：
      // 传 false 时，填充引擎会把"没连到本网络焊盘"的铜当孤岛删掉；
      // 一旦它判定铜皮没连上 GND 焊盘，整片铜就全被删 → pourFill 变成空数组，
      // 表现就是"覆铜建得出来但一点铜都没有"（实测三种填充方式都是空）。
      const p = await eda.pcb_PrimitivePour.create(
        o.net, o.layer, poly, o.fillMethod || 'solid',
        o.preserveSilos === false ? false : true,
        o.name || 'GND_Plane',
        o.priority != null ? o.priority : 0, o.lineWidth || 8, false);
      out = { primitiveId: val(p, 'getState_PrimitiveId'), layer: val(p, 'getState_Layer') };

    } else if (o.op === 'rebuildPour') {
      out = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();

    } else if (o.op === 'rebuildPourLayer') {
      out = await eda.pcb_PrimitivePour.rebuildCopperRegionsByLayer(o.layer);

    } else if (o.op === 'rebuildEachPour') {
      // 用覆铜对象自身的 rebuildCopperRegion()（类型定义里有这个方法），
      // 静态的 rebuildAllCopperRegions / rebuildCopperRegionsByLayer 实测都返回空。
      const all = await eda.pcb_PrimitivePour.getAll();
      const res = [];
      for (const p of all || []) {
        const id = val(p, 'getState_PrimitiveId');
        const layer = val(p, 'getState_Layer');
        try {
          const r = (typeof p.rebuildCopperRegion === 'function')
            ? await p.rebuildCopperRegion() : 'no-method';
          res.push({ id, layer, ok: true, ret: (r === undefined ? 'undefined' : String(r)) });
        } catch (e) {
          res.push({ id, layer, ok: false, error: String(e.message || e) });
        }
      }
      out = res;

    } else if (o.op === 'overwriteRules') {
      // 覆写当前规则配置。传的必须是 config 的**内容**，不是 {config,name} 外壳
      // （传外壳会返回 false，看着像"系统配置不许改"，其实是参数形态不对）。
      const cfg = (o.config && o.config.config) ? o.config.config : o.config;
      out = await eda.pcb_Drc.overwriteCurrentRuleConfiguration(cfg);

    } else if (o.op === 'getRules') {
      out = await eda.pcb_Drc.getCurrentRuleConfiguration();

    } else if (o.op === 'setRules') {
      // 系统预置配置（JLCPCB Capability）不允许覆写，只能另存为自定义配置。
      // 所以要传 config 的**内容**（不是 {config, name} 外壳）+ 新名字。
      const cfg = (o.config && o.config.config) ? o.config.config : o.config;
      out = await eda.pcb_Drc.saveRuleConfiguration(cfg, o.name || 'EnvMon 8mil', true);

    } else if (o.op === 'cleanAllTraces') {
      // 彻底清：删掉铜层(1/2)上的**所有**线 + 所有过孔。
      // 之前只删"有网络名"的线，前几轮若留下了 net 为空的线，就会一直累积，
      // 表现为 DRC 里一堆 Track↔Pad 违规怎么也降不下去。
      // 板框在 BOARD_OUTLINE(11) 层、是 POLY 不是 LINE，不受影响。
      const lineIds = await eda.pcb_PrimitiveLine.getAllPrimitiveId();
      const lines = await eda.pcb_PrimitiveLine.getAll();
      const byId = {};
      for (const p of lines || []) byId[val(p, 'getState_PrimitiveId')] = p;
      const victims = (lineIds || []).filter(id => {
        const L = val(byId[id], 'getState_Layer');
        return L === 1 || L === 2;
      });
      const viaIds = await eda.pcb_PrimitiveVia.getAllPrimitiveId();
      out = {
        linesFound: (lineIds || []).length,
        linesVictim: victims.length,
        linesDeleted: victims.length ? await eda.pcb_PrimitiveLine.delete(victims) : true,
        viasFound: (viaIds || []).length,
        viasDeleted: (viaIds || []).length ? await eda.pcb_PrimitiveVia.delete(viaIds) : true,
      };

    } else if (o.op === 'countTraces') {
      const lineIds = await eda.pcb_PrimitiveLine.getAllPrimitiveId();
      const lines = await eda.pcb_PrimitiveLine.getAll();
      const byId = {};
      for (const p of lines || []) byId[val(p, 'getState_PrimitiveId')] = p;
      let withNet = 0, noNet = 0;
      for (const id of lineIds || []) {
        const L = val(byId[id], 'getState_Layer');
        if (L !== 1 && L !== 2) continue;
        const n = val(byId[id], 'getState_Net');
        if (n && String(n).length) withNet += 1; else noNet += 1;
      }
      out = { total: (lineIds || []).length, withNet, noNet,
              vias: (await eda.pcb_PrimitiveVia.getAllPrimitiveId() || []).length };

    } else if (o.op === 'setPadWelding') {
      // 同网络焊盘与覆铜的连接方式。默认不是直连，导致覆铜把铜皮判成"连不到焊盘"的孤岛。
      const ids = await eda.pcb_PrimitivePad.getAllPrimitiveId();
      const all = await eda.pcb_PrimitivePad.getAll();
      const byId = {};
      for (const p of all || []) byId[val(p, 'getState_PrimitiveId')] = p;
      const target = [];
      for (const id of ids || []) {
        const p = byId[id];
        if (!p) continue;
        const net = val(p, 'getState_Net');
        if (o.net && String(net) !== o.net) continue;
        target.push(id);
      }
      let done = 0;
      const errs = [];
      for (const id of target) {
        try {
          await eda.pcb_PrimitivePad.modify(id, {
            heatWelding: { connectionMethod: o.method || 'Direct-connected' },
          });
          done += 1;
        } catch (e) {
          errs.push(String(e.message || e).slice(0, 120));
        }
      }
      out = { matched: target.length, done, errors: errs.slice(0, 5) };

    } else if (o.op === 'pouredCount') {
      out = (await eda.pcb_PrimitivePoured.getAllPrimitiveId() || []).length;

    } else if (o.op === 'startRatline') {
      // 触发一次飞线重算。飞线与 DRC 都依赖画布计算，
      // 写完走线不重算就读，会拿到布线前的旧状态。
      out = await eda.pcb_Document.startCalculatingRatline();

    } else if (o.op === 'ratlineStatus') {
      out = await eda.pcb_Document.getCalculatingRatlineStatus();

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

    } else if (o.op === 'trace') {
      // 走线：layer 1=顶层铜 2=底层铜
      const ln = await eda.pcb_PrimitiveLine.create(
        o.net, o.layer, o.x1, o.y1, o.x2, o.y2, o.width || 8, false);
      out = { primitiveId: val(ln, 'getState_PrimitiveId') };

    } else if (o.op === 'via') {
      out = await eda.pcb_PrimitiveVia.create(
        o.net, o.x, o.y, o.hole || 12, o.dia || 24, 0, null, null, false)
        .then(v => ({ primitiveId: val(v, 'getState_PrimitiveId') }));

    } else if (o.op === 'cleanTraces') {
      // 删掉所有挂了网络的走线与过孔（GND 铺铜由 cleanPours 负责）。器件与安装孔不受影响。
      const lineIds = await eda.pcb_PrimitiveLine.getAllPrimitiveId();
      const lines = await eda.pcb_PrimitiveLine.getAll();
      const byId = {};
      for (const p of lines || []) byId[val(p, 'getState_PrimitiveId')] = p;
      const badLines = (lineIds || []).filter(id => {
        const n = val(byId[id], 'getState_Net');
        return n && String(n).length > 0;
      });
      const viaIds = await eda.pcb_PrimitiveVia.getAllPrimitiveId();
      out = {
        linesFound: (lineIds || []).length,
        linesVictim: badLines.length,
        linesDeleted: badLines.length ? await eda.pcb_PrimitiveLine.delete(badLines) : true,
        viasDeleted: (viaIds || []).length ? await eda.pcb_PrimitiveVia.delete(viaIds) : true,
      };

    } else if (o.op === 'closeDoc') {
      out = await eda.dmt_EditorControl.closeDocument(o.docUuid);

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
      const pouredIds = await eda.pcb_PrimitivePoured.getAllPrimitiveId().catch(() => []);
      if ((pouredIds || []).length) {
        await eda.pcb_PrimitivePoured.delete(pouredIds).catch(() => false);
      }
      const ids = await eda.pcb_PrimitivePour.getAllPrimitiveId();
      out = { found: (ids || []).length, pouredCleaned: (pouredIds || []).length,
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
