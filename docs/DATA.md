# Evidence bundle contract

Use the exact headers in `data/templates/` and UTF-8 CSV. Fields may be quoted. Empty optional cells mean unknown. Separate list elements with a pipe. Dates follow YYYY-MM-DD; timestamps require UTC or an explicit offset. Copy the templates, use one canonical ID per original film, and run `PYTHONPATH=backend python scripts/import_data.py <directory>` against a migrated database. Required files are movies, snapshots and collections; either may contain only headers. Comments and engagement are optional. The complete bundle commits atomically, identical rows are idempotent, and conflicting evidence at the same identity and date causes rollback. The error includes file and line number.

| Relation | Grain and constraints |
|---|---|
| movie | Stable canonical ID, normalized title key, original language code and original India theatrical date. Alias and dubbed-release reconciliation is a curator responsibility. A normalized title, original language and release date also form a unique key. |
| snapshot | One full metadata version per film and availability day. Includes budget (nominal INR crore), runtime (minutes), genres, cast, studio, director, plot, scale, screen count, franchise, holiday and competition. A snapshot must support its identity, original language and then-announced India release date. Exclude postponed films from training if that date was unknown at the simulated cutoff. |
| snapshot_item | Ordered cast, genre and release-language memberships for a specific snapshot. |
| collection | One report per film, target and reporting date. Later reports can revise an estimate. Accepted targets specify India/net or worldwide/gross; all require INR, crore and all_languages. Never sum dubbed collections on top of a pan-India total. |
| audience_comment | Source comment ID, official trailer ID for trailer reactions, text version, optional language, publication and text availability instants. Changed text needs new evidence with a new version identity. |
| sentiment_score | Pinned model, class and positive-minus-negative probability attached to the comment row. Never accept model outputs as audience labels in evaluation. |
| engagement | Observed views and optional likes for a film/trailer/day. Observations require an eligible trailer publication date; latest evidence wins. |
| dataset | Locks the active database to verified or demo evidence. Unverified imports stay outside research and serving. |

Every observation carries a source URL, retrieval timestamp and status. Supply publication or archive evidence for its availability date. A later retrieval of an unchanged historical revision is permissible. Today's trailer counts, new ratings and revised budgets cannot be backdated. Use the reporting date of a dated final total, not an estimated closing date. Reject gross/territory ambiguity, multi-market double counts, unknown units and conflicting source scope. Authoritative source corrections should add dated evidence, preserving prior as-of views. Do not submit arbitrary cutoffs inferred from a film release.

Cutoffs for day-level forecasts end at local India day end. Enter only metadata known at that point. Missing features have indicators; the model treats unavailable scores separately from neutral sentiment. All revenue is nominal. No inflation adjustment is applied in this pilot. The final frozen experiment includes the actual software versions, dataset digest and model configuration.

Source acquisition uses permissioned APIs, licensed inputs or individually curated facts. External services may require attribution, retention controls, consent or rechecking terms for your deployment. No bulk scraper or review redistribution is included.
