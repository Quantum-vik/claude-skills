---
name: lean-tests
description: Write tests by extending the suite's existing tests instead of adding new ones, and trim a bloated suite. Use when a code change needs tests, when asked to write or add tests or test cases, or to reduce, consolidate or de-duplicate tests.
---

# Lean tests

A suite earns its lines one **behaviour** at a time, not one function or one input at a time. Every new behaviour
first looks for its **neighbour**: the existing test that already drives the same code path. The new case becomes one
more row in the neighbour's table, one more assertion, or one more fixture variant. A new test function is the last
resort, and a new test file rarer still.

## Adding tests for a change

1. **List the behaviours.** Each is one line: input or situation → observable outcome at a public seam (an endpoint,
   a public function, a task, a CLI command). A private helper is reached through the seam that calls it. Done when
   every changed branch of the code maps to a line, and no two lines describe the same branch.
2. **Find each behaviour's neighbour.** Search the tests for the names the change touches (function, class, endpoint
   path, task name, error class) and open the test file beside the changed module. Read the neighbour's setup and
   its table. Done when each behaviour has a named neighbour (`file::test`) or "none" after searching by name, by
   module and by route.
3. **Extend, in this order**, taking the first that fits:
   1. a row in the neighbour's parametrize table (`pytest.mark.parametrize`, `test.each`, table-driven `cases`);
   2. turn a neighbour with one fixed input into a table, then add the row;
   3. an assertion in a neighbour that already reaches the state;
   4. an argument or variant on the neighbour's fixture or builder helper.

   Write a new test function only for a behaviour no test reaches, beside its closest neighbour in the same file. A
   new file only when no file covers the module.
4. **Run only the touched test files.** Done when they pass and the diff's test lines are mostly rows and assertions,
   with one new function per behaviour that had no neighbour.

## What gets no test of its own

- A second value through the same branch: that is a row.
- A private helper already exercised through its public seam.
- Constants, field defaults, plain attribute copies, a serializer restating its model.
- Library behaviour: the ORM, the validation library, the HTTP client, the tokenizer, the framework's routing.
- Log lines, docstrings, and exact message wording that no client depends on.

These always get a test or a row: permission and ownership checks, tenant isolation, deletion and anything that can
lose data, injection boundaries, limits and budgets at their edges, and error responses a client sees.

## Trimming an existing suite

1. **Group** the tests by the code path they drive: the same seam and the same branch.
2. **Within a group:** merge the tests into one table; drop a test whose assertions a sibling already makes; lift
   repeated setup into one fixture or builder (module top, or the shared `conftest` / helper the suite already has).
3. **Account for every removal.** List each removed or merged test with the test that now covers its behaviour.
   Done when every removed test has a covering test on that list and the touched files pass, twice when the suite has
   timing or randomness.
4. Change test code only. Leave production code, and tests outside the requested scope, as they are.

## Shape

- Name the test after the behaviour: `test_upload_by_another_user_is_refused`.
- Readable row ids: `pytest.param(..., id="over-150-pages")`.
- One-line docstrings; a comment only for a reason the code can't show.
- A helper earns its place at its second use.
