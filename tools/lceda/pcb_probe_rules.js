// 读当前 DRC 规则配置，重点看间距类规则（Safe Spacing / pad 间隙 / 线宽 / 过孔）。
// 目的：验证"自动布线把所有焊盘判 sealed"是不是因为规则给的间隙比 0603 自焊盘间隙还大。
const out = {};

async function guard(name, fn) {
  try { out[name] = await fn(); } catch (e) { out[name + '_error'] = String((e && e.message) || e); }
}

await guard('ruleName', () => eda.pcb_Drc.getCurrentRuleConfigurationName());
await guard('ruleConfig', () => eda.pcb_Drc.getCurrentRuleConfiguration());
await guard('netRules', () => eda.pcb_Drc.getNetRules());
await guard('netClasses', () => eda.pcb_Drc.getAllNetClasses());

// 取一个 0603 器件，量它自己两个焊盘的间隙
await guard('sampleResistorPads', async () => {
  const all = await eda.pcb_PrimitiveComponent.getAll();
  const pick = (all || []).find(c => (c.getState_Designator ? c.getState_Designator() : '') === 'R3');
  if (!pick) return null;
  const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(pick.getState_PrimitiveId());
  const info = (pins || []).map(p => ({
    num: p.getState_PadNumber ? p.getState_PadNumber() : null,
    x: p.getState_X ? p.getState_X() : null,
    y: p.getState_Y ? p.getState_Y() : null,
    pad: p.getState_Pad ? p.getState_Pad() : null,
  }));
  // 两个焊盘中心距
  const d = info.length === 2
    ? Math.hypot(info[0].x - info[1].x, info[0].y - info[1].y) : null;
  return { pads: info, centerDistanceMil: d };
});

return out;
