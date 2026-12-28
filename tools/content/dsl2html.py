#!/usr/bin/env python3
"""Turn the compact chapter source (book/src/volNN/*.atlas) into the chapter HTML the build reads (book/volNN/*.html).

Source format, one item per line:
  @part I | Title                 a part divider ("rest of line" after the bar is the part's one-line description on the next line, optional)
  @chapter id | Title            a chapter
  > text                         the chapter's lede
  goals: a; b; c                 "After this chapter you can" list
  ## Lesson title                a lesson (an h3 section)
  plain text                     a paragraph (consecutive lines join)
  | a | b |                      a table (first row is the header)
  - item                         a bullet list
  ! text                         a "remember" box
  !! text                        a "pitfall" box
  ?? question || answer          a Check-yourself question
  @include path/in/repo          a source listing taken from a file in the repository (built by book/build.py)
Inline: `code`, **bold**, [text](@id) or a bare @id links to a chapter (a bare one shows the chapter's title).
usage: python3 tools/content/dsl2html.py   (converts every book/src/vol*/ file)
"""
import html, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]

def inline(t):
    t = html.escape(t, quote=False).replace("&lt;i&gt;", "<i>").replace("&lt;/i&gt;", "</i>")
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\[([^\]]+)\]\(@([\w-]+)\)", r'<a href="@\2">\1</a>', t)
    # a bare @id becomes a link showing the chapter's title (outside code spans)
    parts = re.split(r"(<code>.*?</code>)", t)
    t = "".join(x if x.startswith("<code>") else re.sub(r'(?<![\w"/@.])@([a-z][\w-]*[a-z0-9])', r'<a href="@\1">@@T:\1@@</a>', x) for x in parts)
    return t

def convert(src):
    out, para, table, bullets, qs, chapter_open = [], [], [], [], [], False
    def flush():
        nonlocal para, table, bullets
        if para: out.append(f"<p>{inline(' '.join(para))}</p>"); para = []
        if table:
            rows = [[c.strip() for c in re.split(r'\s\|(?=\s)', ' ' + r.strip()[1:-1] + ' ')] for r in table]
            h = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            b = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
            out.append(f'<div class="tw"><table class="tight">\n<tr>{h}</tr>\n{b}\n</table></div>'); table = []
        if bullets: out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in bullets) + "</ul>"); bullets = []
    def close_chapter():
        nonlocal qs, chapter_open
        flush()
        if qs:
            out.append("<h3>Check yourself</h3>\n<ol class=\"q\">")
            for q, a in qs:
                out.append(f'<li>{inline(q)}\n<details class="ans"><summary>Answer</summary><div><p>{inline(a)}</p></div></details></li>')
            out.append("</ol>"); qs = []
        if chapter_open: out.append("</chapter>\n")
        chapter_open = False
    for raw in src.splitlines():
        line = raw.rstrip()
        if not line.strip(): flush(); continue
        if line.startswith("@part "):
            close_chapter(); n, _, t = line[6:].partition("|"); out.append(f'<part n="{n.strip()}" title="{html.escape(t.strip())}">\n</part>\n')
        elif line.startswith("@chapter "):
            close_chapter(); cid, _, t = line[9:].partition("|"); extra = ' n="A"' if cid.strip().endswith("-sources") else ""
            out.append(f'<chapter id="{cid.strip()}"{extra} title="{html.escape(t.strip())}">'); chapter_open = True
        elif line.startswith("@include "): flush(); out.append(f'<include src="{html.escape(line[9:].strip())}"/>')
        elif line.startswith("> "): flush(); out.append(f'<p class="lede">{inline(line[2:])}</p>')
        elif line.startswith("goals:"):
            flush(); items = [x.strip() for x in line[6:].split(";") if x.strip()]
            out.append('<div class="goals"><b>After this chapter you can</b><ul>' + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul></div>")
        elif line.startswith("## "): flush(); out.append(f"\n<h3>{inline(line[3:])}</h3>")
        elif line.startswith("|"): para and flush(); bullets and flush(); table.append(line)
        elif line.startswith("- "): para and flush(); table and flush(); bullets.append(line[2:])
        elif line.startswith("!! "): flush(); out.append(f'<div class="box trap"><b>Pitfall</b><p>{inline(line[3:])}</p></div>')
        elif line.startswith("! "): flush(); out.append(f'<div class="box rule"><b>Remember</b><p>{inline(line[2:])}</p></div>')
        elif line.startswith("?? "): flush(); q, _, a = line[3:].partition("||"); qs.append((q.strip(), a.strip()))
        else: table and flush(); bullets and flush(); para.append(line.strip())
    close_chapter()
    return "\n".join(out) + "\n"

def main():
    n = 0
    for f in sorted(ROOT.glob("book/src/vol*/*.atlas")):
        vol = f.parent.name
        dst = ROOT / "book" / vol / (f.stem + ".html"); dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(convert(f.read_text())); n += 1
    print(f"converted {n} chapter files")

if __name__ == "__main__":
    main()
