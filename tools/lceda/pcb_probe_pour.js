// 查覆铜是否真的灌注了：POUR 边框几条、POURED 填充结果几条、每条覆铜的铜区是否存在。
const out = {};

function val(o, g) { try { return o && typeof o[g] === 'function' ? o[g]() : undefined; } catch (e) { return undefined; } }
async function guard(n, f) { try { out[n] = await f(); } catch (e) { out[n + '_error'] = String(e.message || e); } }

await guard('pourOutlines', async () => (await eda.pcb_PrimitivePour.getAllPrimitiveId() || []).length);
await guard('pouredFills', async () => (await eda.pcb_PrimitivePoured.getAllPrimitiveId() || []).length);

await guard('pourDetail', async () => {
  const all = await eda.pcb_PrimitivePour.getAll();
  return (all || []).map(p => {
    let regionArea = null;
    try {
      const r = p.getCopperRegion ? p.getCopperRegion() : null;
      if (r && r.getSource) {
        const src = r.getSource();
        regionArea = Array.isArray(src) ? src.length : String(src).length;
      } else if (r) {
        regionArea = 'object';
      }
    } catch (e) { regionArea = 'err:' + String(e.message || e); }
    return {
      id: val(p, 'getState_PrimitiveId'),
      net: val(p, 'getState_Net'),
      layer: val(p, 'getState_Layer'),
      fillMethod: val(p, 'getState_PourFillMethod'),
      preserveSilos: val(p, 'getState_PreserveSilos'),
      priority: val(p, 'getState_PourPriority'),
      width: val(p, 'getState_LineWidth'),
      copperRegion: regionArea,
    };
  });
});

// 上一轮 rebuildAllCopperRegions 的返回
await guard('rebuild', () => eda.pcb_PrimitivePour.rebuildAllCopperRegions());
await guard('pouredAfter', async () => (await eda.pcb_PrimitivePoured.getAllPrimitiveId() || []).length);

return out;
