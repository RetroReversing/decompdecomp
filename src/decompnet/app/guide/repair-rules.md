# Repair rules: teach the library a rewrite

When you fix a near-match by rewriting one C shape into another, and the same shape will turn up in other functions,
save the rewrite as a rule with `add_repair_rule(function, rule)`. The draft pass, the beam and the Deep Permuter then
try it on every function of the game, and it is judged like any other repair: a rule only proposes C, the judge decides.

A rule is a JSON object. This is the library's own `abs_idiom` rule, four sites and all (a hand-written absolute value becomes `abs()`):

```json
{
  "schema": 1,
  "id": "abs_idiom",
  "families": [
    "abs_idiom",
    "abs_idiom_one"
  ],
  "archs": [
    "mips"
  ],
  "order": 63,
  "gate": [
    {
      "asm_has": [
        "negu",
        "neg",
        {
          "op": [
            "subu",
            "sub"
          ],
          "argc": 3,
          "arg1": "$zero"
        }
      ]
    }
  ],
  "sites": [
    {
      "match": "^(?P<lead>[ \\t]*)(?P<var>@IDENT@)\\s*=\\s*(?P<expr>[^;{}]+?)\\s*;[ \\t]*\\n[ \\t]*if\\s*\\(\\s*(?P<test>[^;{}]+?)\\s*<\\s*0\\s*\\)\\s*\\{\\s*(?P=var)\\s*=\\s*-\\s*(?P=var)\\s*;\\s*\\}(?!\\s*else\\b)",
      "where": [
        {
          "group_equals_any": {
            "group": "test",
            "of": [
              "var",
              "expr"
            ]
          }
        },
        {
          "declared_type": {
            "group": "var",
            "kind": "integer"
          }
        }
      ],
      "replace": "{lead}{var} = abs({expr:strip});"
    },
    {
      "match": "^(?P<lead>[ \\t]*)if\\s*\\(\\s*(?P<var>@IDENT@)\\s*<\\s*0\\s*\\)\\s*\\{\\s*(?P=var)\\s*=\\s*-\\s*(?P=var)\\s*;\\s*\\}(?!\\s*else\\b)",
      "where": [
        {
          "declared_type": {
            "group": "var",
            "kind": "integer"
          }
        }
      ],
      "replace": "{lead}{var} = abs({var});"
    },
    {
      "match": "^(?P<lead>[ \\t]*)(?P<var>@IDENT@)\\s*=\\s*(?P<expr>[^;{}]+?)\\s*;[ \\t]*\\n[ \\t]*if\\s*\\(\\s*0\\s*>\\s*(?P<test>[^;{}]+?)\\s*\\)\\s*\\{\\s*(?P=var)\\s*=\\s*-\\s*(?P=var)\\s*;\\s*\\}(?!\\s*else\\b)",
      "where": [
        {
          "group_equals_any": {
            "group": "test",
            "of": [
              "var",
              "expr"
            ]
          }
        },
        {
          "declared_type": {
            "group": "var",
            "kind": "integer"
          }
        }
      ],
      "replace": "{lead}{var} = abs({expr:strip});"
    },
    {
      "match": "^(?P<lead>[ \\t]*)if\\s*\\(\\s*0\\s*>\\s*(?P<var>@IDENT@)\\s*\\)\\s*\\{\\s*(?P=var)\\s*=\\s*-\\s*(?P=var)\\s*;\\s*\\}(?!\\s*else\\b)",
      "where": [
        {
          "declared_type": {
            "group": "var",
            "kind": "integer"
          }
        }
      ],
      "replace": "{lead}{var} = abs({var});"
    }
  ],
  "prepend_unless_declared": {
    "pattern": "^[ \\t]*(?:extern[ \\t]+)?(?:int|s32)[ \\t]+abs\\s*\\(",
    "text": "int abs(int);\n"
  },
  "children": {
    "all": "abs_idiom",
    "each": {
      "family": "abs_idiom_one",
      "when_sites_over": 1,
      "max": 7
    }
  }
}
```

- `id` and every family are lower-case names. A rule is saved as `<id>.json`; adding the same id again replaces it, which
  is how you correct one. An id of a rule the library ships is refused.
- `gate` (optional) makes the rule do nothing unless the target's assembly has one of the listed instructions.
  An entry `{"not_one_branch_per_condition": true}` makes a rule that drops a condition do nothing where the target has
  exactly as many conditional branches as the body states conditions (`if`, `while`, `for` with a test, `case`, `?`,
  both logical operators): each condition has its branch there, and one would be left without.
