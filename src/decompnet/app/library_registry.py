"""The library's self-declared repairs, run by every lane with no wiring in the app.

A decomp-repair module that declares `REPAIR` (decomprepair.registry) is run here with the context it says it needs:
the draft pass (`draft_repairs`, which the Deep Permuter's beam also asks with no limit) and the Deep Permuter's local
lane iterate `registry.all()` instead of one hand-written call per module, so a new module needs a library release and
the pin bump, and nothing in the app (tests/test_library_family_wiring.py checks that every declaration can run).
Modules wired by hand before the registry (about 700, listed in the library's tests/registry_legacy.txt) keep their calls
in `draft_repairs` and `deep_permuter`; `EXPLICIT` lists any declared module that is still wired by hand so the registry
skips it (a module is never run twice).

The JSON rules are the exception to "a library release and the pin bump": the installed Python package lists only the
rules its own (older) rule engine reads, while the pinned Rust library (repair_library.toml) ships its own `rules/` and
runs them. `library_rules` lists the Rust library's rules, so a rule shipped since the package's tag is offered by every
lane too (none of the 177 shipped since was: prove_chain on an IDO game never saw the rules that closed two of its
functions). They are also run by the Rust library when the package lists them as well (the home's own rules it can read):
the package's engine reads `gate.asm_has` only in splat listings, so on a GBA listing a home rule made its child only
when four or more repairs were batched into the library, and none when a chain named that one family.

The same goes for the modules written in Rust alone. The package lists those of the engine file beside it, which the app
replaces with the pinned library (native_library.ensure_repair_library); an environment that was synced but never got that
file listed 276 of them while the pinned library, found in the data folder, had 1,330 (a prove_chain there offered no
child of the family that closed an IDO function). `library_rules` lists those the package lacks too.

A module the package also has is taken from the Rust library when the library declares it needs something the package's
declaration doesn't pass (`_needs_more`). Eight modules take the target's listing that way (decomp-repair #8680 guarded
`call_store_swap`, `guarded_leaf_switch`, `else_chain_compare_zero` and `scaled_byte_table` by it): the package's entry
called them without it, so its own unguarded Python ran in one lane and the guarded Rust made nothing in another."""
import dataclasses
import os
import re

from decomprepair import registry

from . import (
    library_regexes,  # noqa: F401  (replaces the package's expressions that can freeze the app)
    rules_signature,  # noqa: F401  (installs the cheaper rules.signature)
)

EXPLICIT = frozenset()   # declared modules that stay wired by hand because the order of their call matters


RULE_CALL = 'library_registry.run_rule'  # generation_calls.CALLS: how the local lane's subprocess runs a library rule
_RULES = [None, []]  # (what the rule folders were, the rules the Rust library listed then)


def _changed(folder):
    try:
        return os.stat(folder).st_mtime_ns if folder else None
    except OSError:
        return None


def _needs_more(repair, packaged):
    """Whether the pinned library's module asks for something the package's declaration of it doesn't pass."""
    return repair.module in packaged and bool(set(repair.needs) - set(packaged[repair.module].needs))


def _asked_of_the_library(repair):
    """`repair` answered by the pinned library whoever calls it. Its own `function()` gives a module already imported
    under its name, which for a module the package also has is the package's Python, with fewer parameters."""
    from ..repairs import _registry as rust

    class Pinned(rust.Repair):
        def function(self):
            return self.variants

    fields = {field.name: getattr(repair, field.name) for field in dataclasses.fields(repair)}
    return Pinned(**{**fields, 'variants': rust._runner(repair.module)})


def library_rules():
    """The pinned Rust library's JSON rules, its Rust-only modules that the installed package doesn't list
    (`decompnet.repairs._registry` repairs, whose `variants` asks the library), and the modules it asks more context for
    than the package's declaration does, or [] without a built library. Each replaces the installed package's of the same
    name (`everything`). Read again when a rule file changes."""
    from decomprepair import rules
    shipped = os.environ.get('DECOMP_REPAIR_SHIPPED_RULES')
    # (its time too: newer releases' rules arrive in that same folder, app/rule_updates.py)
    key = (rules.signature(), shipped, _changed(shipped), os.environ.get(rules.ENVIRONMENT))
    if _RULES[0] != key:
        try:
            from ..repairs import _registry as rust
            packaged = {repair.module: repair for repair in registry.all()}
            listed = []
            for repair in rust.declared():
                if repair.rule or (repair.rust_only and repair.module not in packaged):
                    listed.append(repair)
                elif _needs_more(repair, packaged):
                    listed.append(_asked_of_the_library(repair))
        except Exception:  # noqa: BLE001 - no built library (CI, a fresh install): the package's rules only, as before
            listed = []
        _RULES[:] = [key, listed]
    return _RULES[1]


