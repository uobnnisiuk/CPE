"""Opt-in L1 adapter. No file names, git, fuzzy matching or shell commands."""

# The following function is extracted unchanged from Aider v0.86.1
# aider/coders/editblock_coder.py, b8b521f143f06be420e0c3ea4fe0a7fddc8db0da.
# Apache-2.0, see licenses/Aider-Apache-2.0.txt. All surrounding code is CPE.
def perfect_replace(whole_lines, part_lines, replace_lines):
    part_tup = tuple(part_lines)
    part_len = len(part_lines)

    for i in range(len(whole_lines) - part_len + 1):
        whole_tup = tuple(whole_lines[i : i + part_len])
        if part_tup == whole_tup:
            res = whole_lines[:i] + replace_lines + whole_lines[i + part_len :]
            return "".join(res)


SEARCH = "<<<<<<< SEARCH\n"
DIVIDE = "=======\n"
END = ">>>>>>> REPLACE"


def prompt(request, spec, code, prefix, errors):
    import json
    text = ("Repair one Python function. Return only SEARCH/REPLACE blocks. "
            "Copy exact complete lines from the existing body, including indentation. "
            "Change only incorrect lines. Keep the signature unchanged. No imports, raise, "
            "extra definitions or changes to inputs. Use this exact format:\n"
            "<<<<<<< SEARCH\n    old line\n=======\n    new line\n>>>>>>> REPLACE\n"
            + request + "\nContract: " + json.dumps(spec, ensure_ascii=False)
            + ("\nRead-only dependencies:\n"+prefix if prefix else "")
            + "\nExisting code:\n"+code+"\nPublic defects: "+json.dumps(errors, ensure_ascii=False))
    return dict(format="python", text=text, start=SEARCH)


def apply(source, response):
    """Apply one transaction to the current body. A rejected edit yields no function."""
    header, _, body = source.partition("\n")
    parts = (SEARCH+response).rstrip().split(END)
    if parts[-1] or not 2 <= len(parts) <= 5:
        return ""
    for chunk in parts[:-1]:
        chunk = chunk.lstrip("\n")
        if not chunk.startswith(SEARCH) or chunk.count(DIVIDE) != 1:
            return ""
        old, new = chunk[len(SEARCH):].split(DIVIDE)
        lines, match = body.splitlines(True), old.splitlines(True)
        if not old.strip() or SEARCH in chunk[len(SEARCH):]:
            return ""
        if sum(lines[i:i+len(match)] == match for i in range(len(lines)-len(match)+1)) != 1:
            return ""
        body = perfect_replace(lines, match, new.splitlines(True))
        if not body or len(body.encode()) > 24000:
            return ""
    return header+"\n"+body.rstrip()+"\n"