- `sites` (at most 10, each with at most 4 `where` guards): `match` is a Python regular expression (multi-line) run
  with comments and strings blanked, on the part `"in"` names: the function's `body` (the default), its `signature` (the parameter list), the `declarations` before its
  definition (externs, prototypes), its `return_type` (the definition up to its name), or `helpers` (the bodies of the
  `static` or `inline` functions of the file that it calls), or `macros` (the replacement text of the file's function-like macros that the function uses, at most 8). Library releases before a place refuse a rule that names it.
  In `match`, `@IDENT@` is a C identifier, `@INTEGER@` an integer type, `@PARENS@`
  one balanced parenthesised group (without `;{}`) and `@BODY@` what stands between a block's braces, its own blocks
  included (`\\{(?P<body>@BODY@)\\}`), both up to ten deep. `@PARAM0@` to `@PARAM9@`, in `match` and in `replace`, is the
  name of the function's own parameter of that number (0 is the first), so a rule can ask for "the first parameter"
  whatever the draft calls it; a site naming a parameter the function lacks, or has with no name, matches nothing. The
  token is not read in a `where` pattern: capture it (`(?P<p>@PARAM0@)`) and write `{p}` there. Each `{group}` in
  `replace` is that group's text (`{group:strip}` without surrounding blanks). A later site never takes text an earlier site took. `where` guards:
  `group_equals_any`, `group_differs` (`{"group": "g1", "from": ["g2"]}`: the text of `g1` is none of the others',
  as in "the two operands are not the same variable"), `declared_type` (the named group is declared an integer in the
  function, or a 64-bit one with `"kind": "int64"`; `"kind": "byte_array"` asks for `extern u8 name[];` above it), `never_written_through` (`{"never_written_through": "g"}`: the named
  group is a pointer the body only reads through, never writing its pointee or handing its value on, as adding `const`
  to it needs), `never_read_after` (`{"never_read_after": "g"}`: the local the group names is not read after the site
  before it is assigned again, so its assignment can go; a site in a loop or before a `goto` or label is refused),
  `group_compares` (`{"group_compares": {"group": "k", "op": ">=", "than": "n"}}`, or `">"`: both groups captured
  integer literals and `k` is at least, or above, `n`, as when a `while (j != k)` left at `j >= n` is a `for` skipping
  `k` only then; `"op": "=="` with an optional `"plus": 1` asks that `k` is `n` plus that, as the subscripts of three
  stores in a row are, `rules/frame_word_run_record_copy.json`, and library releases before it refuse a rule that has
  it), `group_lacks` (`{"group_lacks": {"group": "body", "word": "continue"}}`: the captured text never says
  the word; `"word": "{other}"` asks the same of the text another group captured, as `{"group": "mid", "word": "{p}"}` for
  "the lines between never mention that pointer", and library releases before it refuse a rule that has it) and `asm_matches`. (Library releases before `group_differs`, `never_written_through`, `never_read_after`, `group_compares` or `group_lacks` refuse a rule that
  has them.)
- `{"same_at_reads": {"local": "t", "value": "e"}}` holds when `e`, written out wherever the local `t` names is read,
  would give what the local held: nothing between the assignment and those reads sets what `e` reads or, where `e`
  reads memory, calls or stores. Use it beside `inline_reads`, so a value never moves past a call or a write that can
  change it. Library releases before it refuse a rule that has it.
- `{"float_product": {"group": "n", "of": ["a", "b"]}}` holds when the integer literal `n` captured (`0x400`, `256U`) is the
  single-precision product of the float literals `a` and `b` captured (`0.5f`, `2048.0f`): a store the compiler folded
  from `x * 2048.0f` can be written back as the conversion (`rules/folded_scale_conversion_stores.json`). (Library
  releases before this refuse a rule that has it.)
- `{same:name}` in the `pattern` and `text` of `prepend_unless_declared` is the text the rule's sites captured in their
  group `name` (the first edit's, escaped in `pattern`), so a helper's definition can name the table and member the sites
  rewrote; with `@SAME:name@` in later sites every site agrees with it
  (`rules/record_member_equals_inline_predicate.json`). No edit is made when no edit captured the name.
- `{"declared_as": {"group": "v", "type": "f32 \\[3\\]"}}` takes a site only when the name the group captured is declared
  with that type, in the function (its parameters too) or else in the file before it. `type` is a regular expression for
  all of the declaration with the name taken out: the base type, a space, then its stars and dimensions (`s32`, `u8 \\*`,
  `unsigned int \\*`, `u8 \\[\\]`); storage words such as `extern` and `const` are left out of it.
- A named group in the `type` of `declared_as` or `member_declared_as` can be written in `replace` and `declare` as
  `{type_of:name}`, so a fresh local gets the type of something the site captured: with
  `{"declared_as": {"group": "dst", "type": "(?P<cursor>\\w+ \\*+)"}}`,
  `"declare": "{type_of:cursor}__head = *{p};"` declares a local of `dst`'s own type
  (`rules/parameter_pointee_loaded_at_entry.json`). Put a space after a type that ends in a word:
  `{type_of:type} __first_{v};`. (Library releases before this refuse a rule that has it.)
- `{"body_before": {"has": "..."}}` or `{"body_before": {"lacks": "..."}}` looks for a multi-line regular expression in
  the function's body from its opening brace up to the site, and `body_through` in the body up to the site's end, the
  site included. `{group}` in it is the text the site captured, as in `asm_matches`. `lacks` does not look at what the
  rule's earlier sites took. `{"body_before": {"lacks": "\\breturn\\b"}}` is "nothing returns before here".
- A body site with `"nearest": "^[ \\t]*{v} = (?P<load>[^;=]+);"` reads the statement that gave a local its value: a
  multi-line regular expression whose last match before the site lends the site its named groups, for `replace`, the
  guards and the other keys (`{group}` in it is the text the site captured; its own group names must be new). The match
  counts only when every path to the site passed it: not in a block that has closed since, no label between, and nothing
  it captured assigned since. A site without such a match is left alone.
- `{"member_offset": {"record": "t", "member": "f", "from": "k", "offset": "x"}}` holds when the literal `x` captured is
  the literal `k` plus the place of member `f` in the record type `t` (a `typedef struct` of the file or its header):
  `*(f32 *)(o + 0xF0)` is the `x` of the record at `o + 0xC0`. With `"type": "g"` the type `g` captured must also be the
  member's own (`rules/biased_record_view_member_update.json` uses both keys).
- `{"offset_of_member": {"base": "g", "member": "arr", "element": "m", "as": "n", "stride_as": "s"}}` reaches into an
  array of records: `n` is where member `m` of element 0 of `g.arr` starts in `g`'s record, `s` one element's size, and
  `type` reads `m`'s declaration (`rules/table_member_row_view_by_outer_counter.json`). Library releases before it
  refuse a rule with `element`.
- `{"size_of": {"group": "sym", "as": "n"}}` lends the bytes of the record or scalar the variable the group names is,
  points at or is an array of, as the number `n` for `{=...}`: `-0x{=n:X}` in `asm_matches` asks that the target steps
  one record back (`rules/global_record_after_one_element.json`). False for a record it cannot size (no word member, a
  bit-field, a nested record). Library releases before it refuse a rule that has it.
- `{"member_declared_as": {"base": "p", "member": "m", "type": "u8 \\[[^\\]]*\\]"}}` is `declared_as` for a member: the
  record the local or global `p` is or points at declares `m` with that type. It is false when the record's definition is
  in neither the file nor its header. (Library releases before `nearest`, `member_offset` or `member_declared_as` refuse a
  rule that has them.)
  A bit-field reads `u8 : 1 at 0x28 bit 5 mask 0x20`: its unit's type, its width, then the byte that holds it, its lowest
  bit there and all its bits, counted from the low end as on every little-endian target (not for a big-endian one). The part
  from ` at` is missing when the members before it can't be placed or compilers differ about it, so a rule that needs only
  the width ends in `(?: at .*)?`. `"type": "u8 : 1 at (?P<byte>\\w+) bit \\d mask (?P<mask>\\w+)"` lends `{type_of:byte}` and
  `{type_of:mask}`, and a computed literal takes them too: `{=-1 - mask:x}` is the mask that clears the field
  (`rules/thumb_bit_field_set_value_first.json`). In a site on `helpers` the base is the helper's own parameter or local.
  (Library releases before this never match a bit-field.)
- `{"members_in_a_row": {"base": "p", "members": ["a", "b", "c"], "as": "el"}}` holds when the members the groups captured
  stand one right after another in the record `p` is or points at, with one scalar type, which `{type_of:el}` writes: reads
  of them in order are the elements a cursor steps over (`rules/named_members_in_order_stepped_cursor.json`). (Library
  releases before this refuse a rule that has it.)
- `{"called_unprototyped": "callee"}` holds when every `(*f)(..)` the file or header declares for the member the captured
  callee ends in says `()` or `(void)` and returns a scalar or a pointer, so a call through `void (*)()` passes the same
  arguments (`rules/table_entry_unread_calls_void.json`). (Library releases before this refuse a rule that has it.)
- `{"derives_from": {"group": "class", "base": "(?P<base>\\w+)"}}` is a C++ class or struct the file declares with a base: `base` must
  match the first base's name, and `{type_of:base}` writes it (`rules/derived_pointer_copy_from_base_local.json`). (Library
  releases before this refuse a rule that has it.)
- `{"asm_matches": "..."}` takes a site only when the target's assembly agrees with it: a multi-line regular expression
  on the target's code, one instruction a line with single spaces (`addiu $t6, $t6, %lo(D_80012340)`), where `{group}` is
  the text the site captured. `"^addiu (?P<r>\\$\\w+), \\$\\w+, %lo\\({sym}\\)\\naddiu \\$\\w+, (?P=r), {k}$"` asks for
  the captured symbol's address with the captured constant added separately. (Library releases before this guard refuse
  a rule that has it.) The code is the target's listing as `get_assembly` gives it, not the diff view: shift amounts in
  decimal (`sll $t6, $t3, 16`, where the diff shows `0x10`), offsets in hex, float registers by name (`$ft3`, `$fv0`).
  A guard written in the diff's spelling never takes a site. Checking a rule with the library's binary, pass the listing
  (`run rule:<id> FILE.c --function F --asm FILE.s`): without it an assembly guard takes no site either.
