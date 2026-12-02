#!/usr/bin/env python3
"""Turn one HTML file into an A4 HLD PDF.

Usage: python3 build.py <doc.html> <out.pdf> --footer "Short title · MV-1234" [--diagrams <dir>]

<div class="dia" data-src="NAME"></div> placeholders are replaced by figures rendered from <diagrams>/NAME:
  NAME.<type>.json  archify spec (type = architecture|sequence|dataflow|lifecycle|workflow): `archify deliver`,
                    then the light-theme SVG is pulled out of the viewer HTML and embedded as an <img>
  NAME.mmd          Mermaid, rendered in headless Chromium
  anything else     Graphviz (.dot)
The page is printed twice: pass 1 finds each heading's page through an invisible marker printed in the heading,
pass 2 fills <span class="pg" data-for="ID"></span>. Leftover ⟦template placeholders⟧ fail the build.
Needs: chromium, node >= 22, pdftotext + pdfinfo + pdftoppm (poppler), dot (only for .dot), the archify skill (only
for .json; ARCHIFY_HOME, default ~/.claude/skills/archify), internet for the Mermaid CDN.
"""
import argparse, base64, html, json, os, pathlib, re, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
ARCHIFY = pathlib.Path(os.environ.get('ARCHIFY_HOME', '~/.claude/skills/archify')).expanduser() / 'bin' / 'archify.mjs'
ARCHIFY_TYPES = ('architecture', 'sequence', 'dataflow', 'lifecycle', 'workflow')
MERMAID = 'https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.esm.min.mjs'
PLACEHOLDER = re.compile(r'⟦[^⟧]*⟧?')   # template placeholders: ⟦what goes here⟧
MARK = 'qzhldmark'                     # pass-1 heading marker: qzhldmark<id>qz


def run(cmd, timeout=240, what=None):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        sys.exit(f'{what or cmd[0]} timed out after {timeout}s')
    except FileNotFoundError:
        sys.exit(f'Missing tool: {cmd[0]}')
    except subprocess.CalledProcessError as e:
        sys.exit(f'{what or cmd[0]} failed:\n{(e.stderr or e.stdout).strip()}')


def render_mermaid(names, dia, build):
    if not names:
        return {}
    # < keeps a "</script>" inside a diagram source from closing the script element
    srcs = json.dumps([(dia / n).read_text() for n in names]).replace('<', '\\u003c')
    page = build / 'mermaid-render.html'
    page.write_text(f"""<!doctype html><html><body><pre id="out"></pre><script type="module">
import mermaid from '{MERMAID}';
mermaid.initialize({{startOnLoad:false, theme:'neutral', securityLevel:'strict',
  flowchart:{{useMaxWidth:false, htmlLabels:true, nodeSpacing:28, rankSpacing:38, padding:10}},
  sequence:{{useMaxWidth:false, mirrorActors:false, wrap:true, width:118, actorMargin:26, messageMargin:26,
             boxMargin:6, noteMargin:6, messageFontSize:13, actorFontSize:13}},
  class:{{useMaxWidth:false}},
  themeVariables:{{fontFamily:'Noto Sans, Helvetica, Arial, sans-serif', fontSize:'13px'}}}});
const B={srcs}; const out=[];
for (let i=0;i<B.length;i++){{ try{{ out.push((await mermaid.render('m'+i,B[i])).svg); }}catch(e){{ out.push('ERROR '+e); }} }}
document.getElementById('out').textContent=JSON.stringify(out);
</script></body></html>""")
    res = build / 'mermaid-out.json'
    run(['node', str(HERE / 'print.mjs'), '--mermaid', str(page), str(res)], what='Mermaid render')
    svgs = json.loads(res.read_text())
    errs = [f'  {n}: {s[:300]}' for n, s in zip(names, svgs) if s.startswith('ERROR')]
    if errs:
        sys.exit('Mermaid errors:\n' + '\n'.join(errs))
    return dict(zip(names, svgs))


