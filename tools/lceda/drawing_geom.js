// 量一下 A4 / A3 图纸符号的包围盒，确认换过去之后画布范围。
const out = {};
const LIB = '0819f05c4eef4c71ace90d822a990e87';
const TARGETS = {
  A4: 'dae013dc9fb24993ad62a51f9f80d9cd',
  A3: 'b3ee1e6e9a054ea393eb4634fec943c6',
};
for (const [k, uuid] of Object.entries(TARGETS)) {
  try {
    const g = await eda.lib_Symbol.getGeometry(uuid, LIB);
    out[k] = g ? { fullBBox: g.fullBBox, bodyBBox: g.bodyBBox, pins: (g.pins || []).length } : null;
  } catch (e) {
    out[k + '_error'] = String((e && e.message) || e);
  }
}

// 当前图页上那个图纸实例长什么样
try {
  const here = await eda.sch_SourceDocument.getCurrentDocument();
  out.currentDocument = here;
} catch (e) {
  out.currentDocument_error = String((e && e.message) || e);
}

return out;
