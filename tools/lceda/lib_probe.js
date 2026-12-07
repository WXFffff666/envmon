// 探库：系统库 UUID + 就绪状态 + 单个器件按立创编号取回，原样看结构。
//
// 用法：
//   python tools/lceda/lceda.py js tools/lceda/lib_probe.js
const out = { version: 'lib-probe-1' };

async function guard(name, fn) {
  try {
    out[name] = await fn();
  } catch (e) {
    out[name + '_error'] = String((e && e.message) || e);
  }
}

await guard('readyState', () => eda.lib_LibrariesList.getLibrariesReadyState());

let sysUuid;
await guard('systemLibraryUuid', async () => {
  sysUuid = await eda.lib_LibrariesList.getSystemLibraryUuid();
  return sysUuid;
});

// 只取一个最有代表性的：ESP32-C3-MINI-1-N4
await guard('devC2838502', () => eda.lib_Device.getByLcscIds('C2838502', sysUuid));

// 顺便试试不传 libraryUuid 行不行
await guard('devC2909890_noLib', () => eda.lib_Device.getByLcscIds('C2909890'));

return out;
