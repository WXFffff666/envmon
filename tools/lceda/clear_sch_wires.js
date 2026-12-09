// 删掉原理图页上残留的 WIRE（导线组）。
//
// 背景：remove 器件（withWires:true）会清掉器件和它们的 ATTR，
// 但 .esch2 里仍留着 31 条 COMPONENT 骨架 + 132 条 WIRE/LINE ——
// 那些是位号占用和旧导线的来源，run_plan.py 会继续撞 DUPLICATE_DESIGNATOR
// 以及"新导线与旧导线坐标重合 → 网络名冲突 → 落到 $1Nxxx"。
//
// Source 层没有导线列表接口，这里从 .esch2 读 WIRE 的 id 逐个删。
//
// 用法：
//   python tools/lceda/lceda.py js tools/lceda/clear_sch_wires.js \
//     --args '{"wireIds":[...], "projectId":"...", "schematicName":"...", "pageName":"..."}'
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const wireIds = args.wireIds || [];
const projectId = args.projectId;
const schematicName = args.schematicName;
const pageName = args.pageName;

const out = { requested: wireIds.length, removed: 0, failed: 0, errors: [] };
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('w' + Math.random(), ms, r));

if (!wireIds.length) { out.note = '没有 wireIds'; return out; }
if (!projectId || !schematicName || !pageName) {
  out.error = '缺少 projectId / schematicName / pageName';
  return out;
}

for (const id of wireIds) {
  // 候选字段名：remove 的 options 里 id 字段未在文档中列全，逐个试到成功为止
  let done = false;
  for (const key of ['primitiveId', 'wireId', 'id']) {
    try {
      const opt = { [key]: id, projectId, schematicName, pageName };
      const r = await eda.sch_SourcePrimitiveWire.remove(opt);
      if (r && r.ok) { out.removed++; done = true; out.keyUsed = key; break; }
      if (out.errors.length < 3) {
        out.errors.push({ id, key, error: (r && r.error && r.error.message) || 'ok=false' });
      }
    } catch (e) {
      if (out.errors.length < 3) {
        out.errors.push({ id, key, error: String((e && e.message) || e) });
      }
    }
  }
  if (!done) out.failed++;
}

await sleep(2000);
try {
  out.persisted = await eda.sch_SourceDocument.waitForPersistReady({
    projectId, timeoutMs: 60000,
  });
} catch (e) {
  out.persistError = String((e && e.message) || e);
}

return out;
