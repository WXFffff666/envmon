// 分页读取全部飞线，按网络统计。飞线数 = 还没连上的连接点对数。
const A = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PAGE = A.itemsOfPage || 200;
const out = { pages: 0, total: 0, byNet: {}, items: [], sample: [] };

let page = 1;
let guard = 0;
while (guard++ < 40) {
  const r = await eda.pcb_Document.getRatlines({ page, itemsOfPage: PAGE });
  if (!r || !Array.isArray(r.items)) break;
  out.pages = page;
  out.total = r.total != null ? r.total : out.total;
  for (const it of r.items) {
    const n = it.net || '(空)';
    out.byNet[n] = (out.byNet[n] || 0) + 1;
    // 全部飞线的端点都要导出来：route_close.py 要靠 start/end 定向补线
    if (out.items.length < 800 && it.start && it.end) {
      out.items.push({ net: n, length: Math.round(it.length || 0),
                       start: it.start, end: it.end });
    }
    if (out.sample.length < 6) {
      out.sample.push({ net: n, length: Math.round(it.length || 0),
                        start: it.start, end: it.end });
    }
  }
  if (!r.hasMore) break;
  page += 1;
}

out.netCount = Object.keys(out.byNet).length;
return out;
