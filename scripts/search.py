"""Uses the C++ engine when built, otherwise the same logic in Python."""
try:
    import tb_search
except ImportError:
    tb_search = None


def _py_rank(query, titles, bodies):
    words = query.split()
    hits = []
    for i, (title, body) in enumerate(zip(titles, bodies)):
        scores = [10 * title.count(w) + body.count(w) for w in words]
        if all(scores):
            hits.append((sum(scores), i))
    return [i for _, i in sorted(hits, key=lambda h: -h[0])]


def rank(query, titles, bodies):
    engine = tb_search.rank if tb_search else _py_rank
    return engine(query.casefold(),
                  [t.casefold() for t in titles],
                  [b.casefold() for b in bodies])
