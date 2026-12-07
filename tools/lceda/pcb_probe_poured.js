// 假设：清铺铜只删了"覆铜边框(POUR)"，但"覆铜填充结果(POURED)"还留着 ——
// 那样整板都是铜，自动布线会把每个焊盘判成 sealed。
const out = {};

async function guard(name, fn) {
  try { out[name] = await fn(); } catch (e) { out[name + '_error'] = String((e && e.message) || e); }
}

await guard('pourOutlines', async () => {
  const ids = await eda.pcb_PrimitivePour.getAllPrimitiveId();
  return (ids || []).length;
});

await guard('pouredFills', async () => {
  const ids = await eda.pcb_PrimitivePoured.getAllPrimitiveId();
  return (ids || []).length;
});

await guard('pouredDetail', async () => {
  const all = await eda.pcb_PrimitivePoured.getAll();
  return (all || []).slice(0, 8).map(p => ({
    id: p.getState_PrimitiveId ? p.getState_PrimitiveId() : null,
    layer: p.getState_Layer ? p.getState_Layer() : null,
    net: p.getState_Net ? p.getState_Net() : null,
  }));
});

await guard('fills', async () => (await eda.pcb_PrimitiveFill.getAllPrimitiveId() || []).length);
await guard('regions', async () => (await eda.pcb_PrimitiveRegion.getAllPrimitiveId() || []).length);

return out;
