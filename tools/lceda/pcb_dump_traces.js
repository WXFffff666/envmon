// 导出板上所有走线与过孔（含网络/层/端点），供 route_close.py 当障碍用。
const out = { traces: [], vias: [] };
function val(o, g) { try { return o && typeof o[g] === 'function' ? o[g]() : undefined; } catch (e) { return undefined; } }

try {
  const lines = await eda.pcb_PrimitiveLine.getAll();
  for (const l of lines || []) {
    const net = val(l, 'getState_Net');
    const layer = val(l, 'getState_Layer');
    if (!net || (layer !== 1 && layer !== 2)) continue;
    out.traces.push({
      net, layer,
      x1: val(l, 'getState_StartX'), y1: val(l, 'getState_StartY'),
      x2: val(l, 'getState_EndX'), y2: val(l, 'getState_EndY'),
      w: val(l, 'getState_LineWidth'),
    });
  }
} catch (e) { out.traces_error = String(e.message || e); }

try {
  const vias = await eda.pcb_PrimitiveVia.getAll();
  for (const v of vias || []) {
    out.vias.push({
      net: val(v, 'getState_Net'),
      x: val(v, 'getState_X'), y: val(v, 'getState_Y'),
      hole: val(v, 'getState_HoleSize'), dia: val(v, 'getState_PadDiameter'),
    });
  }
} catch (e) { out.vias_error = String(e.message || e); }

return out;
