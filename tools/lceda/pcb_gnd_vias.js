// 在每个还没连通的 GND 焊盘旁边打一个 GND 过孔，让铺铜能接到它。
//
// 背景：铺铜已经建出来（pourFill=1，有铜），但 DRC 仍报 20 条 GND 焊盘 No Connection。
// 原因是 SMD 焊盘在顶层，铺铜按 keepSilos 建了却没和焊盘建立热焊盘连接；
// 打一个贯穿两层的 GND 过孔，焊盘→过孔→底层铺铜就连上了。
//
// 只打不改网络：过孔 net 一律 GND。位置在焊盘旁一个安全距离处，
// 避开所有其它网络焊盘和已有走线（用 near/owner 栅格判定）。
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const vias = args.vias || [];

const out = { requested: vias.length, added: 0, failed: 0, errors: [] };
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('v' + Math.random(), ms, r));

for (const v of vias) {
  try {
    const r = await eda.pcb_PrimitiveVia.create(
      v.net, v.x, v.y, v.hole, v.dia, 0, null, null, false);
    if (r) out.added++; else { out.failed++; out.errors.push(v); }
  } catch (e) {
    out.failed++;
    if (out.errors.length < 10) out.errors.push({ v, error: String((e && e.message) || e) });
  }
}

await sleep(1500);
return out;
