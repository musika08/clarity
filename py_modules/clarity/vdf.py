"""A small reader for Valve's KeyValues text files (libraryfolders.vdf, appmanifest_*.acf).

Only what those files use: quoted keys and values, nested { } blocks, \\ and \" escapes, // comments.
Keys are lowercased (Steam is not consistent about their case); values are kept as written.
"""

_ESCAPES = {"\\": "\\", '"': '"', "n": "\n", "t": "\t"}


def _tokens(text: str):
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif c == "/" and text.startswith("//", i):
            nl = text.find("\n", i)
            i = n if nl < 0 else nl + 1
        elif c in "{}":
            yield c
            i += 1
        elif c == '"':
            i += 1
            out = []
            while i < n and text[i] != '"':
                if text[i] == "\\" and i + 1 < n:
                    out.append(_ESCAPES.get(text[i + 1], text[i + 1]))
                    i += 2
                else:
                    out.append(text[i])
                    i += 1
            if i >= n:
                raise ValueError("unterminated string")
            i += 1
            yield ("s", "".join(out))
        else:
            start = i
            while i < n and not text[i].isspace() and text[i] not in '{}"':
                i += 1
            yield ("s", text[start:i])


def parse_vdf(text: str) -> dict:
    """The file as nested dicts of strings. Raises ValueError on unbalanced braces or a key without a value."""
    stack = [{}]
    key = None
    for tok in _tokens(text):
        if tok == "{":
            if key is None:
                raise ValueError("block without a key")
            child = {}
            stack[-1][key] = child
            stack.append(child)
            key = None
        elif tok == "}":
            if key is not None or len(stack) == 1:
                raise ValueError("unbalanced braces")
            stack.pop()
        elif key is None:
            key = tok[1].lower()
        else:
            stack[-1][key] = tok[1]
            key = None
    if key is not None or len(stack) != 1:
        raise ValueError("unbalanced braces")
    return stack[0]
