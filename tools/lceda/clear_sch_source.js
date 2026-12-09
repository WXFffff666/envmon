// 清空原理图图页的源数据：按 .esch2 里读到的 COMPONENT id 逐个删。
//
// ⚠️ remove 的 options 必须同时给 **primitiveId + projectId + schematicName + pageName**。
// 实测踩坑：传裸字符串（`remove(id)`）时四个参数全是 undefined，接口返回
// `{ ok: false, error: { code: 'PARAM_REQUIRED' } }` —— 但这个对象本身是 truthy，
// 用 `if (r)` 判断会误判成成功，结果 .esch2 一个字节都不变，
// run_plan.py 继续报 DUPLICATE_DESIGNATOR。**必须检查内层 r.ok。**
//
// withWires: true 连带删走线。不带的话旧导线留在页上，新导线坐标与旧的重合
// → 源数据层判网络名冲突 → 引脚落到自动网名 $1Nxxx（实测坑）。
//
// 用法：
//   python tools/lceda/lceda.py js tools/lceda/clear_sch_source.js \
//     --args '{"componentIds":[...], "projectId":"...", "schematicName":"...",
//              "pageName":"..."}' --timeout 600000
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const ids = args.componentIds || [];
const projectId = args.projectId;
const schematicName = args.schematicName;
const pageName = args.pageName;

const out = { requested: ids.length, removed: 0, failed: 0, errors: [] };
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('x' + Math.random(), ms, r));

if (!ids.length) { out.error = '没有 componentIds'; return out; }
if (!projectId || !schematicName || !pageName) {
  out.error = '缺少 projectId / schematicName / pageName';
  return out;
}

for (const id of ids) {
  try {
    const r = await eda.sch_SourcePrimitiveComponent.remove({
      primitiveId: id,
      projectId,
      schematicName,
      pageName,
      withWires: true,
    });
    // 关键：判断内层 ok，不是对象本身
    if (r && r.ok) {
      out.removed++;
    } else {
      out.failed++;
      if (out.errors.length < 20) {
        out.errors.push({ id, error: (r && r.error && r.error.message) || 'ok=false' });
      }
    }
  } catch (e) {
    out.failed++;
    if (out.errors.length < 20) {
      out.errors.push({ id, error: String((e && e.message) || e) });
    }
  }
}

await sleep(2000);

// 等画布一致 + 真正落盘（Source 接口是强制异步落盘）
try {
  out.consistent = await eda.sch_Document.waitForAllDocsConsistent(60000);
} catch (e) {
  out.consistentError = String((e && e.message) || e);
}
try {
  out.persisted = await eda.sch_SourceDocument.waitForPersistReady({
    projectId, timeoutMs: 60000,
  });
} catch (e) {
  out.persistError = String((e && e.message) || e);
}

return out;