- What only the target knows can be written into the C: `{asm:name}` in `replace`, and in the `pattern` and `text` of
  `prepend_unless_declared`, is the text of the `(?P<name>...)` group of the site's `asm_matches` pattern. With
  `"unnamed_in_body": "name"` beside `asm_matches`, the first match of the target whose `name` the function never
  mentions is taken (`rules/inserted_volatile_read_lhu.json` in the library inserts a discarded volatile read of such a
  global). (Library releases before this refuse a rule that has either.) `{asm:name:f32}` writes a captured word as the
  float it is (`0x41800000` as `16.0f`), and the site is left alone when the word is an infinity or not a number.
- A body site with `"row_table": {"table": "t", "row": "k", "element": "c"}` (`element` optional: the type of a cast
  the read goes through) is one read of a flat table at `row * K`: the table's `extern T NAME[];` becomes `NAME[][K]`,
  only when every mention of the table is such a read at one stride and the shared header does not name it
  (`rules/flat_table_row_subscript.json`). Such a rule has no `children.each`.
- A site with `"drop_unused": ["t"]` folds away the local its group names: the declaration goes once nothing else
  mentions it.
- A body site with `"declare": "void *__addr_{p}_{k} = {p} + {k};"` adds that line, its `{group}`s filled from the match,
  at the head of the function's body after its leading declarations, for a fresh local the replacement names. One line,
  ending in `;`; the same text is declared once however many matches make it, and a child of one site carries only that
  site's line (`rules/repeated_offset_address_head_local.json` in the library). (Library releases before this refuse a
  rule that has it.)
