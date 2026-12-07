// 找出系统库里所有"图纸(DRAWING)"类符号，看有没有 A3/A2 模板可以替换掉 A4 标题栏。
//
// 依据：doc api → LIB_Symbol.search 的 symbolType 枚举里 DRAWING = 20，
// 标题栏/图框在库里就是这一类符号。换图纸 = 换这个符号实例。
const out = { version: 'drawing-symbols-1' };

try {
  const libs = await eda.lib_LibrariesList.getAllLibrariesList();
  out.libraries = (libs || []).map(l => ({ name: l.name, uuid: l.uuid }));
} catch (e) {
  out.libraries_error = String((e && e.message) || e);
}

try {
  out.systemLibraryUuid = await eda.lib_LibrariesList.getSystemLibraryUuid();
} catch (e) {
  out.systemLibraryUuid_error = String((e && e.message) || e);
}

// DRAWING = 20
for (const limit of [50]) {
  try {
    const items = await eda.lib_Symbol.search('', undefined, [], 20, limit, 1);
    out.drawings = (items || []).map(i => ({
      name: i.name,
      uuid: i.uuid,
      libraryUuid: i.libraryUuid,
      symbolType: i.symbolType,
    }));
    out.drawingCount = (items || []).length;
  } catch (e) {
    out.drawings_error = String((e && e.message) || e);
  }
}

return out;
