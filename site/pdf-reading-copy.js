ObjC.import('PDFKit');

function run([source, target, omitted]) {
  const localURL = path => $.NSURL.fileURLWithPath(path);
  const original = $.PDFDocument.alloc.initWithURL(localURL(source));
  const excluded = new Set(JSON.parse(omitted));
  if (!original || [...excluded].some(n => !Number.isInteger(n) || n < 1 || n > original.pageCount)) {
    throw Error('Invalid PDF selection');
  }
  const copy = $.PDFDocument.alloc.init;
  for (let i = 0; i < original.pageCount; i++) {
    if (!excluded.has(i + 1)) copy.insertPageAtIndex(original.pageAtIndex(i), copy.pageCount);
  }
  if (!copy.pageCount || !copy.writeToURL(localURL(target))) throw Error('Cannot write PDF reading copy');
}
