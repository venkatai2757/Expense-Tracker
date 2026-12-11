# Spec Validation Report — Steps 01 to 09

- **Date:** 2026-12-11
- **Scope:** `.claude/specs/01-database-setup.md` to `09-delete-expense.md` (9 specs)
- **Checked against:** the section list, format rules and Definition of Done requested for each step

## Summary

- **Structure:** all 9 specs pass. Headings are in the required order, numbering is correct (Spec 01 numbered, Specs 02–09 unnumbered), tables and checkbox lists are used where required, and no spec contains a code block.
- **Content:** 4 blocking issues, 4 important issues, 6 minor issues. The blocking issues would stop implementation or make tests impossible to write as specified.

## Structural checks

| Spec | Sections | Format rules | Result |
|---|---|---|---|
| 01 Database setup | 14, numbered, in order | Schema tables, checkbox DoD | Pass |
| 02 Registration | 10, in order | Bullets only, no tables, checkbox DoD | Pass |
| 03 Login / logout | 10, in order | Bullets, checkbox DoD | Pass |
| 04 Profile UI | 10, in order | Numbered list for the 4 template sections, checkbox DoD | Pass |
| 05 Backend routes | 11, in order | Unit-test table (Function / Input / Expected output), checkbox DoD | Pass |
| 06 Date filter | 10, in order | Bullets, checkbox DoD | Pass |
| 07 Add expense | 11, in order | Unit-test table, checkbox DoD | Pass |
| 08 Edit expense | 11, in order | Unit-test table, checkbox DoD | Pass |
| 09 Delete expense | 11, in order | Unit-test table, checkbox DoD | Pass |

**Consistency checks that pass:** the `expenses` and `users` column names match across Specs 01, 05, 07, 08 and 09; the 7-category list is identical in Specs 01, 07 and 08; amounts use ₹ throughout; the `url_for` rule holds everywhere except the Spec 09 placeholder (B1).

## Blocking issues (fix before implementation)

**B1. Spec 09: unresolved template placeholder.** The Templates section gives the form action as `url_for(<delete endpoint>, id=tx.id)`. The endpoint name is never chosen, so the template cannot be written as specified.

**B2. Spec 09: name clash between view and helper.** The Step 09 view function is `delete_expense`, and the query helper it calls is also `delete_expense`. Files to change offers two fixes (import under an alias, or rename the view) and does not pick one. The chosen name also feeds into B1.

**B3. Spec 09: CSS variable does not exist.** The spec says to use `--color-danger`. `static/css/style.css` (line 17) defines `--danger: #c0392b`. The spec also says to define the variable "if it does not exist yet", which would create a duplicate. It should use the existing `--danger`.

**B4. Test isolation has no mechanism.** Spec 01 fixes the database to `spendly.db` in the project root, with no way to change it. Specs 05, 07, 08 and 09 each require tests to use a temporary database, but none says how. A config value, an environment variable, or a path argument to `get_db()` is needed. No spec creates `tests/conftest.py` either.

## Important issues

**I1. Seed totals are not defined in Spec 01.** Spec 05's tests and Definition of Done require total ₹346.24, 8 transactions, top category Bills, and all 7 categories. Spec 01 only says "8 sample expenses covering all 7 categories". Exact amounts, dates and categories must be added to Spec 01, or the Spec 05 tests cannot pass.

**I2. Conflicting stylesheet for profile styles.** Spec 04 puts the profile styles in `static/css/style.css`. Spec 06 puts the filter styles in `static/css/profile.css`. The repo currently contains only `style.css`, and your project structure lists `profile.css`. Pick one file and update both specs.

**I3. Navbar username only partly meets the requirement.** The Step 04 Definition of Done requires the navbar to show "username + logout link" when logged in. Spec 04 shows the name only when a view passes `user`, which means the profile page only. Other pages show a generic "Profile" label. Decide whether to look up the name on every request (for example through a context processor) or accept the limitation, and record the decision in Spec 04.

**I4. Password length is not enforced.** `templates/register.html` (line 36) says "Min. 8 characters", but Spec 02's validation checks only that fields are non-empty and that the passwords match. Either add an 8-character minimum to Spec 02, or change the placeholder.

## Minor issues

**M1. No CSRF protection.** The login, register, add, edit and delete routes all accept POST without a token, and no spec mentions CSRF. This is acceptable for a learning project, but it should be recorded as a known gap, or a token mechanism should be specified.

**M2. Code-like snippets in specs.** The "No code" rule is broken in places. Spec 09 includes a full `@app.route(...)` decorator line. Specs 01, 07, 08 and 09 include statement-level fragments such as `DELETE FROM expenses ...`, `datetime.strptime` and `PRAGMA foreign_keys = ON`. Backtick-quoted names are fine; full statements are not. Strip them or accept the exception.

**M3. Spec 06 flash block is conditional.** It says to add a flash block "if the page does not already have one", which leaves the implementer to decide. State whether `profile.html` currently has one.

**M4. Shared validation helper introduced late.** Spec 07 says to keep the category list in one place, but it does not create the shared validation helper that Spec 08 later moves code into. Spec 07 should define that helper so Step 07 leaves the code in its final shape.

**M5. Stale template variables in Spec 04.** Spec 04 names the breakdown fields `total` and `percent`. Spec 05 renames them to `amount` and `pct`. Spec 04 is still marked complete, so add a note pointing to Spec 05.

**M6. Subagent process inside Spec 05.** The Overview describes how to staff the work ("three parallel subagents"). A spec should describe what must be built, not how to split the work. Move this to a planning note.

## Recommended order of fixes

1. **Blocking (B1–B4):** choose the delete endpoint and helper names, use `--danger`, and specify the test database mechanism plus a `conftest.py`.
2. **Important (I1–I2):** add exact seed data to Spec 01, and choose one profile stylesheet.
3. **Decisions (I3–I4, M1–M2):** choose how the navbar gets the username, whether to enforce an 8-character password minimum, whether to add CSRF protection, and whether to strip code snippets from the specs.
4. **Tidy-up (M3–M6):** update the affected specs.

No specs were modified in producing this report.
