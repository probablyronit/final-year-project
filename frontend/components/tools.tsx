"use client";
import { useState, useEffect, FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Search, Activity, SlidersHorizontal } from "lucide-react";
import { Head, Panel } from "./Workspace";
import {
  api,
  Movie,
  Result,
  Neighbor,
  Metrics,
  Sent,
  languages,
  money,
  num,
  day,
} from "./data";
type Fields = Record<string, string>;
const fields = [
  ["title", "Film title"],
  ["release_date", "India theatrical release", "date"],
  ["budget", "Production budget (₹ crore)", "number"],
  ["director", "Director"],
  ["cast", "Lead actors (separate with |)"],
  ["genres", "Genres (separate with |)"],
  ["studio", "Production house"],
  ["runtime", "Runtime (minutes)", "number"],
  ["competition", "Competing releases", "number"],
  ["screens", "Planned screens", "number"],
  ["release_languages", "Release language codes (separate with |)"],
  ["trailer_url", "Official YouTube trailer", "url"],
];
function errorOf(e: unknown) {
  return e instanceof Error ? e.message : "Request failed";
}
function useStored() {
  const [r, R] = useState<Result | null>(null);
  useEffect(() => {
    try {
      const s = sessionStorage.getItem("cine-result");
      if (s) R(JSON.parse(s));
    } catch {}
  }, []);
  return r;
}
export function ForecastForm({ regional }: { regional: boolean }) {
  const router = useRouter(),
    [f, F] = useState<Fields>({
      original_language: regional ? "te" : "hi",
      prediction_date: day(),
    }),
    [q, Q] = useState(""),
    [hits, H] = useState<Movie[]>([]),
    [msg, M] = useState(""),
    [busy, B] = useState(false),
    [external, X] = useState(false);
  const set = (k: string, v: string) => F((old) => ({ ...old, [k]: v }));
  async function lookup() {
    B(true);
    try {
      const h = await api<Movie[]>(
        "movies/search?" +
          new URLSearchParams({
            q,
            language: f.original_language,
            cutoff: f.prediction_date,
            external: String(external),
          }),
      );
      H(h);
      M(h.length ? "" : "No matching records. Enter the film details below.");
    } catch (e) {
      M(errorOf(e));
    } finally {
      B(false);
    }
  }
  async function choose(m: Movie) {
    try {
      const r = await api<Record<string, unknown>>(
        "movies/" +
          encodeURIComponent(m.movie_id) +
          "?cutoff=" +
          f.prediction_date,
      );
      F({
        original_language: f.original_language,
        prediction_date: f.prediction_date,
        ...Object.fromEntries(
          Object.entries(r)
            .filter(([, v]) => v != null)
            .map(([k, v]) => [k, Array.isArray(v) ? v.join("|") : String(v)]),
        ),
      });
      H([]);
      M("");
    } catch (e) {
      M(errorOf(e));
    }
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    B(true);
    M("");
    try {
      const payload = Object.fromEntries(
        Object.entries(f).filter(([k, v]) => k !== "available_on" && v !== ""),
      );
      const r = await api<Result>("predict", payload);
      sessionStorage.setItem("cine-result", JSON.stringify(r));
      router.push("/results");
    } catch (e) {
      M(errorOf(e));
    } finally {
      B(false);
    }
  }
  return (
    <>
      <Head
        title={regional ? "Regional cinema forecast" : "Hindi cinema forecast"}
        sub="Estimate lifetime India net collections using information available on your prediction date."
      />
      <Panel title="Find a film">
        <div className="row">
          <input
            aria-label="Search film title"
            placeholder="Search movie titles…"
            value={q}
            onChange={(e) => Q(e.target.value)}
          />
          <button onClick={lookup} disabled={busy}>
            <Search size={16} /> Search
          </button>
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={external}
            onChange={(e) => X(e.target.checked)}
          />{" "}
          Include live TMDB lookup (requires credentials)
        </label>
        {hits.map((h) => (
          <button className="hit" key={h.movie_id} onClick={() => choose(h)}>
            {h.title} · {h.release_date || "Date unknown"}
          </button>
        ))}
      </Panel>
      <Panel title="Forecast inputs">
        <form onSubmit={submit}>
          <div className="formgrid">
            <label>
              Original language
              <select
                value={f.original_language}
                onChange={(e) => {
                  F({
                    original_language: e.target.value,
                    prediction_date: f.prediction_date,
                  });
                  H([]);
                }}
              >
                {Object.entries(languages)
                  .filter(([k]) => (regional ? k !== "hi" : k === "hi"))
                  .map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Prediction date
              <input
                required
                type="date"
                max={day()}
                value={f.prediction_date}
                onChange={(e) => {
                  F({
                    original_language: f.original_language,
                    prediction_date: e.target.value,
                  });
                  H([]);
                }}
              />
            </label>
            {fields.map(([k, label, type]) => (
              <label key={k}>
                {label}
                <input
                  type={type || "text"}
                  min={type === "number" ? 0 : undefined}
                  step={k === "budget" ? ".01" : undefined}
                  required={["title", "release_date"].includes(k)}
                  value={f[k] || ""}
                  onChange={(e) => set(k, e.target.value)}
                />
              </label>
            ))}
            {[
              ["scale", "Production scale", ["small", "medium", "large"]],
              ["franchise", "Franchise film", ["true", "false"]],
              ["holiday", "Holiday release", ["true", "false"]],
            ].map((entry) => {
              const [k, label, opts] = entry as [string, string, string[]];
              return (
                <label key={k}>
                  {label}
                  <select
                    value={f[k] || ""}
                    onChange={(e) => set(k, e.target.value)}
                  >
                    <option value="">Unknown</option>
                    {opts.map((v) => (
                      <option key={v} value={v}>
                        {v === "true" ? "Yes" : v === "false" ? "No" : v}
                      </option>
                    ))}
                  </select>
                </label>
              );
            })}
          </div>
          <label>
            Plot synopsis
            <textarea
              value={f.plot || ""}
              onChange={(e) => set("plot", e.target.value)}
            />
          </label>
          <p className="muted">
            Use only details known by the selected date. Leave unknown fields
            empty.
          </p>
          <button className="primary" disabled={busy}>
            {busy ? "Working…" : "Predict Box Office"}
          </button>
        </form>
      </Panel>
      {msg && (
        <p role="status" className="notice">
          {msg}
        </p>
      )}
    </>
  );
}
function Neighbors({ items }: { items: Neighbor[] }) {
  return (
    <div className="tablewrap">
      <table>
        <thead>
          <tr>
            <th>Film</th>
            <th>Market / genre</th>
            <th>India net</th>
            <th>Similarity</th>
            <th>Shared characteristics</th>
          </tr>
        </thead>
        <tbody>
          {items.map((n) => (
            <tr key={n.movie_id}>
              <td>
                {n.title} <small>{n.release_year}</small>
              </td>
              <td>
                {languages[n.original_language]} · {n.genres?.join(", ")}
              </td>
              <td>{money(n.revenue)}</td>
              <td>{n.score.toFixed(3)}</td>
              <td>{n.reasons.join(", ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!items.length && <p>No eligible historical comparisons.</p>}
    </div>
  );
}
function Distribution({ s }: { s: Sent }) {
  return (
    <div>
      <p>{s.sample_size} scored comments</p>
      {s.sample_size > 0 &&
        (["positive", "neutral", "negative"] as const).map((k) => (
          <div className="sentbar" key={k}>
            {k}
            <progress value={s[(k + "_ratio") as keyof Sent] || 0} max={1} />
            {num(100 * (s[(k + "_ratio") as keyof Sent] || 0))}%
          </div>
        ))}
    </div>
  );
}
export function Results() {
  const r = useStored(),
    [delta, D] = useState(""),
    [budget, B] = useState(""),
    [month, T] = useState(""),
    [holiday, H] = useState(""),
    [comp, C] = useState(""),
    [scale, S] = useState("");
  if (!r)
    return (
      <>
        <Head title="Forecast results" />
        <Link href="/hindi">Create a forecast to see results.</Link>
      </>
    );
  return (
    <>
      <Head
        title={r.movie.title}
        sub={
          languages[r.movie.original_language] +
          " · " +
          r.movie.release_date +
          " · " +
          r.data_mode +
          " workspace"
        }
      />
      <Panel title="Lifetime India net forecast">
        {r.movie.poster_url && (
          <img
            className="poster"
            alt={r.movie.title + " poster"}
            src={r.movie.poster_url}
          />
        )}
        <strong className="forecast">{money(r.prediction)}</strong>
        <p>
          {num(r.nominal_coverage * 100)}% nominal interval · {money(r.lower)} –{" "}
          {money(r.upper)}
        </p>
        <small>
          {r.model_version} · Test MAE {money(r.metrics.mae)} across{" "}
          {r.metrics.n} films
        </small>
        {Object.entries(r.secondary).map(([k, v]) => (
          <p key={k}>
            {k.replaceAll("_", " ")} · {money(v.prediction)} ({money(v.lower)} –{" "}
            {money(v.upper)})
          </p>
        ))}
      </Panel>
      <Panel title="Forecast evidence">
        <p>{r.warnings.join(" ")}</p>
        <p>Missing inputs · {r.missing.join(", ") || "None"}</p>
        {r.features.map((f, i) => (
          <div className="explain" key={i}>
            <b>{f.feature}</b>
            <span>
              {num(f.importance)} · {f.kind.replaceAll("_", " ")}
            </span>
          </div>
        ))}
      </Panel>
      <Panel title="Comparable historical films">
        <Neighbors items={r.neighbors} />
      </Panel>
      <div className="split">
        <Panel title="Trailer sentiment">
          <Distribution s={r.sentiment.trailer} />
        </Panel>
        <Panel title="Comparable film reviews">
          <Distribution s={r.sentiment.comparables} />
        </Panel>
      </div>
      <Panel title="Scenario comparison">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              const next = await api<Result>("predict", {
                ...r.movie,
                ...(budget ? { budget: +budget } : {}),
                ...(month ? { release_date: month } : {}),
                ...(holiday ? { holiday: holiday === "true" } : {}),
                ...(comp ? { competition: +comp } : {}),
                ...(scale ? { scale } : {}),
              });
              D(
                "Scenario estimate " +
                  money(next.prediction) +
                  " · Difference " +
                  money(next.prediction - r.prediction),
              );
            } catch (e) {
              D(errorOf(e));
            }
          }}
        >
          <div className="formgrid">
            <label>
              Revised budget
              <input
                type="number"
                min="0"
                step=".01"
                value={budget}
                onChange={(e) => B(e.target.value)}
              />
            </label>
            <label>
              Revised release date
              <input
                type="date"
                value={month}
                onChange={(e) => T(e.target.value)}
              />
            </label>
            <label>
              Competing releases
              <input
                type="number"
                min="0"
                value={comp}
                onChange={(e) => C(e.target.value)}
              />
            </label>
            <label>
              Holiday
              <select value={holiday} onChange={(e) => H(e.target.value)}>
                <option value="">Original</option>
                <option value="true">Yes</option>
                <option value="false">No</option>
              </select>
            </label>
            <label>
              Scale
              <select value={scale} onChange={(e) => S(e.target.value)}>
                {["", "small", "medium", "large"].map((v) => (
                  <option key={v} value={v}>
                    {v || "Original"}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <button>Compare forecasts</button>
        </form>
        <p>{delta}</p>
        <small>
          Scenario differences describe model behavior. Causal effects require
          separate evidence.
        </small>
      </Panel>
    </>
  );
}
export function Explorer() {
  const [q, Q] = useState(""),
    [hits, H] = useState<Movie[]>([]),
    [rows, R] = useState<Neighbor[]>([]),
    [msg, M] = useState(""),
    [selected, S] = useState("");
  return (
    <>
      <Head
        title="Similar films explorer"
        sub="Inspect the historical neighbors available seven days before a film’s release."
      />
      <Panel title="Historical catalog">
        <form
          className="row"
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              const h = await api<Movie[]>(
                "movies/search?q=" + encodeURIComponent(q),
              );
              H(h);
              M(h.length ? "" : "No matching films.");
            } catch (e) {
              M(errorOf(e));
            }
          }}
        >
          <input
            placeholder="Search the local catalog"
            aria-label="Film title"
            value={q}
            onChange={(e) => Q(e.target.value)}
          />
          <button>Search</button>
        </form>
        {hits.map((h) => (
          <button
            key={h.movie_id}
            className="hit"
            onClick={async () => {
              const d = new Date(h.release_date);
              d.setUTCDate(d.getUTCDate() - 7);
              try {
                R(
                  await api(
                    "movies/" +
                      h.movie_id +
                      "/similar?cutoff=" +
                      d.toISOString().slice(0, 10),
                  ),
                );
                M("");
                S(h.title);
              } catch (e) {
                R([]);
                M(errorOf(e));
                S("");
              }
            }}
          >
            {h.title} · {h.release_date}
          </button>
        ))}
      </Panel>
      {msg && <p className="notice">{msg}</p>}
      {selected && (
        <Panel title={selected}>
          <Neighbors items={rows} />
        </Panel>
      )}
    </>
  );
}
export function Sentiment() {
  const [txt, T] = useState(""),
    [lang, L] = useState("hi"),
    [s, S] = useState<Sent>(),
    [m, M] = useState("");
  return (
    <>
      <Head
        title="Audience sentiment"
        sub="Classify a manually supplied audience sample with the local multilingual model."
      />
      <Panel title="Analyze comments">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const now = new Date().toISOString();
            M("Analyzing…");
            try {
              S(
                await api("sentiment/analyze", {
                  cutoff: now,
                  comments: txt
                    .split("\n")
                    .filter(Boolean)
                    .map((text) => ({
                      text,
                      language: lang,
                      published_at: now,
                      available_at: now,
                    })),
                }),
              );
              M("");
            } catch (e) {
              S(undefined);
              M(errorOf(e));
            }
          }}
        >
          <label>
            Sample language
            <select value={lang} onChange={(e) => L(e.target.value)}>
              {Object.entries({
                ...languages,
                "hi-Latn": "Romanized Hindi",
                "ta-en": "Tamil–English",
                "kn-en": "Kannada–English",
                "ml-en": "Malayalam–English",
                und: "Detect where supported",
              }).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            Comments, one per line
            <textarea
              required
              value={txt}
              onChange={(e) => T(e.target.value)}
            />
          </label>
          <small>
            This standalone sample uses the current observation time and stays
            outside the training database.
          </small>
          <p>
            <button>Analyze sentiment</button>
          </p>
        </form>
        {m && <p role="status">{m}</p>}
        {s && <Distribution s={s} />}
      </Panel>
    </>
  );
}
export function Performance({ m }: { m?: Metrics }) {
  return (
    <>
      <Head
        title="Model performance"
        sub="Rolling validation selects the model. The final test period measures its generalization."
      />
      {!m?.comparisons ? (
        <p className="notice">{m?.unavailable || "Loading experiment…"}</p>
      ) : (
        <>
          <Panel
            title={
              m.winner.model.replaceAll("_", " ") +
              " · " +
              m.winner.configuration
            }
          >
            <p>
              {m.data_mode} data · {m.model_version} · {m.counts.fit} fitting
              films · {m.counts.test} test films
            </p>
            <div className="cards">
              {Object.entries(m.test)
                .filter(([k]) => k !== "n")
                .map(([k, v]) => (
                  <div key={k}>
                    <small>{k.replaceAll("_", " ")}</small>
                    <b>{v === null ? "—" : num(v)}</b>
                  </div>
                ))}
            </div>
          </Panel>
          <Panel title="Held-out ablation results">
            <p className="muted">
              Mean absolute error in INR crore. Each group uses the same test
              films and model family.
            </p>
            <div className="bars ablation">
              {m.ablations?.map((a) => (
                <div key={a.configuration}>
                  <span>{a.configuration.replaceAll("_", " + ")}</span>
                  <i>
                    <b
                      style={{
                        width:
                          (100 * a.test.mae) /
                            Math.max(1, ...m.ablations.map((x) => x.test.mae)) +
                          "%",
                        background: "var(--gold)",
                      }}
                    />
                  </i>
                  <strong>{num(a.test.mae)}</strong>
                </div>
              ))}
            </div>
          </Panel>
          <Panel title="Rolling validation experiments">
            <div className="tablewrap">
              <table>
                <thead>
                  <tr>
                    <th>Candidate</th>
                    <th>Feature group</th>
                    <th>Transform</th>
                    <th>MAE · ₹ cr</th>
                    <th>RMSE · ₹ cr</th>
                  </tr>
                </thead>
                <tbody>
                  {m.comparisons.map((c, i) => (
                    <tr key={i}>
                      <td>{c.model}</td>
                      <td>{c.configuration}</td>
                      <td>{c.transform}</td>
                      <td>{num(c.validation.mae)}</td>
                      <td>{num(c.validation.rmse)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
          <Panel title="Test cohorts">
            {Object.entries(m.slices).map(([k, s]) => (
              <div className="explain" key={k}>
                <b>{languages[k] || k}</b>
                <span>
                  {s.n} films ·{" "}
                  {s.metrics
                    ? money(s.metrics.mae) + " MAE"
                    : "Insufficient sample"}
                </span>
              </div>
            ))}
          </Panel>
        </>
      )}
    </>
  );
}
export function Methodology() {
  const [s, S] = useState<{
      sources: string[];
      tmdb: boolean;
      youtube: boolean;
    }>(),
    [msg, M] = useState("");
  useEffect(() => {
    api<NonNullable<typeof s>>("data/sources")
      .then(S)
      .catch((e) => M(e.message));
  }, []);
  return (
    <>
      <Head title="Methodology & sources" />
      <Panel title="Point-in-time forecasts">
        <p>
          Training simulates a prerelease cutoff. Each feature uses the latest
          eligible metadata snapshot, dated audience evidence and previously
          reported collections. Older films enter the comparison pool only after
          their India-net report becomes available.
        </p>
        <p>
          Models share a language-aware feature pipeline. Rolling validation
          compares metadata, similarity and sentiment, with an independent
          calibration period for absolute-error intervals. All collections are
          nominal INR crore.
        </p>
      </Panel>
      <Panel title="Source register">
        <p>
          TMDB metadata · {s?.tmdb ? "Connected" : "Credentials unavailable"}
          <br />
          YouTube Data API ·{" "}
          {s?.youtube ? "Connected" : "Credentials unavailable"}
        </p>
        <p>
          This product uses the TMDB API but is not endorsed or certified by
          TMDB.
        </p>
        <details>
          <summary>{s?.sources.length || 0} evidence links</summary>
          {s?.sources.map((u) => (
            <p key={u}>
              <a href={u}>{u}</a>
            </p>
          ))}
        </details>
        {msg}
      </Panel>
    </>
  );
}
