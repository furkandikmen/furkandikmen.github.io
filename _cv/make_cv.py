#!/usr/bin/env python3
"""
Writes the LaTeX source of the CV from the lists in _data.

    _data/cv.yml             the parts that appear only in the CV, and the order of the sections
    _data/education.yml      the website lists, used as they are
    _data/publications.yml
    _data/presentations.yml
    _data/teaching.yml

The result is _cv/build/cv.tex, with a copy of _cv/style.tex next to it.
GitHub runs this script and typesets the result with XeLaTeX after every change
(see .github/workflows/site.yml), so you don't need to edit or run it.

To make the PDF on your own computer (needs Python with PyYAML, and TeX Live):
    python3 _cv/make_cv.py
    cd _cv/build && latexmk -xelatex cv.tex
"""

import datetime
import pathlib
import re
import shutil
import sys
import urllib.parse

try:
    import yaml
except ImportError:
    sys.exit("This script needs PyYAML (pip install pyyaml).")

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE.parent / "_data"
BUILD = HERE / "build"

MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")

# The name that is made bold in author lists (set from "name" in cv.yml).
OWNER = ""


class CVError(Exception):
    """A problem in one of the lists, explained in plain words."""


# ------------------------------------------------------------------ reading

def read_list(name):
    path = DATA / name
    if not path.exists():
        raise CVError(f"_data/{name} is missing.")
    try:
        with path.open(encoding="utf-8") as handle:
            return yaml.safe_load(handle)
    except yaml.YAMLError as problem:
        raise CVError(f"_data/{name} could not be read. Check the quotes and the spaces at the "
                      f"start of the lines around the place shown below.\n{problem}")


def as_entries(value):
    """Keeps only the entries of a list that are written as 'key: value' blocks."""
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


# ------------------------------------------------------------------ text

SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
           "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
           "^": r"\textasciicircum{}"}


def escape(text):
    return "".join(SPECIAL.get(char, char) for char in text)


def clean(value, strip=True):
    """A value from a list as one line of plain text."""
    if value is None:
        return ""
    text = re.sub(r"\s+", " ", str(value))
    return text.strip() if strip else text


def tex(value, strip=True, bold_owner=True):
    """Plain text with *italics* and **bold**, as in the website lists, turned into LaTeX."""
    text = escape(clean(value, strip))
    text = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", text)
    text = re.sub(r"\*(.+?)\*", r"\\emph{\1}", text)
    text = text.replace("LaTeX", r"\LaTeX{}")
    if bold_owner and OWNER:
        name = escape(OWNER)
        text = text.replace(name, r"\textbf{" + name + "}")
    return text


def tex_url(url):
    url = urllib.parse.quote(clean(url), safe=":/?#[]@!$&'()*+,;=%")
    url = url.replace("~", "%7E")
    return url.replace("%", r"\%").replace("#", r"\#")


def is_web(url):
    return clean(url).startswith(("http://", "https://"))


def pick_link(links, prefer=()):
    """The address an entry links to: the first web link, or the first one with a preferred label."""
    found = [(clean(link.get("label")).lower(), clean(link.get("url")))
             for link in as_entries(links) if is_web(link.get("url"))]
    for label in prefer:
        for name, url in found:
            if name == label:
                return url
    return found[0][1] if found else None


def underlined(raw, italic=False):
    """Words with a line under them that can still break across lines (see \\ulword in style.tex)."""
    words = []
    for part in re.split(r"(\*[^*]+\*)", clean(raw)):
        slanted = italic
        if len(part) > 2 and part.startswith("*") and part.endswith("*"):
            part, slanted = part[1:-1], True
        for bit in re.split(r"(\s+)", part):
            if bit.isspace():
                words.append(None)
            elif bit:
                words.append(r"\emph{%s}" % escape(bit) if slanted else escape(bit))
    out = []
    for word in words:
        if word is None:
            if out and out[-1] != r"\ulspace{}":
                out.append(r"\ulspace{}")
        else:
            out.append(r"\ulword{%s}" % word)
    while out and out[-1] == r"\ulspace{}":
        out.pop()
    return "".join(out)


