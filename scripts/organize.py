"""Pinned and favourite notes, and #tags."""
import re


def _marked(db, key):
    return {int(x) for x in db.get_config(key).split(",") if x}


def _toggle(db, key, note_id):
    ids = _marked(db, key) ^ {note_id}
    db.set_config(key, ",".join(map(str, sorted(ids))))


def pinned(db):
    return _marked(db, "pinned")


def toggle_pin(db, note_id):
    _toggle(db, "pinned", note_id)


def favourites(db):
    return _marked(db, "favourites")


def toggle_favourite(db, note_id):
    _toggle(db, "favourites", note_id)


COLOURS = (("Red", "#e5484d"), ("Orange", "#f76b15"), ("Yellow", "#f5c518"),
           ("Green", "#30a46c"), ("Blue", "#0090ff"), ("Purple", "#8e4ec6"))


def colours(db):
    """{note id: colour name}."""
    return {i: name for name, _ in COLOURS
            for i in _marked(db, "colour_" + name)}


def set_colour(db, note_id, chosen):
    """Give a note one colour, or none when chosen is None."""
    for name, _ in COLOURS:
        key = "colour_" + name
        if (note_id in _marked(db, key)) != (name == chosen):
            _toggle(db, key, note_id)


def tags(texts):
    found = set()
    for text in texts:
        found.update(t.casefold() for t in re.findall(r"(?<![\w#])#([^\W\d]\w*)", text))
    return sorted(found)


def links(text):
    """The note titles written as [[Title]], in order, without repeats."""
    found = {}
    for title in re.findall(r"\[\[([^\[\]\n]+)\]\]", text):
        if title.strip():
            found.setdefault(title.strip().casefold(), title.strip())
    return list(found.values())


def connections(note_id, title, text, notes):
    """notes is (id, title, body) triples. Returns (label, note id, title)
    rows; the id is None for a link to a note that does not exist yet."""
    by_title = {}
    for other, name, _ in notes:  # newest first: it wins a shared title
        by_title.setdefault((name or "").strip().casefold(), (other, name))
    rows = []
    for wanted in links(text):
        match = by_title.get(wanted.casefold())
        if match is None:
            rows.append((f"Links to: {wanted} (not written yet)", None, wanted))
        elif match[0] != note_id:
            rows.append((f"Links to: {match[1]}", *match))
    here = title.strip().casefold()
    rows += [(f"Linked from: {name}", other, name) for other, name, body in notes
             if other != note_id and here in (t.casefold() for t in links(body))]
    return rows


def graph_edges(notes):
    """notes is (id, title, body) triples. One (id, id) pair per linked couple."""
    by_title = {}
    for note_id, title, _ in notes:  # the first wins a shared title
        by_title.setdefault((title or "").strip().casefold(), note_id)
    edges = set()
    for note_id, _, body in notes:
        for wanted in links(body):
            other = by_title.get(wanted.casefold())
            if other is not None and other != note_id:
                edges.add((min(note_id, other), max(note_id, other)))
    return sorted(edges)


def _words(text):
    return set(re.findall(r"[^\W\d_]{5,}", text.casefold()))


def related(note_id, notes, limit=8):
    """Ids of the most similar notes, best first: shared #tags count most,
    then the share of longer words in common. Worked out on this computer."""
    mine = next((body for i, _, body in notes if i == note_id), "")
    my_tags, my_words = set(tags([mine])), _words(mine)
    scored = []
    for other, _, body in notes:
        if other == note_id:
            continue
        words = _words(body)
        shared = my_words & words
        overlap = len(shared) / len(my_words | words) if len(shared) > 2 else 0
        score = len(my_tags & set(tags([body]))) + overlap
        if score >= 0.1:
            scored.append((-score, other))
    return [other for _, other in sorted(scored)[:limit]]


def archived(db):
    return _marked(db, "archived")


def toggle_archive(db, note_id):
    _toggle(db, "archived", note_id)


SORTS = (("newest", "Newest First"), ("oldest", "Oldest First"),
         ("edited", "Last Edited"), ("title", "Title A–Z"))


def sort_notes(notes, mode):
    if mode == "edited":
        return sorted(notes, key=lambda n: n["updated_at"] or "", reverse=True)
    if mode == "title":
        return sorted(notes, key=lambda n: (n["title"] or "").casefold())
    return sorted(notes, key=lambda n: n["id"], reverse=mode != "oldest")


def prefix_lines(text, prefix):
    """Add prefix to every line, or remove it if every line has it. "1. " numbers."""
    lines = text.split("\n")
    if prefix == "1. ":
        if all(re.match(r"\d+\. ", line) for line in lines):
            return "\n".join(line.split(". ", 1)[1] for line in lines)
        return "\n".join(f"{n}. {line}" for n, line in enumerate(lines, 1))
    if all(line.startswith(prefix) for line in lines):
        return "\n".join(line[len(prefix):] for line in lines)
    return "\n".join(prefix + line for line in lines)


def parse_query(term):
    """Split a search into plain words and filters: tag:x, is:favourite,
    after:YYYY-MM-DD, before:YYYY-MM-DD. Anything else stays a word."""
    words, filters = [], {}
    for part in term.split():
        key, colon, value = part.partition(":")
        key, value = key.casefold(), value.casefold()
        if colon and key == "tag" and value.lstrip("#"):
            filters.setdefault("tags", set()).add(value.lstrip("#"))
        elif colon and key == "is" and value in ("favourite", "pinned"):
            filters.setdefault("marks", set()).add(value)
        elif (colon and key in ("after", "before")
              and re.fullmatch(r"\d{4}-\d\d-\d\d", value)):
            filters[key] = value
        else:
            words.append(part)
    return " ".join(words), filters


def matches(note, filters, tags_of_note, favourite_ids, pinned_ids):
    """Dates compare the day the note was last edited (UTC), inclusive."""
    day = (note["updated_at"] or "")[:10]
    marks = {"favourite": favourite_ids, "pinned": pinned_ids}
    return (filters.get("tags", set()) <= tags_of_note
            and all(note["id"] in marks[m] for m in filters.get("marks", ()))
            and ("after" not in filters or day >= filters["after"])
            and ("before" not in filters or "" < day <= filters["before"]))