- A later site can ask for what an earlier one captured: `@SAME:name@` in its `match` is that text, taken literally, and
  `{same:name}` in its `replace` writes it (a row pointer's table and stride named in the body and then in the extern's
  declaration, `rules/row_pointer_over_flat_table_as_rows.json`; the callee of one call and its prototype,
  `rules/float_pick_int_argument_call_in_arms.json`). The first edit that captured the name lends it, in the order of the
  sites; a site asking for a name no edit has captured makes none. Such a rule has no `children.each`. (Library releases
  before this refuse a rule that asks.)
- A site with `"companion": true` only edits beside another site: a rule whose companions alone matched makes no child
  (`void *arg0` in the signature becoming `u8 *arg0` because a body site steps it).
- A site with `"present": true` only has to be there: its `replace` may be the text it matched, it lends its groups to
  later `@SAME:name@`s, and alone it makes no child. With `"required": true` it is a condition on another part of the file
  (a parameter of the retyped record's type in the signature, `rules/thumb_record_trailing_one_array_widened.json`). Such a
  rule has no `children.each`. (Library releases before this refuse a rule that has one.)
- The guard `{"helper_like": {"group": "f", "definition": "..."}}` takes a site only when the function the group names (a
  call's callee) is a `static` or `inline` one of the file whose parameter list and body read like `definition`: a
  regular expression for all of it, on one line with single spaces and no comments
  (`\\(u16 \\*\\*(?P<s>\\w+)\\) \\{ return \\*(?P=s); \\}`). So a site can write a helper's body out at its call, or treat
  the call as what the helper does (`rules/thumb_resolve_helper_opened_in_result.json`). A helper whose body has a
  string or character literal matches nothing, and `{type_of:name}` writes a named group of the pattern.
- The guard `{"helper_parameter": {"group": "n", "type": "s32|int"}}`, for a site `"in": "helpers"`, takes it only when
  the group names a by-value parameter of that type of the helper the site stands in, which the helper's body names
  nowhere outside the site: the site may then compute into it (`rules/helper_shifted_parameter_in_place.json`). The
  site's pattern captures the rest of the body and checks it with `group_lacks`. (Library releases before this guard
  refuse a rule that has it.)
- The guard `{"only_holds": {"group": "f", "values": [0, 1]}}` takes a site only when the local the group names can never
  hold anything but those literals, so a test such as `if (f > 1)` is proven never true
  (`rules/flag_guarded_constant_second_set.json`). The local is declared once in the body with an integer type, set in its
  declaration or unconditionally before anything else mentions it, and only ever set to a listed literal or to a whole
  call of a `static` or `inline` function the file defines once, whose every `return` is a listed literal or a local that
  only holds them. Its other mentions may only be comparisons, `!`, `&&`, `||`, a whole `if` or `while` test, or `return`.
  Anything it can't prove is refused: a returned comparison (`return a != 0;`), a macro, `f++`, `&f`, `f` passed to a call.
  (Library releases before this guard refuse a rule that has it.)
- A body site with `"inline_reads": {"local": "t", "value": "e"}` takes the statement `t = e;` apart: every later read of
  `t` becomes `e`, only when `t` is set once and no name in `e` changes before the last read. That looks at names, not
  memory, so when `e` is a member (`p->flags`) add `"steady": true`: the site is then left alone when anything up to the
  last read (in a loop, up to the end of the block) could change the member, which is any call except to a macro of the
  file that itself calls and stores nothing, a store through `*q` or `q[i]`, or a store to any member of that
  name (`rules/thumb_cached_member_mask_tests_reread.json`). (Library releases before `helper_like` or `steady`, both
  new in 0.6.1177, refuse a rule that has them.)
- A body site with `"spare_local": {"as": "n", "type": "s32|u32|int"}` is lent a local the function already has and no
  longer needs there, as the group `n` for `replace` and the guards: `"replace": "{lead}{n} = {load};\n{lead}{f}({a}{n});"`
  stages a call's argument in it. `type` is `declared_as`'s spelling. The local is declared at the head of the function, the
  site never mentions it, nothing reads it afterwards before it is set again (`never_read_after`), its address is never
  taken, and one the function already uses is preferred. A site with no such local is left alone. Use it where a new
  local (`declare`) would add a stack home the target has not (`rules/ido_global_load_argument_spare_local.json`).
  In a loop, a local that no loop around the site mentions before it is lent too.
  `"like": "t"` in place of `"type"` asks for a local declared as the one group `t` names, whatever its type: a record
  pointer's type is not one a rule can spell (`rules/pointer_member_loaded_through_spare_local.json`). (Library releases
  before this refuse a rule that has it.)
