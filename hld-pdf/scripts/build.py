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
import argparse, base64, html, json, os, pathlib, re, shutil, signal, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
ARCHIFY = pathlib.Path(os.environ.get('ARCHIFY_HOME', '~/.claude/skills/archify')).expanduser() / 'bin' / 'archify.mjs'
ARCHIFY_TYPES = ('architecture', 'sequence', 'dataflow', 'lifecycle', 'workflow')
MERMAID = 'https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.esm.min.mjs'
PLACEHOLDER = re.compile(r'⟦[^⟧]*⟧?')   # template placeholders: ⟦what goes here⟧
MARK = 'qzhldmark'                     # pass-1 heading marker: qzhldmark<hex of id>qz
HEADING = re.compile(r'<h[23]\b[^>]*>', re.I)
ID_ATTR = re.compile(r'''\sid\s*=\s*(?:"([^"]*)"|'([^']*)')''', re.I)
# out of flow (absolute, top-left inside a position:relative heading) and transparent; never clipped and never
# above the heading's box, because Chromium leaves text outside the page's content area out of the PDF text layer
MARK_STYLE = ('position:absolute;top:0;left:0;white-space:nowrap;color:transparent;text-transform:none;'
              'font-size:1px;letter-spacing:0;font-style:normal;font-variant:normal')


def run(cmd, timeout=240, what=None):
    """Run cmd in its own session; on timeout SIGTERM its group (print.mjs then closes Chromium and deletes its
    profile), SIGKILL after 5 s."""
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8',
                             start_new_session=True)
    except FileNotFoundError:
        sys.exit(f'Missing tool: {cmd[0]}')
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
            try:
                os.killpg(p.pid, sig)
                p.communicate(timeout=wait)
                break
            except ProcessLookupError:
                break
            except subprocess.TimeoutExpired:
                continue
        sys.exit(f'{what or cmd[0]} timed out after {timeout}s')
    if p.returncode:
        sys.exit(f'{what or cmd[0]} failed:\n{(err or out).strip()}')
    return out


def render_mermaid(names, dia, build):
    if not names:
        return {}
    # escaping < as \u003c keeps a "</script>" inside a diagram source from closing the script element
    srcs = json.dumps([(dia / n).read_text(encoding='utf-8') for n in names]).replace('<', '\\u003c')
    page = build / 'mermaid-render.html'
    page.write_text(encoding='utf-8', data=f"""<!doctype html><html><body><pre id="out"></pre><script type="module">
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
    svgs = json.loads(res.read_text(encoding='utf-8'))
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
            quality = json.loads((dia / n).read_text(encoding='utf-8')).get('meta', {}).get('quality_profile', 'showcase')
        except json.JSONDecodeError as e:
            errs.append(f'  {n}: not valid JSON: {e}')
            continue
        page = out / (pathlib.Path(n).name[:-5] + '.html')
        try:
            r = subprocess.run(['node', str(ARCHIFY), 'deliver', kind, str(dia / n), str(page), '--quality', quality],
                               capture_output=True, text=True, encoding='utf-8', timeout=120)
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
    return {n: pathlib.Path(pairs[2 * i + 1]).read_text(encoding='utf-8') for i, n in enumerate(names)}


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


def heading_id(tag):
    m = ID_ATTR.search(tag)
    return html.unescape(m.group(1) if m.group(1) is not None else m.group(2)) if m else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('doc'); ap.add_argument('out')
    ap.add_argument('--footer', required=True, help='left footer text, e.g. "Short title · MV-1234"')
    ap.add_argument('--diagrams', help='diagram folder (default: <doc dir>/diagrams)')
    a = ap.parse_args()
    doc, out = pathlib.Path(a.doc).resolve(), pathlib.Path(a.out).resolve()
    dia = (pathlib.Path(a.diagrams) if a.diagrams else doc.parent / 'diagrams').resolve()
    build = out.parent / '_build'
    build.mkdir(parents=True, exist_ok=True)
    # the document's own scripts never reach the print; comments are dropped so they cannot hide markup from checks
    src = re.sub(r'<script\b.*?</script\s*>|<!--.*?-->', '', doc.read_text(encoding='utf-8'), flags=re.S | re.I)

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
    left += [(n, m.group(0)) for n in names for m in PLACEHOLDER.finditer((dia / n).read_text(encoding='utf-8'))]
    if left:
        more = f'\n  … and {len(left) - 20} more' if len(left) > 20 else ''
        sys.exit(f'Template placeholders left: {len(left)} (replace every ⟦…⟧):\n'
                 + '\n'.join(f'  {f}: {p[:90]}' for f, p in left[:20]) + more)

    print_html = build / f'{out.stem}.print.html'

    def print_pdf(text):
        print_html.write_text(text, encoding='utf-8')
        run(['node', str(HERE / 'print.mjs'), str(print_html), str(out), a.footer], what='print.mjs')

    def page_texts():
        n = int(re.search(r'Pages:\s+(\d+)', run(['pdfinfo', str(out)])).group(1))
        return [run(['pdftotext', '-f', str(p), '-l', str(p), str(out), '-']) for p in range(1, n + 1)]

    text = inline_diagrams(src, dia, build, names)
    pg = re.compile(r'<span class="pg" data-for="([^"]+)"></span>')
    rows = [html.unescape(i) for i in pg.findall(text)]
    ids = [i for i in map(heading_id, HEADING.findall(text)) if i is not None]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        sys.exit('Heading ids used more than once: ' + ', '.join(dup))
    if any(i not in ids for i in rows):
        sys.exit('Contents rows without an <h2|h3 id>: ' + ', '.join(i for i in rows if i not in ids))

    # pass 1: an invisible, out-of-flow marker in each heading carries its id (hex, so any id survives pdftotext);
    # the page pdftotext finds it on is the heading's page, whatever its wording, wrapping or repeats in prose
    def mark(m):
        i = heading_id(m.group(0))
        return m.group(0) if i is None else f'{m.group(0)}<span style="{MARK_STYLE}">{MARK}{i.encode().hex()}qz</span>'
    # position:relative (no layout effect) makes the heading the marker's containing block, so a heading pushed to
    # the next page takes its marker with it
    pass1 = HEADING.sub(mark, text).replace('</head>', '<style>h2, h3 { position: relative; }</style></head>', 1)
    print_pdf(pass1)
    where = {}
    for n, t in enumerate(page_texts(), start=1):
        for h in re.findall(MARK + r'([0-9a-f]+)qz', re.sub(r'\s+', '', t)):
            where.setdefault(bytes.fromhex(h).decode(), n)
    lost = [i for i in rows if i not in where]
    if lost:
        sys.exit(f'Could not find the page of: {", ".join(lost)} (heading marker missing from the pass-1 PDF)')
    text = pg.sub(lambda m: f'<span class="pg">{where[html.unescape(m.group(1))]}</span>', text)
    print_pdf(text)
    pages = [re.sub(r'\s+', ' ', t) for t in page_texts()]
    sparse = [i + 1 for i, t in enumerate(pages[:-1]) if len(t.split()) < 120]

    print(f'{out}: {len(pages)} pages')
    print('contents map:', ', '.join(f'{i}->{where[i]}' for i in rows) or '(no contents entries)')
    print('sparse pages (<120 words, last excluded):', sparse or 'none')
    print('archify/Mermaid/dot errors: none')


if __name__ == '__main__':
    main()
