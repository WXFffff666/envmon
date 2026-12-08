// 一次性抓符号几何：按立创编号取器件 → 取符号包围盒 + 每个引脚的连接点相对坐标。
//
// 引脚坐标含义（doc api → ILIB_SymbolPinGeometry）：
//   · 符号自身坐标系，单位 10 mil，原点在符号锚点；
//   · x / y 已经是「连接点」坐标（含引脚长度），不是本体边缘；
//   · 所以器件放在 (X, Y) 时，引脚绝对坐标 = (X + pin.x, Y + pin.y)。
//
// 用法（args 用 --args 传）：
//   python tools/lceda/lceda.py js tools/lceda/dump_symbols.js \
//     --args '{"lcscIds":["C2838502","C2909890"]}'
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const lcscIds = args.lcscIds || [];

const out = { version: 'dump-symbols-1', parts: {} };

function textAnchorsOf(geo) {
  const keys = ['designator', 'name', 'value', 'comment'];
  const m = {};
  for (const a of geo.textAnchors || []) {
    const k = String(a.type || a.name || a.role || '').toLowerCase();
    m[k || ('anchor' + Object.keys(m).length)] = { x: a.x, y: a.y };
  }
  // 兜底：把整体键表也带回去，免得字段名猜错
  if (!Object.keys(m).length) m._raw = (geo.textAnchors || []).slice(0, 4);
  return { keys, got: m, count: (geo.textAnchors || []).length };
}

const projLibUuid = await eda.lib_LibrariesList.getProjectLibraryUuid().catch(() => 'project');

for (const lcsc of lcscIds) {
  const rec = { lcsc };
  try {
    // 优先查当前工程库（与 sch_SourcePrimitiveComponent.add「工程库有唯一副本则直接复用」的解析规则一致），
    // 未命中再回退到系统库 getByLcscIds（如新增器件 C2718488）。
    let dev = null;
    let fromProjectLib = false;
    if (projLibUuid) {
      const hits = await eda.lib_Device.search(lcsc, projLibUuid).catch(() => []);
      dev = (hits || []).find(x =>
        x.supplierId === lcsc ||
        (x.otherProperty && x.otherProperty['Supplier Part'] === lcsc)
      ) || null;
      if (dev) fromProjectLib = true;
    }
    if (!dev) {
      dev = await eda.lib_Device.getByLcscIds(lcsc);
    }
    if (!dev) { rec.error = 'device not found'; out.parts[lcsc] = rec; continue; }
    rec.name = dev.name;
    rec.libraryUuid = fromProjectLib ? projLibUuid : dev.libraryUuid;
    rec.deviceUuid = dev.uuid;
    rec.symbolUuid = dev.symbolUuid;
    rec.symbolLibraryUuid = fromProjectLib ? projLibUuid : (dev.symbol && dev.symbol.libraryUuid);
    rec.footprintUuid = dev.footprintUuid;
    rec.designatorPrefix = dev.otherProperty && dev.otherProperty.Designator;
    rec.manufacturerPart = dev.otherProperty && dev.otherProperty['Manufacturer Part'];
    rec.supplierFootprint = dev.otherProperty && dev.otherProperty['Supplier Footprint'];

    if (dev.symbolUuid) {
      const geo = await eda.lib_Symbol.getGeometry(dev.symbolUuid, rec.symbolLibraryUuid);
      if (!geo) {
        rec.geometryError = 'getGeometry returned undefined';
      } else {
        rec.bodyBBox = geo.bodyBBox;
        rec.fullBBox = geo.fullBBox;
        rec.pins = (geo.pins || []).map(p => ({
          num: p.pinNumber, name: p.pinName, x: p.x, y: p.y,
          side: p.side, len: p.length, dir: p.direction,
        }));
        rec.textAnchors = textAnchorsOf(geo);
      }
    }
  } catch (e) {
    rec.error = String((e && e.message) || e);
  }
  out.parts[lcsc] = rec;
}

return out;
