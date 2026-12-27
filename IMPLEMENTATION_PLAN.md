# CinePredict AI implementation plan

## Acceptance and sequence

1. **Foundation.** Establish one versioned SQL schema for PostgreSQL and local SQLite, transactional CSV imports, stable film identities, immutable dated evidence, verified/demo isolation, and input contracts. Exercise duplicate, measurement and date errors.
2. **Baseline.** Build a shared language-aware feature pipeline. Simulate forecasts seven days before release. Fit and verify chronological baselines before developing the dashboard.
3. **Advanced models.** Compare regularized linear, forest and CatBoost regressors using earlier reported labels. Persist the selected pipeline and versioned evaluation. Forecast requests only load saved artifacts.
4. **Comparables.** Rank eligible films with normalized, availability-aware structured and plot similarities. Show component contributions and the original nominal India-net label. Include similarity aggregates in ablations.
5. **Audience research.** Filter dated comments and engagement; gate model inference by language and local model availability. Score comments offline for repeatable training. Evaluate against independently labeled film-domain text when supplied.
6. **Interface.** Build shared accessible components, separate Hindi/regional workflows and manual input, dated metadata search, forecast results and diagnostics.
7. **Interpretation.** Publish held-out errors, segment counts, calibration coverage, available explanations, missing fields, data provenance and model scope. Distinguish illustrative runs throughout.
8. **Release.** Exercise migrations, malformed imports, repeat imports, artifact loading, cutoff boundaries, experiment selection, API integration and frontend build. Document commands, unavailable infrastructure and research limitations.

## Layout

    backend/cine/           SQL models, schemas, imports, features, NLP, experiments, inference, API
    migrations/versions/    versioned database migrations
    scripts/                import, fixture generation, training and evaluation entry points
    data/templates/         CSV headers and units
    data/curated/           source-reviewed records where available
    tests/                  isolated data, temporal, inference and integration checks
    frontend/               Next.js App Router, TypeScript, Tailwind, Recharts
    docs/                   data dictionary, model card, API and NLP methodology
    var/                    ignored local databases, experiments and trusted model artifacts

## Contracts and research risks

The primary estimand is lifetime India net, summed across release languages exactly once, in nominal INR crore. Each separately modeled secondary outcome has its own definition, calibration and experiment. One canonical film ID owns all language versions. Historical features accept a metadata snapshot, a prediction cutoff and eligible older evidence. The output is a flat feature record, ranked neighbors and an audience summary. A forecast includes the target, unit, cutoff, artifact version, training mode, prediction, calibration interval where supported, comparables, evaluation and limitations.

Availability belongs to individual evidence records. Later reports, metadata overwrites, edited comments, undated engagement and final target ratings can leak the answer. Freeze snapshots and labels, reject incompatible dimensions, and purge labels at split boundaries. Treat today's metadata as known today unless a dated historical source establishes earlier availability. Real model training needs separately sourced prerelease metadata and comparable final collections. Underrepresentation of regional markets and low earners, source disagreements, inflation, postponements, release scale, language misclassification and correlated franchise releases all affect generalization. Report sample sizes and missingness. Evaluate NLP and similarity additions using identical time folds. A generated fixture is reserved for software verification and an explicitly labeled demo.
