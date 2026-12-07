// 查板框是否被编辑器识别：getPrimitiveBoardLine 是否返回内容、layer 11 上有几条折线。
const out = {};

try {
  out.boardLine = await eda.pcb_Primitive.getPrimitiveBoardLine();
} catch (e) {
  out.boardLine_error = String((e && e.message) || e);
}

try {
  const ids = await eda.pcb_PrimitivePolyline.getAllPrimitiveId();
  const all = await eda.pcb_PrimitivePolyline.getAll();
  const byId = {};
  for (const p of all || []) {
    const id = p.getState_PrimitiveId ? p.getState_PrimitiveId() : null;
    if (id) byId[id] = p;
  }
  out.polylineCount = (ids || []).length;
  out.polylines = (ids || []).map(id => {
    const p = byId[id];
    if (!p) return { id };
    const poly = p.getState_Polygon ? p.getState_Polygon() : null;
    let src = null;
    try { src = poly && poly.getSource ? poly.getSource() : null; } catch (e) { src = 'err'; }
    return {
      id,
      layer: p.getState_Layer ? p.getState_Layer() : null,
      net: p.getState_Net ? p.getState_Net() : null,
      width: p.getState_LineWidth ? p.getState_LineWidth() : null,
      src: Array.isArray(src) ? src.slice(0, 12) : src,
    };
  });
} catch (e) {
  out.polylines_error = String((e && e.message) || e);
}

try {
  out.padCount = (await eda.pcb_PrimitivePad.getAllPrimitiveId() || []).length;
} catch (e) {
  out.padCount_error = String((e && e.message) || e);
}

try {
  out.rats = await eda.pcb_Document.getRatlines({ page: 1, itemsOfPage: 3 });
} catch (e) {
  out.rats_error = String((e && e.message) || e);
}

return out;
