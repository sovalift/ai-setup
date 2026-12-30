
# Style in code

Rules for names, functions and comments in every code file. Code is read by a
human who was not in the session that wrote it; a shape the author has to
explain is wrong. `style.md` holds what goes for replies too.

## Rules

- Name a thing for what it holds or does, in full plain words: `open_files`,
  `last_backup`, `retry_delay`. No clever stand-ins, no abbreviations.
- A comment may be clipped, a name may not: names stay in full words.
- A domain thing has one name in code, DB and copy alike, the glossary's if
  the repo has one, never by how one place sees it: `isArchived`, not `isHidden`.
- One job per function, a second function for a second job. Early return over
  nested `if`. Past three branches, split the function.
- A function earns its name: one wrapping a single expression is inlined, its
  why a comment there.
- A named intermediate over a nested ternary, or over a
  `flatMap`/`filter`/`map` chain that needs reading twice.
- A comment says why, what the code cannot. Aim for one line; past two, the
  thought belongs in a name, or the code is wrong.
- A name, enum member or field its own words explain gets no comment; never
  a comment restating the line.
- No top-of-file docstrings. A docstring only where the why is not in the
  signature, none on a function whose name already says it.
- Clip a comment: drop articles and filler, keep the terms exact.
  "Server clock runs ahead. Compare in UTC."
- Tests keep the `Arrange` / `Act` / `Assert` comments of a repo that has them.
- Change a shape outright: no shim, redirect or stale-key handling for old
  data, unless something outside the repo or already deployed depends on it.

## Examples

Names:

```python
# bad
cfg = read_settings(path)
flag = age > limit
def proc(folder): ...
for x in files: ...
# good
settings = read_settings(path)
is_expired = age > limit
def archive_old_logs(folder): ...
for log_file in files: ...
```

Branches:

```ts
// bad
const level = size === 0 ? "empty" : size < limit ? "ok" : strict ? "error" : "warning"
// good
if (size === 0) return "empty"
if (size < limit) return "ok"
return strict ? "error" : "warning"
```
