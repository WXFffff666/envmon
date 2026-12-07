// 排查"所有焊盘 sealed"：看画布上有没有区域(REGION)/禁止区把整板封住，以及焊盘层级分布。
const out = {};

async function guard(name, fn) {
  try { out[name] = await fn(); } catch (e) { out[name + '_error'] = String((e && e.message) || e); }
}

await guard('regions', async () => {
  const ids = await eda.pcb_PrimitiveRegion.getAllPrimitiveId();
  const all = await eda.pcb_PrimitiveRegion.getAll();
  return (all || []).map(r => ({
    id: r.getState_PrimitiveId ? r.getState_PrimitiveId() : null,
    layer: r.getState_Layer ? r.getState_Layer() : null,
    type: r.getState_RegionType ? r.getState_RegionType() : null,
    net: r.getState_Net ? r.getState_Net() : null,
  }));
});

await guard('fills', async () => (await eda.pcb_PrimitiveFill.getAllPrimitiveId() || []).length);
await guard('lines', async () => (await eda.pcb_PrimitiveLine.getAllPrimitiveId() || []).length);
await guard('vias', async () => (await eda.pcb_PrimitiveVia.getAllPrimitiveId() || []).length);
await guard('pours', async () => (await eda.pcb_PrimitivePour.getAllPrimitiveId() || []).length);
await guard('polylines', async () => (await eda.pcb_PrimitivePolyline.getAllPrimitiveId() || []).length);

await guard('padLayers', async () => {
  const all = await eda.pcb_PrimitivePad.getAll();
  const by = {};
  let noNet = 0;
  for (const p of all || []) {
    const l = p.getState_Layer ? p.getState_Layer() : '?';
    by[l] = (by[l] || 0) + 1;
    const n = p.getState_Net ? p.getState_Net() : '';
    if (!n) noNet++;
  }
  return { total: (all || []).length, byLayer: by, padsWithoutNet: noNet };
});

// 板框范围 vs 器件范围
await guard('bboxAll', async () => {
  const ids = await eda.pcb_PrimitiveComponent.getAllPrimitiveId();
  const bb = await eda.pcb_Primitive.getPrimitivesBBox(ids);
  return bb;
});

return out;
