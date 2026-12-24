"""Titles are stored as PREFIX + encrypted token."""
PREFIX = "enc1:"


def seal(title, encrypt):
    return PREFIX + encrypt(title).decode() if title else ""


def open_(stored, decrypt):
    """Plain (old) or unreadable titles come back unchanged, so nothing is lost."""
    if not stored or not stored.startswith(PREFIX):
        return stored or ""
    try:
        return decrypt(stored[len(PREFIX):])
    except Exception:
        return stored


def migrate(conn, encrypt, decrypt):
    """Encrypt plaintext titles, all or nothing. Returns how many changed."""
    rows = conn.execute(
        "SELECT id, title FROM notes WHERE title != '' AND title NOT LIKE ?",
        (PREFIX + "%",)).fetchall()
    if not rows:
        return 0
    conn.execute("PRAGMA secure_delete = ON")
    with conn:  # rolls back if anything fails
        for note_id, title in rows:
            sealed = seal(title, encrypt)
            if decrypt(sealed[len(PREFIX):]) != title:
                raise ValueError("Title check failed")
            conn.execute("UPDATE notes SET title=? WHERE id=?", (sealed, note_id))
    conn.execute("VACUUM")  # drop leftover plaintext from the file
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # and from the log
    return len(rows)
