"""Calls around a `switch` in the look-alike fit (app/twin_evidence.py)."""
from decompnet.app import twin_evidence


def test_a_missing_statement_goes_only_where_it_would_run():
    runs = twin_evidence._runs_here
    assert runs('void f(void) {\n    a = 1;\n') and runs('void f(void) {\n    switch (x) {\n    case 1:\n')
    assert not runs('void f(void) {\n    switch (x) {\n')
    assert not runs('    if (a)\n') and not runs('    } else\n')
    assert not runs('    case 1:\n        a = 2;\n        break;\n')


def test_a_call_before_a_switch_can_be_what_it_switches_on():
    source = 'void f(S *r) {\n    g(r->a, 1);\n    switch (r->b) {\n    case 1:\n        break;\n    }\n}\n'
    seen = twin_evidence.Statements.__new__(twin_evidence.Statements)
    seen.text = source.split('\n')
    seen.code, seen.body = source, type('B', (), {'source': source})
    seen.starts = [0]
    for line in seen.text:
        seen.starts.append(seen.starts[-1] + len(line) + 1)
    [edits] = seen.switched()
    assert twin_evidence.replace(source, edits) == source.replace('    g(r->a, 1);\n', '').replace('r->b', 'g(r->a, 1)')
