#!/usr/bin/env python3
"""Turn a generated .docx into a PDF next to it, and print the page count.

  python3 tools/to_pdf.py <file.docx>

Uses Microsoft Word on a Mac, otherwise LibreOffice.
"""
import os, pathlib, platform, re, shutil, subprocess, sys

BOX = pathlib.Path.home() / 'Library/Containers/com.microsoft.Word/Data/tmp'  # Word may always use this folder, so it never stops to ask
WORD = '''on run argv
  with timeout of 90 seconds
    tell application "Microsoft Word"
      open POSIX file (item 1 of argv)
      set d to document (item 3 of argv)
      save as d file name (item 2 of argv) file format format PDF
      close d saving no
    end tell
  end timeout
end run'''


def with_word(src, pdf):
    BOX.mkdir(parents=True, exist_ok=True)
    name = f'pdf-{os.getpid()}'
    doc, out = BOX / f'{name}.docx', BOX / f'{name}.pdf'
    try:
        shutil.copyfile(src, doc)
        r = subprocess.run(['osascript', '-e', WORD, str(doc), str(out), doc.name], capture_output=True, text=True, timeout=100)
        if out.exists():
            shutil.copyfile(out, pdf)
        return r
    except subprocess.TimeoutExpired:
        sys.exit('Word did not answer. Look for an open dialog in Word, close it and try again')
    finally:
        doc.unlink(missing_ok=True)
        out.unlink(missing_ok=True)


def pages(pdf):
    """Page count: macOS knows it; elsewhere count page objects (misses compressed ones, then None)."""
    if shutil.which('mdls'):
        out = subprocess.run(['mdls', '-raw', '-name', 'kMDItemNumberOfPages', str(pdf)], capture_output=True, text=True).stdout.strip()
        if out.isdigit():
            return int(out)
    return len(re.findall(rb'/Type\s*/Page\b(?!s)', pdf.read_bytes())) or None


def main(src):
    src = pathlib.Path(src).expanduser().resolve()
    if src.suffix != '.docx' or not src.exists():
        sys.exit(f'{src}: not an existing .docx')
    pdf = src.with_suffix('.pdf')
    before = pdf.stat().st_mtime_ns if pdf.exists() else None
    soffice = shutil.which('soffice')
    if platform.system() == 'Darwin' and pathlib.Path('/Applications/Microsoft Word.app').exists():
        r = with_word(src, pdf)
    elif soffice:
        r = subprocess.run([soffice, '--headless', '--convert-to', 'pdf', '--outdir', str(src.parent), str(src)], capture_output=True, text=True, timeout=180)
    else:
        sys.exit('needs Microsoft Word (Mac) or LibreOffice; or open the file and save it as a PDF yourself')
    if r.returncode or not pdf.exists() or pdf.stat().st_mtime_ns == before:
        sys.exit(f'no PDF was made: {r.stderr.strip() or r.stdout.strip()}')
    print(f'wrote {pdf} (pages: {pages(pdf) or "open it to check"})')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
