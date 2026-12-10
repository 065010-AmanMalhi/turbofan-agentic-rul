"""
tools/build_report.py
---------------------
Builds report/Turbofan_Agentic_Health_Monitoring_Report.pdf from report/final_report.md.

Steps: insert Appendix A (docs/FFT_LINE_BY_LINE.md) and the run summary, convert Markdown to
HTML with pandoc, style it (report/report.css), and print it to PDF with a headless Chrome
through Playwright.

Needs (only for rebuilding the PDF, not for the pipeline): pandoc, playwright and Chrome.
Usage:  python tools/build_report.py [--chrome /path/to/chrome]
"""

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "report"
RUN = ROOT / "results" / "real_run_2026-12-10"
OUT = REPORT / "Turbofan_Agentic_Health_Monitoring_Report.pdf"


def compose() -> str:
    text = (REPORT / "final_report.md").read_text(encoding="utf-8")
    fft = (ROOT / "docs" / "FFT_LINE_BY_LINE.md").read_text(encoding="utf-8")
    fft = re.sub(r"^# .*\n", "", fft, count=1)
    fft = re.sub(r"^## ", "### ", fft, flags=re.M)          # keep appendix headings one level down
    text = text.replace("*(content of `docs/FFT_LINE_BY_LINE.md`)*", fft)
    summary = (RUN / "00_run_summary.md").read_text(encoding="utf-8")
    summary = re.sub(r"^# .*\n", "", summary, count=1)
    text = text.rstrip() + "\n\n<div class=\"runsummary\">\n\n" + summary + "\n\n</div>\n"
    # paths in the Markdown are relative to report/; make them absolute for the HTML file
    text = text.replace("../docs/", (ROOT / "docs").as_posix() + "/")
    text = text.replace("](figures/", "](" + (REPORT / "figures").as_posix() + "/")
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome", default=None, help="path to a Chrome/Chromium executable (optional)")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        md = Path(tmp) / "report.md"
        html = Path(tmp) / "report.html"
        md.write_text(compose(), encoding="utf-8")
        subprocess.run(["pandoc", str(md), "-s", "--metadata", "pagetitle=State-Aware Agentic Health Monitoring",
                        "-c", str(REPORT / "report.css"), "--embed-resources", "-o", str(html)], check=True)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.chrome) if args.chrome else p.chromium.launch()
            page = browser.new_page()
            page.goto(html.as_uri())
            page.wait_for_timeout(500)
            page.pdf(path=str(OUT), format="A4", print_background=True,
                     margin={"top": "16mm", "bottom": "16mm", "left": "15mm", "right": "15mm"},
                     display_header_footer=True, header_template="<span></span>",
                     footer_template='<div style="font-size:7.5px;width:100%;color:#888;padding:0 15mm;display:flex;'
                                     'justify-content:space-between"><span>State-Aware Agentic Health Monitoring · '
                                     'Kansal, Malhi, Mayank</span><span><span class="pageNumber"></span> / '
                                     '<span class="totalPages"></span></span></div>')
            browser.close()
    print("saved", OUT)


if __name__ == "__main__":
    main()
