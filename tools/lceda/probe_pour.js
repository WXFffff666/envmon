// 查铺铜为什么没连到 GND 焊盘：读铺铜的网络/连接方式/是否真的算过连通。
const out = {};
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('y' + Math.random(), ms, r));

const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const pcbUuid = args.pcbUuid;
const tabId = pcbUuid + '@' + args.projectId;

await eda.dmt_EditorControl.openDocument(pcbUuid);
await sleep(1200);
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
await eda.dmt_EditorControl.activateDocument(tabId);
await sleep(1200);

// 1) 铺铜列表 + 它们的网络
try {
  const ids = await eda.pcb_PrimitivePour.getAllPrimitiveId();
  out.pourIds = (ids || []).length;
  const all = await eda.pcb_PrimitivePour.getAll();
  out.pours = (all || []).map(p => {
    const g = (n) => { try { return p['getState_' + n] ? p['getState_' + n]() : undefined; } catch (e) { return undefined; } };
    return {
      id: g('PrimitiveId'),
      net: g('Net'),
      layer: g('Layer'),
      name: g('Name'),
      fillMethod: g('FillMethod'),
      preserveSilos: g('PreserveSilos'),
      priority: g('Priority'),
    };
  });
} catch (e) { out.pourError = String((e && e.message) || e); }

// 2) 已灌注的铜（POURED）
try {
  const pids = await eda.pcb_PrimitivePoured.getAllPrimitiveId();
  out.pouredIds = (pids || []).length;
  const pall = await eda.pcb_PrimitivePoured.getAll();
  out.poured = (pall || []).slice(0, 6).map(p => {
    const g = (n) => { try { return p['getState_' + n] ? p['getState_' + n]() : undefined; } catch (e) { return undefined; } };
    return { id: g('PrimitiveId'), net: g('Net'), layer: g('Layer'), parentId: g('ParentId') };
  });
} catch (e) { out.pouredError = String((e && e.message) || e); }

// 3) GND 网络上有哪些对象（看铺铜算不算 GND 的连接）
try {
  const nets = await eda.pcb_Net.getAllNetsName();
  out.netCount = (nets || []).length;
  out.hasGND = (nets || []).includes('GND');
} catch (e) { out.netError = String((e && e.message) || e); }

// 4) 规则里的铺铜连接方式
try {
  const cfg = await eda.pcb_Drc.getCurrentRuleConfiguration();
  const c = cfg && cfg.config;
  out.planeKeys = c && c.Plane ? Object.keys(c.Plane) : null;
  if (c && c.Plane) out.plane = JSON.stringify(c.Plane).slice(0, 1200);
} catch (e) { out.ruleError = String((e && e.message) || e); }

return out;
