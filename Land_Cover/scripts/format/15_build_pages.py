"""Render the article and fold everything into it, so it ships as one file.

Was 90_build_pages.ipynb. It is a script now, and the last numbered step, for
two reasons: nothing about it wanted a notebook -- it has no exploratory cells
and no outputs worth keeping -- and as a notebook it could not be run from the
same command line as steps 01 to 14.

It also no longer loops over versions. There is one live source, scripts/index.qmd; v1 to v7 are frozen HTML under
../../_archive/01_landcover/pages/ and are not rebuilt.

Layout it assumes:

    insights page/
      01_land cover/   the published article, its CSVs, and everything below
        datasets/      county outlines and the annual cover series
        assets/        frames/, maps/, maps/embedded/, _checkpoints/, _lib/
        scripts/       this file, index.qmd and the stylesheets

Quarto renders in place, so a temporary qmd and a `<stem>_files/` directory
appear in scripts/ during a build and are removed at the end of it.

The figures stay as iframes rather than being inlined as markup: all five
define their own `map`, `draw` and `#map`, and they talk to one another by
postMessage, which needs the frame boundary where it is. What gets folded in is
each figure's own HTML, via srcdoc, from maps/embedded/ -- those copies already
carry their rasters as data URIs, so the finished page reaches for nothing.
"""
import base64, datetime as _dt, html as _html, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # 01_landcover/scripts
TOPIC = HERE.parent.parent                             # 01_landcover
ASSETS = TOPIC / "assets"
SOURCE = HERE                                   # index.qmd lives with the scripts
OUT = TOPIC                                     # the published folder
STEM = "virginia_land_cover_1985_2025"
SCSS_NAME = "styles_vvn_landcover.scss"


def embed_maps(page: Path) -> int:
    """Replace each figure's src with the self-contained copy from embedded/."""
    h = page.read_text()
    done = 0

    def swap(m):
        nonlocal done
        name = m.group(2)
        emb = ASSETS / "maps" / "embedded" / name
        if not emb.exists():
            return m.group(0)
        done += 1
        return (m.group(1) + 'srcdoc="' + _html.escape(emb.read_text(), quote=True) + '"'
                + m.group(3))

    h = re.sub(r'(<iframe[^>]*?)src="(?:\.\./)*(?:assets/)?maps/([^"]+)"([^>]*>)', swap, h)
    if done:
        page.write_text(h)
    return done


def inline_assets(page: Path, files_dir: str) -> None:
    """Fold the sidecar CSS and JS in, so the page stands alone."""
    h = page.read_text()

    def css_text(p: Path) -> str:
        t = p.read_text()
        # the icon font is the one real file reference left inside the CSS
        for m in set(re.findall(r'url\("(\./[^")]+\.woff2?)[^")]*"\)', t)):
            f = p.parent / m[2:]
            if f.exists():
                mime = "font/woff2" if f.suffix == ".woff2" else "font/woff"
                t = re.sub(r'url\("' + re.escape(m) + r'[^")]*"\)',
                           f'url("data:{mime};base64,'
                           f'{base64.b64encode(f.read_bytes()).decode()}")', t)
        return t

    h = re.sub(r'<link[^>]*href="(' + files_dir + r'/[^"]+\.css)"[^>]*/?>',
               lambda m: ("<style>\n" + css_text(page.parent / m.group(1)) + "\n</style>")
               if (page.parent / m.group(1)).exists() else m.group(0), h)

    def js_text(m):
        f = page.parent / m.group(1)
        if not f.exists():
            return m.group(0)
        t = f.read_text()
        # an ES module inlined as a classic script throws on its first import
        mod = ' type="module"' if re.search(r'^\s*(import|export)\b', t, re.M) else ''
        if mod:
            # the _files directory is deleted after the render, so a relative
            # import would 404 in the standalone page: inline the dependency
            def carry(mm):
                d = (f.parent / mm.group(2)).resolve()
                if not d.exists():
                    return mm.group(0)
                b = base64.b64encode(d.read_bytes()).decode()
                return f'{mm.group(1)}"data:text/javascript;base64,{b}"'
            t = re.sub(r'(from\s*)"(\./[^"]+\.js)"', carry, t)
        return f"<script{mod}>\n{t}\n</script>"

    h = re.sub(r'<script[^>]*src="(' + files_dir + r'/[^"]+\.js)"[^>]*>\s*</script>',
               js_text, h)
    page.write_text(h)
    left = re.findall(files_dir + r'/[^"\']+', h)
    if left:
        sys.exit(f"{page.name} still points at {files_dir}: {left[:3]}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    text = (SOURCE / "index.qmd").read_text()
    # {{PUBDATE}} is filled from the system clock, so the byline always matches
    # the render and nobody has to remember to bump it.
    text = text.replace("{{PUBDATE}}", _dt.date.today().strftime("%B %-d, %Y"))

    wanted = re.findall(r'src="(?:\.\./)+assets/maps/([^"]+)"', text)
    if not 3 <= len(wanted) <= 9:
        sys.exit(f"expected 3 to 9 figures, found {len(wanted)}")
    for m in wanted:
        if not (ASSETS / "maps" / m).exists():
            sys.exit(f"{m} does not exist")

    # Quarto is run where index.qmd sits, so the stylesheet beside it and the
    # ../assets figure paths both resolve; the result is moved out afterwards.
    qmd = SOURCE / f"{STEM}.qmd"
    qmd.write_text(text)
    subprocess.run(["quarto", "render", qmd.name], cwd=SOURCE, check=True,
                   capture_output=True)
    built = SOURCE / f"{STEM}.html"
    inline_assets(built, f"{STEM}_files")
    n = embed_maps(built)

    shutil.move(str(built), OUT / f"{STEM}.html")
    qmd.unlink()
    shutil.rmtree(SOURCE / f"{STEM}_files", ignore_errors=True)
    for junk in ("_quarto_internal_scss_error.scss",):
        (SOURCE / junk).unlink(missing_ok=True)

    size = (OUT / f"{STEM}.html").stat().st_size / 1024
    print(f"wrote {OUT.name}/{STEM}.html  ({size:.0f} KB, {n} figures embedded)")
    if n != len(wanted):
        sys.exit(f"only {n} of {len(wanted)} figures were embedded")


if __name__ == "__main__":
    main()
