"""Render a technical note (Markdown) to an A4 PDF with Chrome or Edge headless, and report its page count.
Usage: python docs/render_note.py docs/TECHNICAL_NOTE_P6.md OUT.pdf  (needs the `markdown` and `pymupdf` packages)."""
import subprocess, sys, tempfile
from pathlib import Path
import markdown, pymupdf

CSS = """@page { size: A4; margin: 15mm 16mm; }
body { font-family: Calibri, 'Segoe UI', Arial, sans-serif; font-size: 10pt; line-height: 1.3; color: #191919; }
h1 { font-size: 15pt; margin: 0 0 4pt; } h2 { font-size: 11.5pt; margin: 9pt 0 3pt; border-bottom: 1px solid #ccc; }
p, li { margin: 2pt 0; } ul, ol { margin: 2pt 0 2pt 16pt; padding: 0; }
table { border-collapse: collapse; margin: 4pt 0; width: 100%; font-size: 9pt; }
th, td { border: 1px solid #bbb; padding: 2pt 4pt; text-align: left; vertical-align: top; } th { background: #f1f1f1; }
code { font-family: Consolas, monospace; font-size: 8.5pt; }"""


def main(src, out):
    html = markdown.markdown(Path(src).read_text(encoding="utf-8"), extensions=["tables"])
    page = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{html}</body></html>"
    tmp = Path(tempfile.mkdtemp(dir=Path(out).resolve().parent)); f = tmp / "note.html"; f.write_text(page, encoding="utf-8")
    win = lambda p: subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True).stdout.strip()
    chrome = "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={win(tmp / 'profile')}",
                    f"--print-to-pdf={win(Path(out).resolve())}", win(f)], capture_output=True, timeout=120)
    print(f"{out}: {len(pymupdf.open(out))} pages")


if __name__ == "__main__": main(*sys.argv[1:3])
