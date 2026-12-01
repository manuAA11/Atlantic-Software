"""Stable syntax digest across supported Python versions and Windows checkouts."""
import ast
import hashlib
import json


def syntax_sha256(source, *, excluded_methods=()):
    tree=ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node,ast.ClassDef):
            node.body=[item for item in node.body if not isinstance(item,(ast.FunctionDef,ast.AsyncFunctionDef)) or item.name not in excluded_methods]
    def stable(value):
        if isinstance(value,ast.AST):
            # Python adds optional AST fields over time. Omit absent/empty fields
            # so the same source has the same signature under 3.11 and 3.14.
            return {'node':type(value).__name__,**{key:stable(item) for key,item in ast.iter_fields(value) if item is not None and item!=[]}}
        if isinstance(value,list):return [stable(item) for item in value]
        if isinstance(value,bytes):return {"bytes":value.hex()}
        if isinstance(value,complex):return {"complex":[value.real,value.imag]}
        if value is Ellipsis:return {"ellipsis":True}
        return value
    encoded=json.dumps(stable(tree),ensure_ascii=False,sort_keys=True,separators=(',',':'))
    return hashlib.sha256(encoded.encode('utf-8')).hexdigest()


def reverse_reviewed_patch(source, patch):
    """Verify exact reviewed hunks, then restore the historical baseline for hashing.

    Does not update the baseline digest or ignore any unlisted driver instruction.
    A drift in either the patch context or current code fails closed.
    """
    import re
    lines = source.splitlines(keepends=True)
    patch_lines = patch.splitlines(keepends=True)
    hunks = []
    cursor = 0
    while cursor < len(patch_lines):
        header = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', patch_lines[cursor])
        if not header:
            cursor += 1
            continue
        cursor += 1
        before, after = [], []
        while cursor < len(patch_lines) and not patch_lines[cursor].startswith('@@'):
            line = patch_lines[cursor]
            if line.startswith(' '): before.append(line[1:]); after.append(line[1:])
            elif line.startswith('-'): before.append(line[1:])
            elif line.startswith('+'): after.append(line[1:])
            else: raise AssertionError('Invalid reviewed patch')
            cursor += 1
        assert len(before) == int(header[2] or 1)
        assert len(after) == int(header[4] or 1)
        hunks.append((int(header[3])-1, before, after))
    assert hunks, 'Missing reviewed hardware patch'
    for start, before, after in reversed(hunks):
        assert lines[start:start+len(after)] == after, 'Unreviewed hardware drift'
        lines[start:start+len(after)] = before
    return ''.join(lines)
