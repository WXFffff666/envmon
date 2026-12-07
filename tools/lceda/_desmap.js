
const all = await eda.pcb_PrimitiveComponent.getAll();
const out = {};
for (const c of all || []) {
  const id = c.getState_PrimitiveId ? c.getState_PrimitiveId() : null;
  const des = c.getState_Designator ? c.getState_Designator() : null;
  if (id && des) out[id] = des;
}
return out;
