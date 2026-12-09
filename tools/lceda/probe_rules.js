// 读当前生效的 DRC 规则配置，找出 Safe Spacing 报 clearance=0.7874mm 的来源。
const out = {};
const sleep = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('z' + Math.random(), ms, r));

const cfg = await eda.pcb_Drc.getCurrentRuleConfiguration();
out.name = cfg && cfg.name;
out.topKeys = cfg ? Object.keys(cfg) : null;

const c = cfg && cfg.config;
if (c) {
  out.configKeys = Object.keys(c);
  // 找所有含 clearance / distance / spacing 的字段
  const hits = [];
  const walk = (o, path, depth) => {
    if (depth > 6 || o === null || o === undefined) return;
    if (typeof o !== 'object') return;
    for (const k of Object.keys(o)) {
      const v = o[k];
      const p = path + '.' + k;
      if (/clearance|spacing|distance|minDist/i.test(k)) {
        hits.push({ path: p, value: typeof v === 'object' ? JSON.stringify(v).slice(0, 300) : v });
      }
      if (typeof v === 'object') walk(v, p, depth + 1);
    }
  };
  walk(c, 'config', 0);
  out.hits = hits.slice(0, 60);
  out.hitCount = hits.length;
}
return out;
