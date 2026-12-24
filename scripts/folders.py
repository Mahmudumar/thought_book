"""The folder tree. Rows are (id, parent_id, name)."""


def tree(rows):
    """(id, depth, name) in display order. A folder whose parent is missing, or
    that sits in a loop, is shown at the top so it is never lost from view."""
    ids = {r[0] for r in rows}
    children = {}
    for folder_id, parent, name in rows:
        children.setdefault(parent if parent in ids else None, []).append(
            (name.casefold(), folder_id, name))
    found, seen = [], set()

    def walk(entry, depth):
        _, folder_id, name = entry
        if folder_id in seen:
            return
        seen.add(folder_id)
        found.append((folder_id, depth, name))
        for child in sorted(children.get(folder_id, ())):
            walk(child, depth + 1)

    for entry in sorted(children.get(None, ())):
        walk(entry, 0)
    for folder_id, _, name in rows:
        walk((name.casefold(), folder_id, name), 0)
    return found


def subtree(rows, folder_id):
    """The folder and everything under it."""
    found = {folder_id}
    grew = True
    while grew:
        more = {r[0] for r in rows if r[1] in found} - found
        grew = bool(more)
        found |= more
    return found
