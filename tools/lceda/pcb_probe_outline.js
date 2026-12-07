// 判断编辑器是否把当前图形认作"板框"：zoomToBoardOutline 的返回值是最直接的信号。
const out = {};
try {
  out.zoomToBoardOutline = await eda.pcb_Document.zoomToBoardOutline();
} catch (e) {
  out.zoomToBoardOutline_error = String((e && e.message) || e);
}
try {
  const ids = await eda.pcb_PrimitivePolyline.getAllPrimitiveId();
  out.polylineLayer11 = [];
  const all = await eda.pcb_PrimitivePolyline.getAll();
  for (const p of all || []) {
    const l = p.getState_Layer ? p.getState_Layer() : null;
    if (l === 11) {
      out.polylineLayer11.push(p.getState_PrimitiveId ? p.getState_PrimitiveId() : null);
    }
  }
} catch (e) {
  out.polyline_error = String((e && e.message) || e);
}
try {
  out.lineCount = (await eda.pcb_PrimitiveLine.getAllPrimitiveId() || []).length;
} catch (e) {
  out.line_error = String((e && e.message) || e);
}
try {
  out.tabs = (await eda.dmt_EditorControl.getSplitScreenTree()) ? 'ok' : 'none';
} catch (e) {
  out.tabs_error = String((e && e.message) || e);
}
return out;
