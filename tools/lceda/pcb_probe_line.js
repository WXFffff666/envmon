// 取一条被判违规的走线，读它的真实几何/网络，和焊盘位置对照。
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const out = {};
function val(o, g) { try { return o && typeof o[g] === 'function' ? o[g]() : undefined; } catch (e) { return undefined; } }

const id = A.id;
try {
  const ln = await eda.pcb_PrimitiveLine.get(id);
  out.line = {
    id,
    net: val(ln, 'getState_Net'),
    layer: val(ln, 'getState_Layer'),
    x1: val(ln, 'getState_StartX'), y1: val(ln, 'getState_StartY'),
    x2: val(ln, 'getState_EndX'), y2: val(ln, 'getState_EndY'),
    w: val(ln, 'getState_LineWidth'),
  };
} catch (e) { out.line_error = String(e.message || e); }

// 列出该网络全部走线，看它们整体走向
try {
  const all = await eda.pcb_PrimitiveLine.getAll();
  const net = out.line && out.line.net;
  const same = (all || []).filter(l => (val(l, 'getState_Net') || '') === net);
  out.sameNetCount = same.length;
  out.sameNetSample = same.slice(0, 5).map(l => ({
    layer: val(l, 'getState_Layer'),
    x1: Math.round(val(l, 'getState_StartX')), y1: Math.round(val(l, 'getState_StartY')),
    x2: Math.round(val(l, 'getState_EndX')), y2: Math.round(val(l, 'getState_EndY')),
  }));
  // 该网络的焊盘位置（从器件焊盘里筛）
  const pads = await eda.pcb_PrimitivePad.getAll();
  const mine = (pads || []).filter(p => (val(p, 'getState_Net') || '') === net);
  out.padCount = mine.length;
  out.padSample = mine.slice(0, 6).map(p => ({
    num: val(p, 'getState_PadNumber'),
    x: Math.round(val(p, 'getState_X')), y: Math.round(val(p, 'getState_Y')),
    layer: val(p, 'getState_Layer'),
    pad: val(p, 'getState_Pad'),
  }));
} catch (e) { out.list_error = String(e.message || e); }

return out;