def link_text(raw, url, italic=False):
    """Text that links to url, underlined as in the earlier CV. Plain text when there is no web link."""
    if url and is_web(url):
        return r"\href{%s}{%s}" % (tex_url(url), underlined(raw, italic))
    return tex("*%s*" % clean(raw)) if italic else tex(raw)


def split_authors(info):
    """'A and B. *Venue* 3. Publisher.'  ->  ('A and B', '*Venue* 3. Publisher.')"""
    for match in re.finditer(r"\.\s+", info):
        before = info[:match.start()]
        if "*" in before:
            break
        if re.search(r"(?:^|[\s,.])\w$", before):  # an initial, as in "A. Sumru Özsoy"
            continue
        return before.strip(), info[match.end():].strip()
    return "", info


def with_note(text, note):
    """'Venue.' -> 'Venue (note).'"""
    text = text.rstrip()
    if text.endswith("."):
        return f"{text[:-1]} ({note})."
    return f"{text} ({note})" if text else f"({note})"


def end_mark(title):
    return "" if title[-1:] in ".?!" else "."


# ------------------------------------------------------------------ website lists

def education_section(block):
    lines = []
    for degree in as_entries(block.get("extra")) + as_entries(read_list("education.yml")):
        entry = [r"\cvdate{%s}\textbf{%s}" % (tex(degree.get("year")), tex(degree.get("degree")))]
        if clean(degree.get("details")):
            entry.append(r"\cvline %s" % tex(degree.get("details")))
        if clean(degree.get("thesis_title")):
            label = tex(degree.get("thesis_label") or "Thesis")
            title = link_text(degree.get("thesis_title"), degree.get("thesis_url"), italic=True)
            entry.append(r"\cvline{\small %s: %s\par}" % (label, title))
        if clean(degree.get("cv_note")):
            entry.append(r"\cvline{\small %s\par}" % tex(degree.get("cv_note")))
        lines.append("\n".join(entry) + r"\par")
    return lines


PUBLICATION_GROUPS = (
    ("book", "Books"),
    ("journal", "Journal articles"),
    ("chapter", "Book chapters"),
    ("submitted", "Submitted/under contract"),
    ("proceedings", "Proceedings"),
    ("other", "Other publications"),
)

NOT_YET_PUBLISHED = ("under", "submitted", "in preparation", "revise", "revised", "resubmitted")


def publication_group(item):
    year = clean(item.get("year")).lower()
    kind = clean(item.get("type")).lower()
    if year.startswith(NOT_YET_PUBLISHED):
        return "submitted"
    return {"book": "book", "journal": "journal", "squib": "journal",
            "book chapter": "chapter", "proceedings": "proceedings"}.get(kind, "other")


def publication_text(item):
    kind = clean(item.get("type")).lower()
    title = clean(item.get("title"))
    authors, rest = split_authors(clean(item.get("info")))
    if kind == "squib":
        rest = with_note(rest, "squib")
    url = pick_link(item.get("links"))
    book = kind == "book"

    # As in the earlier CV, the journal or book (the first *italic* part) is the link.
    venue = re.search(r"\*([^*]+)\*", rest)
    if url and venue:
        title_tex = (r"\emph{%s}%s" if book else "“%s%s”") % (tex(title), end_mark(title))
        rest_tex = (tex(rest[:venue.start()], strip=False)
                    + link_text(venue.group(1), url, italic=True)
                    + tex(rest[venue.end():], strip=False))
    elif url:
        title_tex = (link_text(title, url, italic=True) + end_mark(title) if book
                     else "“%s%s”" % (link_text(title, url), end_mark(title)))
        rest_tex = tex(rest)
    else:
        title_tex = (r"\emph{%s}%s" if book else "“%s%s”") % (tex(title), end_mark(title))
        rest_tex = tex(rest)

    parts = [tex(authors) + "."] if authors else []
    parts.append(title_tex)
    if rest_tex:
        parts.append(rest_tex)
    return " ".join(parts)


