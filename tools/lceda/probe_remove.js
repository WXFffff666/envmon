// 探测 SCH_SourcePrimitiveComponent.remove 的 options 到底要哪个字段名。
// 之前传裸字符串导致 componentId 为 undefined、remove 静默无操作（.esch2 一字节没变）。
// 这里把几种候选字段名都试一遍，看哪个真的删掉了。
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const ids = (args.componentIds || []).slice(0, 3);
const projectId = args.projectId;

const out = { tried: [] };
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('p' + Math.random(), ms, r));

if (!ids.length) { out.error = '没有可试的 id'; return out; }

const CANDIDATES = [
  { primitiveId: ids[0] },
  { id: ids[0] },
  { componentId: ids[0] },
  { primitiveId: ids[0], projectId },
  { id: ids[0], projectId },
  { componentId: ids[0], projectId },
];

for (const opt of CANDIDATES) {
  const rec = { opt: Object.keys(opt).join('+'), optFull: JSON.stringify(opt) };
  try {
    const r = await eda.sch_SourcePrimitiveComponent.remove(opt);
    rec.result = r;
    rec.truthy = !!r;
  } catch (e) {
    rec.error = String((e && e.message) || e);
  }
  out.tried.push(rec);
  await sleep(400);
}

// 再试 get，看删掉没有
try {
  const g = await eda.sch_SourcePrimitiveComponent.get(ids[0]);
  out.getAfter = g ? 'still exists' : 'gone (undefined/null)';
  out.getRaw = JSON.stringify(g).slice(0, 300);
} catch (e) {
  out.getError = String((e && e.message) || e);
}

return out;
