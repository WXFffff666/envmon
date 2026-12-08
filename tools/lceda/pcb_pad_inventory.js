// 导出 PCB 全部焊盘清单（位号/焊盘号/坐标/形状/网络/层），供 Python 网格布线器使用。
//
// 为什么不在 JS 里直接布线：布线要 A* 搜索 + 冲突检测，Python 写起来清晰、可单测；
// 这里只负责把画布上的真实几何如实导出。
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const out = { pads: [], vias: [], pours: [], boardLine: null, errors: [] };

function val(o, g) {
  try { return o && typeof o[g] === 'function' ? o[g]() : undefined; } catch (e) { return undefined; }
}

// 板框
try {
  const ids = await eda.pcb_PrimitivePolyline.getAllPrimitiveId();
  const all = await eda.pcb_PrimitivePolyline.getAll();
  const byId = {};
  for (const p of all || []) byId[val(p, 'getState_PrimitiveId')] = p;
  for (const id of ids || []) {
    const p = byId[id];
    if (!p) continue;
    if (val(p, 'getState_Layer') !== 11) continue;
    const poly = val(p, 'getState_Polygon');
    let src = null;
    try { src = poly && poly.getSource ? poly.getSource() : null; } catch (e) { src = null; }
    out.boardLine = { id, src: Array.isArray(src) ? src : null };
  }
} catch (e) { out.errors.push('boardLine: ' + String(e.message || e)); }

// 位号映射（先读器件，以便按焊盘图元 ID 前 16 位反查所属器件位号 componentRef）
const desByHead = {};
try {
  const comps = await eda.pcb_PrimitiveComponent.getAll();
  out.components = (comps || []).map(c => {
    const id = val(c, 'getState_PrimitiveId');
    const designator = val(c, 'getState_Designator');
    if (id && designator) desByHead[String(id).slice(0, 16)] = designator;
    return {
      id,
      designator,
      x: val(c, 'getState_X'),
      y: val(c, 'getState_Y'),
    };
  });
} catch (e) { out.errors.push('components: ' + String(e.message || e)); }

// 焊盘：先拿全部 id，再逐个取状态，并补上所属器件位号 componentRef
try {
  const ids = await eda.pcb_PrimitivePad.getAllPrimitiveId();
  const all = await eda.pcb_PrimitivePad.getAll();
  const byId = {};
  for (const p of all || []) byId[val(p, 'getState_PrimitiveId')] = p;
  for (const id of ids || []) {
    const p = byId[id];
    if (!p) continue;
    const parentId = val(p, 'getState_ParentComponentPrimitiveId') || null;
    const compRef = (parentId && desByHead[String(parentId).slice(0, 16)])
      || desByHead[String(id).slice(0, 16)] || null;
    out.pads.push({
      id,
      parentId,
      componentRef: compRef,
      number: val(p, 'getState_PadNumber'),
      x: val(p, 'getState_X'),
      y: val(p, 'getState_Y'),
      rotation: val(p, 'getState_Rotation') || 0,
      pad: val(p, 'getState_Pad'),
      net: val(p, 'getState_Net') || '',
      layer: val(p, 'getState_Layer'),
      hole: val(p, 'getState_Hole') || null,
      metallization: !!val(p, 'getState_Metallization'),
    });
  }
} catch (e) { out.errors.push('pads: ' + String(e.message || e)); }

out.counts = { pads: out.pads.length, components: (out.components || []).length };
return out;