- A body site with `"unset_local": {"as": "x", "type": "f32|float"}` is lent, as `spare_local` lends one, the first local
  of that type that the function reads and nothing in it sets, steps or takes the address of: a draft's name for a word it
  could not follow. With `"substitute": [{"region": "body", "match": "(?<![\\w.>]){x}\\b", "replace": "{k}"}]` and
  `"drop_unused": ["x"]` a rule says which local the read was (`rules/uninitialized_float_from_other_arm.json`). (Library
  releases before this refuse a rule that has it.)
- The guard `{"inside_loop": true}` takes a body site only in the braces of a `for`, `while` or `do`, and
  `{"inside_loop": false}` only outside every one. (Library releases before 0.6.1215 refuse `false`.)
- A site with `"substitute": [{"group": "body", "match": "(?<![\\w.>&]){g}\\b", "replace": "{g}_value"}]` rewrites every
  match of a pattern in the text a group captured, as `replace` writes that group: a name renamed at each of its uses
  inside a loop's `@BODY@`, however many and however deep. `{group}` in the entry's `match` is the site's text, taken
  literally; in its `replace`, `{name}` is a group of the entry's own `match` or else one of the site's, and
  `{=expression}` works on both (`{=o + d:x}`: each use's own offset plus a distance the site captured). With
  `"region"` in place of `"group"` the matches are in the body around the site and go into the same child: `"after"`
  (from the site to the end of the function), `"block"` (to the end of the block the site stands in), `"before"` or
  `"body"` (all of it but the site). So a site that removes `q = p + 0x24;` can write every later `M2C_FIELD(q, T, k)`
  as `M2C_FIELD(p, T, k + 0x24)`; add `"must_vanish": ["q"]` so there is no child while some other use of `q` is left.
  At most 4 entries; an entry that matches nothing leaves the site alone unless it has `"optional": true`; its groups
  need names the site's `match` has not; a match that covers a string no group of it carries makes no edit. The
  library only proposes: a rule need not prove that the renamed uses see the same value, the compiler and the judge
  decide. An entry's `match` may name a number too, `{=expression}` on the site's groups and what its guards lent:
  `{a}\\[{=(hex(o) - hex(b)) / 4 + 1}\\]` is one element of an array, not every one
  (`rules/passed_float_slot_inside_word_array.json`). (Library releases before this accept such a `match` and never
  find it.)
- A site with `"literals": true` reads string and character literals as they are written (comments stay blanked), so
  its pattern can match inside one and `replace` may leave part of it out: `"A\0B"` cut at its first `\0`.
- A site with `"declare_above": "extern u8 D_{=hex(a) + k:08X}[];"` puts that line before the function, filled as
  `declare` is, once for each text and never when the file or its header already has it: the `extern` of a name the
  replacement made. `{=expression:X}` writes bare upper-case hexadecimal digits and `{=expression:08X}` pads them with
  zeros to that width, as a symbol's name writes its address (`D_{=hex(a) + k:08X}` is the symbol `k` bytes after
  `D_<a>`). It may also be a whole `static inline` function on one line, for a helper that names what the site captured:
  `static inline {type_of:t} *{g}_at(void) { return &{g}; }` (`rules/global_member_after_call_inline_accessor.json`;
  library releases before this refuse it). `declare` takes `{=...}` and `{asm:name}` too. (Library releases before 0.6.1215 refuse a rule with
  `substitute`, `literals` or `declare_above`, and write the two hexadecimal forms into the C as they stand.)