def render_archify(names, dia, build):
    if not names:
        return {}
    if not ARCHIFY.is_file():
        sys.exit(f'archify not found at {ARCHIFY}; install the archify skill or set ARCHIFY_HOME')
    out = build / 'archify'
    out.mkdir(exist_ok=True)
    pairs, errs = [], []
    for n in names:
        kind = n.split('.')[-2] if n.count('.') >= 2 else ''
        if kind not in ARCHIFY_TYPES:
            errs.append(f'  {n}: name it <letter><n>_<topic>.<type>.json, type one of {", ".join(ARCHIFY_TYPES)}')
            continue
        try:
            quality = json.loads((dia / n).read_text()).get('meta', {}).get('quality_profile', 'showcase')
        except json.JSONDecodeError as e:
            errs.append(f'  {n}: not valid JSON: {e}')
            continue
        page = out / (pathlib.Path(n).name[:-5] + '.html')
        try:
            r = subprocess.run(['node', str(ARCHIFY), 'deliver', kind, str(dia / n), str(page), '--quality', quality],
                               capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            errs.append(f'  {n}: archify deliver timed out after 120s')
            continue
        if r.returncode:
            errs.append(f'  {n}:\n' + (r.stdout + r.stderr).strip())
        else:
            pairs += [str(page), str(page.with_suffix('.svg'))]
    if errs:
        sys.exit('archify errors (fix the diagnosed subject, then rebuild):\n' + '\n'.join(errs))
    run(['node', str(HERE / 'print.mjs'), '--archify-svg', *pairs], what='archify SVG extraction')
    return {n: pathlib.Path(pairs[2 * i + 1]).read_text() for i, n in enumerate(names)}


def as_img(svg):
    w, h = re.search(r'<svg[^>]*\swidth="([\d.]+)"[^>]*\sheight="([\d.]+)"', svg).groups()
    b64 = base64.b64encode(svg.encode()).decode()
    return f'<img width="{w}" height="{h}" alt="" src="data:image/svg+xml;base64,{b64}">'


def sized(svg):
    svg = svg[svg.index('<svg'):]
    head = re.match(r'<svg[^>]*>', svg).group(0)
    w, h = [float(x) for x in re.search(r'viewBox="([^"]*)"', head).group(1).split()[2:]]
    new = re.sub(r'\s(width|height|style)="[^"]*"', '', head).replace('<svg', f'<svg width="{w:.0f}" height="{h:.0f}"', 1)
    return svg.replace(head, new, 1)


def place(fig):
    return fig if fig.startswith('<img') else sized(fig)


def inline_diagrams(text, dia, build, names):
    rendered = render_mermaid([n for n in names if n.endswith('.mmd')], dia, build)
    # archify SVGs carry document-wide <style> rules; an <img> keeps them from touching the page or each other
    rendered |= {n: as_img(s) for n, s in render_archify([n for n in names if n.endswith('.json')], dia, build).items()}
    for n in names:
        if not n.endswith(('.mmd', '.json')):
            rendered[n] = run(['dot', '-Tsvg', str(dia / n)], what=f'Graphviz ({n})')
    return re.sub(r'<div class="dia" data-src="([^"]+)"([^>]*)></div>',
                  lambda m: f'<div class="dia"{m.group(2)}>{place(rendered[m.group(1)])}</div>', text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('doc'); ap.add_argument('out')
    ap.add_argument('--footer', required=True, help='left footer text, e.g. "Short title · MV-1234"')
    ap.add_argument('--diagrams', help='diagram folder (default: <doc dir>/diagrams)')
    a = ap.parse_args()
    doc, out = pathlib.Path(a.doc).resolve(), pathlib.Path(a.out).resolve()
    dia = pathlib.Path(a.diagrams).resolve() if a.diagrams else doc.parent / 'diagrams'
    build = out.parent / '_build'
    build.mkdir(parents=True, exist_ok=True)
    # the document's own scripts never reach the print; comments are dropped so they cannot hide markup from checks
    src = re.sub(r'<script\b.*?</script\s*>|<!--.*?-->', '', doc.read_text(), flags=re.S | re.I)

    names = list(dict.fromkeys(re.findall(r'<div class="dia" data-src="([^"]+)"', src)))
    outside = [n for n in names if not (dia / n).resolve().is_relative_to(dia)]
    if outside:
        sys.exit(f'Diagram paths must stay inside {dia}: {outside}')
    missing = [n for n in names if not (dia / n).is_file()]
    if missing:
        sys.exit(f'Diagram files not found in {dia}: {missing}')

    need = ['chromium', 'node', 'pdftotext', 'pdfinfo', 'pdftoppm']
    need += ['dot'] if any(not n.endswith(('.mmd', '.json')) for n in names) else []
    gone = [t for t in need if not shutil.which(t)]
    if gone:
        sys.exit(f'Missing tools: {", ".join(gone)} (chromium, node>=22, graphviz for .dot, poppler for pdftotext/pdfinfo/pdftoppm)')
    node_major = int(run(['node', '--version']).strip().lstrip('v').split('.')[0])
    if node_major < 22:
        sys.exit(f'node >= 22 required (found {node_major})')

    left = [(f'{doc.name}', m.group(0)) for m in PLACEHOLDER.finditer(src)]
    left += [(n, m.group(0)) for n in names for m in PLACEHOLDER.finditer((dia / n).read_text())]
    if left:
        more = f'\n  … and {len(left) - 20} more' if len(left) > 20 else ''
        sys.exit(f'Template placeholders left: {len(left)} (replace every ⟦…⟧):\n'
                 + '\n'.join(f'  {f}: {p[:90]}' for f, p in left[:20]) + more)

    print_html = build / f'{out.stem}.print.html'

    def print_pdf(text):
        print_html.write_text(text)
        run(['node', str(HERE / 'print.mjs'), str(print_html), str(out), a.footer], what='print.mjs')

    def page_texts():
        n = int(re.search(r'Pages:\s+(\d+)', run(['pdfinfo', str(out)])).group(1))
        return [run(['pdftotext', '-f', str(p), '-l', str(p), str(out), '-']) for p in range(1, n + 1)]

    text = inline_diagrams(src, dia, build, names)
    rows = re.findall(r'<span class="pg" data-for="([^"]+)"></span>', text)
    ids = set(re.findall(r'<h[23] id="([^"]+)"', text))
    if any(i not in ids for i in rows):
        sys.exit('Contents rows without an <h2|h3 id>: ' + ', '.join(i for i in rows if i not in ids))

    # pass 1: a 1px marker inside each heading; pdftotext finds it on the heading's own page whatever the heading's
    # wording, wrapping, or where else its text appears (contents, prose)
    marked = re.sub(r'(<h[23] id="([^"]+)"[^>]*>)',
                    lambda m: f'{m.group(1)}<span style="font-size:1px">{MARK}{m.group(2)}qz</span>', text)
    print_pdf(marked)
    where = {}
    for n, t in enumerate(page_texts(), start=1):
        for i in re.findall(MARK + r'(.+?)qz', re.sub(r'\s+', '', t)):
            where.setdefault(i, n)
    lost = [i for i in rows if i not in where]
    if lost:
        sys.exit(f'Could not find the page of: {", ".join(lost)} (heading marker missing from the pass-1 PDF)')
    text = re.sub(r'<span class="pg" data-for="([^"]+)"></span>', lambda m: f'<span class="pg">{where[m.group(1)]}</span>', text)
    print_pdf(text)
    pages = [re.sub(r'\s+', ' ', t) for t in page_texts()]
    sparse = [i + 1 for i, t in enumerate(pages[:-1]) if len(t.split()) < 120]

    print(f'{out}: {len(pages)} pages')
    print('contents map:', ', '.join(f'{i}->{where[i]}' for i in rows) or '(no contents entries)')
    print('sparse pages (<120 words, last excluded):', sparse or 'none')
    print('archify/Mermaid/dot errors: none')


if __name__ == '__main__':
    main()
