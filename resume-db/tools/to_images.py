#!/usr/bin/env python3
"""Small grey pictures of a PDF's pages, readable but light (about 100 KB each). Used for the copies on the dashboard.

  python3 tools/to_images.py <file.pdf> <output folder>

Uses what macOS has built in, otherwise pdftoppm (from poppler).
"""
import pathlib, platform, shutil, subprocess, sys

WIDTH, QUALITY, MOST = 1000, 15, 20    # pixels, JPEG quality, pages
MAC = '''ObjC.import('AppKit'); ObjC.import('Quartz')
function run([src, out, width, quality, most]) {
  const doc = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(src))
  if (doc.isNil()) throw new Error('not a readable PDF')
  const pages = Math.min(Number(doc.pageCount), Number(most))
  for (let i = 0; i < pages; i++) {
    const page = doc.pageAtIndex(i), box = page.boundsForBox($.kPDFDisplayBoxCropBox), scale = Number(width) / box.size.width
    const rep = $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(
      null, Number(width), Math.round(box.size.height * scale), 8, 1, false, false, $.NSDeviceWhiteColorSpace, 0, 0)
    const ctx = $.NSGraphicsContext.graphicsContextWithBitmapImageRep(rep)
    $.NSGraphicsContext.saveGraphicsState
    $.NSGraphicsContext.setCurrentContext(ctx)
    $.NSColor.whiteColor.set
    $.NSRectFill($.NSMakeRect(0, 0, Number(width), box.size.height * scale))
    $.CGContextScaleCTM(ctx.CGContext, scale, scale)
    page.drawWithBoxToContext($.kPDFDisplayBoxCropBox, ctx.CGContext)
    $.NSGraphicsContext.restoreGraphicsState
    rep.representationUsingTypeProperties($.NSBitmapImageFileTypeJPEG, $({NSImageCompressionFactor: Number(quality) / 100})).writeToFileAtomically(`${out}/page-${i + 1}.jpg`, true)
  }
}'''


def images(pdf, out):
    """Write page-1.jpg, page-2.jpg… into the folder and return them in order."""
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if platform.system() == 'Darwin':
        cmd = ['osascript', '-l', 'JavaScript', '-e', MAC, str(pdf), str(out), str(WIDTH), str(QUALITY), str(MOST)]
    elif shutil.which('pdftoppm'):
        cmd = ['pdftoppm', '-jpeg', '-gray', '-jpegopt', f'quality={QUALITY}', '-scale-to-x', str(WIDTH), '-scale-to-y', '-1', '-l', str(MOST), str(pdf), str(out / 'page')]
    else:
        raise RuntimeError('needs pdftoppm: install poppler')
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    made = sorted(out.glob('page-*.jpg'))
    if r.returncode or not made:
        raise RuntimeError(f'no pictures were made: {r.stderr.strip()[:200]}')
    return made


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    for f in images(pathlib.Path(sys.argv[1]).resolve(), sys.argv[2]):
        print(f'{f} ({f.stat().st_size // 1024} KB)')
