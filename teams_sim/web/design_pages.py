"""
Max Meeting design pages as single HTML files (open by double-click, no simulator):
  .venv/Scripts/python.exe teams_sim/web/design_pages.py
Builds src/standalone.tsx once, then writes one file per page into docs/plans/meeting/ (the JS inlined).
The pages are look pickers for decided designs, so they are not kept in git.
"""
import pathlib, re, subprocess, sys, tempfile

WEB = pathlib.Path(__file__).resolve().parent
OUT = WEB.parents[1] / "docs" / "plans" / "meeting"
PAGES = {"listening": "max-listening-styles.html", "hears-max": "max-hears-name-options.html",
         "thinking": "max-thinking-options.html", "talked-over": "max-talked-over-options.html",
         "paused": "max-paused-options.html", "join-leave": "max-join-leave-options.html",
         "summary": "max-summary-options.html"}

with tempfile.TemporaryDirectory() as d:
    subprocess.run(f'npx vite build --config vite.standalone.config.ts --outDir "{d}" --emptyOutDir', cwd=WEB, shell=True,
                   check=True, stdout=subprocess.DEVNULL)
    html = (pathlib.Path(d) / "standalone.html").read_text(encoding="utf-8")
    m = re.search(r'<script type="module" crossorigin src="\./assets/([^"]+)"></script>', html)
    js = (pathlib.Path(d) / "assets" / m.group(1)).read_text(encoding="utf-8").replace("</script", r"<\/script")
    html = html.replace(m.group(0), "")
    for page, name in PAGES.items():
        one = html.replace("<body>", f'<body data-page="{page}">', 1).replace(
            '<div id="root"></div>', '<div id="root"></div>\n    <script type="module">\n' + js + "\n    </script>", 1)
        (OUT / name).write_text(one, encoding="utf-8")
        print(OUT / name)
