# Local HTTP API

Start the API as in the README. Visit /docs for interactive validation and /openapi.json for the machine-readable schema.

| Method | Path | Use |
|---|---|---|
| GET | /api/health | Database readiness, active data mode, model availability |
| GET | /api/overview | Distinct film counts, original markets, yearly nominal medians, recent historical releases |
| GET | /api/languages | Supported ISO language codes |
| GET | /api/movies/search?q=film&language=hi&cutoff=2026-01-08 | Local dated lookup. external=true enables today's TMDB lookup with credentials |
| GET | /api/movies/{id}?cutoff=2026-01-08 | As-of snapshot or current TMDB details |
| GET | /api/movies/{id}/similar?cutoff=YYYY-MM-DD | Prerelease top historical neighbors |
| POST | /api/predict | Manual or selected movie metadata, ISO prediction date, optional official trailer URL |
| POST | /api/sentiment/analyze | Cutoff timestamp, list of text/publication/availability/language records and optional release date |
| GET | /api/models/metrics | Selected lifetime model, folds, ablations, sample counts, calibration, test metrics and slices |
| GET | /api/data/sources | Local provenance URLs and external service configuration status |

Example manual prediction input (hypothetical film):

```json
{"title":"Research example","original_language":"hi","release_date":"2027-02-12","prediction_date":"2026-12-09","budget":40,"genres":["Drama"]}
```

Predictions identify the target, nominal interval level, model version, source mode, model family, features, neighbors, data limitations and optional secondary models. Similarity is a ranking score. No fitting occurs on the request path. Missing models return HTTP 503, invalid inputs return 422 and absent snapshots return 404. Current provider failures leave manual entry available.
