// 验证"画线坐标"与"焊盘坐标"是否同一套坐标系。
// 手段：在已知焊盘位置画一条 1mil 短线，回读它的坐标；再问一次画布原点偏移。
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const out = {};

function val(o, g) { try { return o && typeof o[g] === 'function' ? o[g]() : undefined; } catch (e) { return undefined; } }

try { out.canvasOrigin = await eda.pcb_Document.getCanvasOrigin(); }
catch (e) { out.canvasOrigin_error = String(e.message || e); }

const px = A.x, py = A.y;
try { out.padToCanvas = await eda.pcb_Document.convertDataOriginToCanvasOrigin(px, py); }
catch (e) { out.padToCanvas_error = String(e.message || e); }
try { out.canvasToPad = await eda.pcb_Document.convertCanvasOriginToDataOrigin(px, py); }
catch (e) { out.canvasToPad_error = String(e.message || e); }

// 在焊盘坐标处画一条 1mil 的线，立刻回读
let made = null;
try {
  const ln = await eda.pcb_PrimitiveLine.create('', 1, px, py, px + 1, py, 4, false);
  made = {
    id: val(ln, 'getState_PrimitiveId'),
    startX: val(ln, 'getState_StartX'), startY: val(ln, 'getState_StartY'),
    endX: val(ln, 'getState_EndX'), endY: val(ln, 'getState_EndY'),
    layer: val(ln, 'getState_Layer'), net: val(ln, 'getState_Net'),
  };
} catch (e) { out.create_error = String(e.message || e); }
out.created = made;

// 回读这条线（重新 get）
if (made && made.id) {
  try {
    const g = await eda.pcb_PrimitiveLine.get(made.id);
    out.readback = {
      startX: val(g, 'getState_StartX'), startY: val(g, 'getState_StartY'),
      endX: val(g, 'getState_EndX'), endY: val(g, 'getState_EndY'),
      layer: val(g, 'getState_Layer'),
    };
  } catch (e) { out.readback_error = String(e.message || e); }
  // 清理这条测试线
  await eda.pcb_PrimitiveLine.delete([made.id]).catch(() => false);
}

// 顺便回读几条已画的真实走线，和计划对账
try {
  const ids = await eda.pcb_PrimitiveLine.getAllPrimitiveId();
  const all = await eda.pcb_PrimitiveLine.getAll();
  const withNet = (all || []).filter(l => (val(l, 'getState_Net') || '').length > 0);
  out.existingTraces = withNet.length;
  out.firstTraces = withNet.slice(0, 3).map(l => ({
    net: val(l, 'getState_Net'), layer: val(l, 'getState_Layer'),
    x1: val(l, 'getState_StartX'), y1: val(l, 'getState_StartY'),
    x2: val(l, 'getState_EndX'), y2: val(l, 'getState_EndY'),
    w: val(l, 'getState_LineWidth'),
  }));
} catch (e) { out.existing_error = String(e.message || e); }

return out;
