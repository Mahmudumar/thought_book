"""Plain-text checklists."""
TODO, DONE = "☐ ", "☑ "


def toggle(line):
    if line.startswith(TODO):
        return DONE + line[2:]
    if line.startswith(DONE):
        return TODO + line[2:]
    return TODO + line


def to_markdown(text):
    return "\n".join("- " + l if l.startswith((TODO, DONE)) else l
                     for l in text.split("\n"))