def publications_section(block):
    groups = {key: [] for key, _ in PUBLICATION_GROUPS}
    for item in as_entries(block.get("extra")) + as_entries(read_list("publications.yml")):
        groups[publication_group(item)].append(item)
    lines = []
    for key, heading in PUBLICATION_GROUPS:
        if not groups[key]:
            continue
        lines.append(r"\cvsubsection{%s}" % escape(heading))
        for item in groups[key]:
            year = "" if key == "submitted" else tex(item.get("year"))
            lines.append(r"\cvdate{%s}%s\par" % (year, publication_text(item)))
    return lines


def presentation_text(item):
    kind = clean(item.get("type")).lower()
    title = clean(item.get("title"))
    authors, rest = split_authors(clean(item.get("info")))
    if kind in ("poster", "keynote"):
        rest = f"{kind.capitalize()}, {rest}"
    if kind == "upcoming":
        rest = with_note(rest, "upcoming")
    title_tex = "“%s%s”" % (tex(title), end_mark(title))
    url = pick_link(item.get("links"), prefer=("pdf", "handout", "slides", "poster", "abstract"))
    if url:
        title_tex = r"\href{%s}{%s}" % (tex_url(url), title_tex)
    parts = [tex(authors) + "."] if authors else []
    parts.append(title_tex)
    if rest:
        parts.append(tex(rest))
    return " ".join(parts)


def presentations_section(block):
    items = as_entries(block.get("extra")) + as_entries(read_list("presentations.yml"))
    invited = [item for item in items
               if clean(item.get("type")).lower() in ("invited talk", "keynote")]
    others = [item for item in items if not any(item is chosen for chosen in invited)]
    groups = [("Invited talks", invited), ("Conference presentations", others)] if invited \
        else [("", others)]
    lines = []
    for heading, group in groups:
        if heading and group:
            lines.append(r"\cvsubsection{%s}" % heading)
        for item in group:
            lines.append(r"\cvdate{%s}%s\par" % (tex(item.get("year")), presentation_text(item)))
    return lines


def term_span(terms):
    """['Fall 2019', 'Spring 2021'] -> '2019–2021'; a single term is shown as it is."""
    distinct = []
    for term in terms:
        term = re.sub(r"\s*\(.*?\)", "", clean(term))
        if term and term not in distinct:
            distinct.append(term)
    if len(distinct) == 1:
        return tex(distinct[0])
    years = sorted({int(year) for term in distinct for year in re.findall(r"\b(?:19|20)\d\d\b", term)})
    if not years:
        return ""
    return str(years[0]) if years[0] == years[-1] else f"{years[0]}–{years[-1]}"


def teaching_section(block):
    teaching = read_list("teaching.yml")
    lines = []
    for section in as_entries((teaching or {}).get("sections") if isinstance(teaching, dict) else None):
        role = tex(section.get("heading"))
        for group in as_entries(section.get("groups")):
            courses = as_entries(group.get("courses"))
            terms = [term for course in courses for term in (course.get("terms") or [])]
            where = r"\emph{%s}" % tex(group.get("title"))
            if clean(group.get("place")):
                where += ", " + tex(group.get("place"))
            head = (r"\textbf{%s}, " % role if role else "") + where
            names = "; ".join(" ".join(filter(None, (tex(course.get("code")), tex(course.get("name")))))
                              for course in courses)
            entry = r"\cvdate{%s}%s" % (term_span(terms), head)
            if names:
                entry += "\n" + r"\cvline{\small %s\par}" % names
            lines.append(entry + r"\par")
    return lines


WEBSITE_LISTS = {
    "education.yml": education_section,
    "publications.yml": publications_section,
    "presentations.yml": presentations_section,
    "teaching.yml": teaching_section,
}


# ------------------------------------------------------------------ CV-only sections

