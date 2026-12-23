---
name: read-only-contract-check
description: Find out how an external API, database or vendor service really behaves, with read-only calls, before writing code on it or trusting its data. Use for a new integration, doubtful or missing documentation, filters or pagination you cannot trust, empty or odd results, and data extractions for a report. Do NOT use for calls that write (guarded-production-write), or for internal code its own tests cover.
license: Apache-2.0
---

# Read-Only Contract Check

Documentation says what a service should do. Ask the service, change nothing, and keep what is proven apart from what is assumed.

Token budget: this file only. Fill `templates/contract-facts.md` as you go.

## Before the first call

1. **Write the questions** the code or the report depends on: field names and meaning, filters, pagination, limits, time zone, errors, permissions. Skip the ones nothing depends on. Check whether another endpoint or report already answers the whole question.
2. **Make writing impossible, not just unintended:** a read-only account or token scope, or a read-only transaction opened before the first query. If only a full-access credential exists, say so, and make every call through a small client that accepts only listed read routes and logs them.
3. **Judge a call by its effect, not by its verb.** Some GETs mark as read, confirm or start a job; some POSTs only search. Read its description first; if the effect is unclear, do not call it.
4. **Keep data in.** Print counts, field names and types, not customer values or credentials. Raw responses go in a folder Git ignores (one holding its own `.gitignore` with `*` leaves the project untouched); delete them when the facts are written.

## Ask

5. **Fix a known case:** a record or total confirmed by a person or another system. A total from the same service is weaker: use it, and say so. Start with one record; the total comes back right only after steps 6-10. Until a known case comes back right, an empty result proves nothing.
6. **Try to catch each filter ignoring you:** the same call without it, with it, with a value that must return nothing, and with an invented parameter name. Compare ids and values, not only counts: a page cap makes different results look equal. Same rows every time: the filter does not work.
7. **Find the real page limit:** ask for more than the documented maximum and count what arrives. Follow the pages to the end, then check for duplicates, gaps and a total that matches. A round number of rows is suspicious.
8. **Test each boundary** of the final result with one record inside and one just outside: first and last instant of the period, customer, status. For an undeclared time zone, recompute a known total with several offsets, and report every offset that fits.
9. **Tell "none" from "not readable".** Compare an unknown id, one without permission and one that exists. A list can leave out what you may not read and still answer 200: compare it with the register of customers, an official total and the gaps in the ids. A public status page can be green while the data answers 401.
10. **Amounts and hours:** find out whether a value belongs to the row or to the document it repeats, then reconcile one total with an official figure.
11. **Go slowly:** few calls, one at a time. On 429 or 503 wait the whole `Retry-After`, without shortening it; if it repeats, stop and resume later.

## Hand over

12. Give each fact a grade: **verified** (seen in a response, with the call), **inferred** (from what), **not verified** (what is missing). Where documentation and service differ, write both. Keep the filled template where the project keeps its documentation, if the user wants it there; otherwise next to the raw responses, and say where.
13. When code will follow, build test fixtures from a real response, keeping its structure and odd cases, and replace names, contacts, ids and free text. An invented fixture tests your assumption, not the service.
14. Say how the code must defend itself: filter again locally, read pages until an empty one when the service announces no next page, treat a read error as an error and never as an empty list.

## When it goes wrong

- *Sources disagree:* the service decides. If the doubt remains, take it to whoever owns the service.
- *Field name uncertain:* list the keys of one real record instead of guessing.
- *Database search finds nothing:* check how it treats empty strings, NULL, padding and letter case.
- *Something was written by mistake:* stop, tell the user what and where, do not repair it on your own.

Example: "can we use the vendor's `status=closed` filter for the export?" → 500 orders with it, 500 without it, 500 with `status=nonsense` → filter ignored although documented, and 500 is the page cap → the code filters locally over all 4 pages; 1,812 orders, as in the vendor's console.

Quality gate: quote (1) how writing was excluded, (2) the known case with expected and actual result, (3) for each fact the code relies on, its grade and call. A fact without a call is an assumption: list it as such.