def everything():
    """The package's declared repairs, with the library's rules (`library_rules`) added to them or put in place of the
    package's own copy, lowest `order` first."""
    declared, rust = list(registry.all()), library_rules()
    if not rust:
        return declared
    replaced = {repair.module for repair in rust}
    kept = [repair for repair in declared if repair.module not in replaced]
    return sorted([*kept, *rust], key=lambda repair: getattr(repair, 'order', 1000))


def run_declared(module, context):
    """What the declared repair `module` gives for `context` (`draft_context`). The server's call goes to a proposal
    worker (offload.EXTRA), so a repair that ends its process costs only itself."""
    repair = next(repair for repair in everything() if repair.module == module)
    return repair.function()(**repair.arguments(context))


def run_rule(module, **context):
    """[(family, source)] of a library repair asked for by name (a rule of `library_rules`, or one no lane lists), for
    the local lane's subprocess (RULE_CALL) and, through a proposal worker (offload.EXTRA), for the server."""
    from ..repairs import _registry as rust
    return rust.run_json(module, context)


def runnable(lane, arch=None, unlimited=False, directives=False):
    """The declared repairs for `lane` ('draft' or 'local'), in registry order. A draft pass with no limit is the beam's.
    `directives`: only the repairs that read the function's own `#` lines (the registry's `directives` flag, a library newer
    than the one that added it has it), which the draft pass runs on a function it otherwise masks."""
    lanes = (lane, 'beam') if lane == 'draft' and unlimited else (lane,)
    return [repair for repair in everything()
            if repair.module not in EXPLICIT and any(repair.runs_in(item, arch) for item in lanes)
            and (not directives or getattr(repair, 'directives', False))]


def wanted(repair):
    """Whether a generation session that names its families (repair_generation.session) asks for one of this repair's:
    the hand-wired modules are skipped by their FAMILIES, but a declared module is called through the registry, which
    has none, so every Rust module ran for a prove_chain that named one family (a 5,820-instruction function: 943 s)."""
    from . import repair_generation
    return any(repair_generation.wanted(family) for family in repair.families) if repair.families else True


def families():
    """Every family name the declared repairs label children with: what the agents are told they may ask for."""
    return tuple(family for repair in everything() for family in repair.families)


def draft_context(source, name, header, arch, asm, flags, words=None, callees='', tables=None, rows=None):
    """What the declared repairs may ask for. `words`: {symbol: the 32-bit word at its address} for the function's float
    constants (float_literal_words.read), the game data the library can't read itself. `callees`: the matched C of the
    function's callees (capture_followup_repairs.callee_evidence), a callee's own parameters for a family that changes a
    call (missing_call_argument_local); a library older than the registry's `callees` key never asks for it.
    `rows`: the judge's differing rows for the source, which the library's measured repairs read
    (swap_measured_mixed_width_spills, in the beam and local lanes). Always present, empty when the caller has none:
    the registry hands a module every key it needs that isn't OPTIONAL, so without it every unlimited draft pass (the
    beam, prove_chain) and the Deep Permuter's local lane stopped with KeyError 'rows' (a 643-instruction N64 function)."""
    return dict(source=source, name=name, header=header or '', arch=arch, asm=asm or '', flags=tuple(flags or ()),
                words=dict(words or {}), callees=callees or '',
                tables=[[low, list(targets)] for low, targets in tables or ()], rows=list(rows or ()))


MAX_HELPERS = 4  # each one is another run of every family


def helpers(source: str, name: str) -> list[str]:
    """The `static` functions of `source` that `name` calls, its own helpers and theirs. The families edit the function
    they are given, and a helper the target inlines was never one: a local to split inside it (jackiechandh
    sub_08013A0C, 80 -> 0) went unoffered. Ask them again with each helper's name; the child is still the whole file."""
    bodies = {}
    for match in re.finditer(r'^[ \t]*static\b[^;{}()=]*?\b(\w+)[ \t]*\([^;{}]*\)\s*\{', source, re.M):
        depth, at = 1, match.end()
        while at < len(source) and depth:
            depth += {'{': 1, '}': -1}.get(source[at], 0)
            at += 1
        bodies[match[1]] = source[match.end():at]
    own = re.search(rf'\b{re.escape(name)}[ \t]*\([^;{{}}]*\)\s*\{{', source)
    if not own:
        return []
    found, todo = [], [source[own.end():]]
    while todo:
        body = todo.pop()
        for helper, text in bodies.items():
            if helper != name and helper not in found and re.search(rf'(?<![\w.>]){helper}\s*\(', body):
                found.append(helper)
                todo.append(text)
    return found[:MAX_HELPERS]


def local_calls(context):
    """The Deep Permuter's local lane calls (name, args, kwargs) for the declared repairs: the subprocess runs
    `registry.run`, which labels what each returns. `context` holds what the lane has (see `draft_context`)."""
    arch = context.get('arch')
    library = {repair.module for repair in library_rules()}
    return [(RULE_CALL if repair.module in library else 'decomprepair.registry.run', (repair.module,),
             {key: list(value) if isinstance(value, tuple) else value for key, value in repair.arguments(context).items()})
            for repair in runnable('local', arch)]