- A site with `"must_vanish": ["t"]` names locals the rule takes apart: there is no child while the function still uses
  one of them, outside its declaration, after every edit. A rule with a `companion` or a `must_vanish` site has no
  `children.each`. (Library releases before `declared_as`, `body_before`, `body_through`, `companion`,
  `must_vanish` or a ninth and tenth site refuse a rule that has them; those before the parameter tokens never match
  one, and those before `{asm:name:f32}` write it into the C as it stands.)
- `children.all` is one child with every site rewritten; `children.each` adds one child per site. With
  `"require_all_sites": true` there is no child unless every site made an edit, so half a rewrite is never offered.
  (Library releases before these keys, tokens or kinds refuse a rule that has them.)
- `"children": {"cross": {"family": "f", "max": 16}}` is one child for each choice of one edit of every site (at most 24),
  for halves that are each worse alone when one of them can stand at many places: an empty block at any point of a loop,
  with one of two equal literals written unsigned (`rules/ido_loop_block_split_unshared_constant.json`). The first
  site's edits are the outer loop. It needs two sites or more, and no `@SAME:`, `{same:}`, `row_table` or `must_vanish`.
  (Library releases before `spare_local`, `inside_loop` or `children.cross` refuse a rule that has them.)
- Escape every backslash in the JSON string (`\\s`, `\\t`, `\\(`). A pattern that repeats a repeated group, like `(a+)+`,
  is refused, and so is one over 2,000 characters.

A child never takes from a call an argument the target may pass it: the engine reads the listing's argument registers
and outgoing stack words and drops such a child, so a rule that only removes arguments may make none. (Library releases
before this run such a child.)

The tool tries the rule on `function`'s current C and saves it only when it makes at least one child there; its answer
shows what each child changes. Then try a child with `compile_variants`. A rule that only proposes the right C on one
function is still worth saving if the shape is a compiler idiom; one that mentions a single variable name is not.
A rewrite that needs to walk blocks, follow values along paths or read liveness can't be written as a rule: report
it with `report_repair`. Renaming or rewriting every use of a name is not such a rewrite: that is `substitute`.