def cv_only_section(block):
    lines = []
    if clean(block.get("text")):
        lines.append(r"\cvtext %s\par" % tex(block.get("text")))
    for item in block.get("entries") or []:
        if not isinstance(item, dict):
            item = {"text": item}
        if clean(item.get("subheading")):
            lines.append(r"\cvsubsection{%s}" % tex(item.get("subheading")))
            continue
        rows = []
        if clean(item.get("title")):
            title = r"\textbf{%s}" % tex(item.get("title"))
            if is_web(item.get("url")):
                title = r"\href{%s}{%s}" % (tex_url(item.get("url")), title)
            rows.append(("normal", title))
        if clean(item.get("text")):
            rows.append(("normal", tex(item.get("text"))))
        if clean(item.get("details")):
            rows.append(("small", tex(item.get("details"))))
        if not rows:
            continue
        entry = []
        for number, (size, text) in enumerate(rows):
            start = r"\cvdate{%s}" % tex(item.get("when")) if number == 0 else r"\cvline "
            entry.append(start + (r"{\small %s\par}" % text if size == "small" else text))
        lines.append("\n".join(entry) + r"\par")
    return lines


# ------------------------------------------------------------------ the document

def body(cv):
    sections = cv.get("sections")
    if not isinstance(sections, list) or not sections:
        raise CVError('_data/cv.yml has no "sections" list.')
    out = []
    for number, block in enumerate(sections, start=1):
        if not isinstance(block, dict) or not clean(block.get("heading")):
            raise CVError(f'Section number {number} in _data/cv.yml has no "heading:".')
        source = clean(block.get("from"))
        if source and source not in WEBSITE_LISTS:
            raise CVError(f'In _data/cv.yml, the section "{clean(block.get("heading"))}" says '
                          f'"from: {source}", but it can only be one of '
                          + ", ".join(WEBSITE_LISTS) + ".")
        lines = WEBSITE_LISTS[source](block) if source else cv_only_section(block)
        if lines:
            out.append(r"\cvsection{%s}" % tex(block.get("heading"), bold_owner=False))
            out.extend(lines)
            out.append("")
    return "\n".join(out)


def contact(cv):
    items = []
    email = clean(cv.get("email"))
    if email:
        items.append(r"\href{mailto:%s}{%s}" % (tex_url(email), escape(email)))
    website = clean(cv.get("website"))
    if website:
        address = website if is_web(website) else "https://" + website
        shown = re.sub(r"^https?://", "", website).rstrip("/")
        items.append(r"\href{%s}{%s}" % (tex_url(address), escape(shown)))
    return r"\cvsep{}".join(items)


DOCUMENT = r"""% Written by _cv/make_cv.py from the lists in _data. Changes made here are overwritten.
\documentclass[11pt]{article}
\input{style.tex}
\hypersetup{pdftitle={<<NAME>>, CV}, pdfauthor={<<NAME>>}}
\newcommand{\cvupdated}{<<UPDATED>>}
\begin{document}
\cvheader{<<NAME>>}{<<CONTACT>>}

<<BODY>>
\end{document}
"""


def main():
    global OWNER
    try:
        cv = read_list("cv.yml")
        if not isinstance(cv, dict):
            raise CVError("_data/cv.yml is empty or not written as 'key: value' lines.")
        OWNER = clean(cv.get("name"))
        if not OWNER:
            raise CVError('_data/cv.yml has no "name:".')
        today = datetime.datetime.now(datetime.timezone.utc).date()
        document = (DOCUMENT
                    .replace("<<NAME>>", tex(OWNER, bold_owner=False))
                    .replace("<<UPDATED>>", f"{MONTHS[today.month - 1]} {today.year}")
                    .replace("<<CONTACT>>", contact(cv))
                    .replace("<<BODY>>", body(cv)))
    except CVError as problem:
        # Shown in red on the GitHub Actions page.
        print("::error title=The CV could not be made::" + str(problem).replace("\n", "%0A"))
        print(problem, file=sys.stderr)
        return 1
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "cv.tex").write_text(document, encoding="utf-8")
    shutil.copyfile(HERE / "style.tex", BUILD / "style.tex")
    print(f"Wrote {BUILD / 'cv.tex'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
