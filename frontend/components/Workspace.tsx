"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import {
  Clapperboard,
  LayoutDashboard,
  Film,
  Layers3,
  ScanSearch,
  AudioLines,
  ChartNoAxesCombined,
  BookOpen,
  ChevronRight,
  Menu,
  Database,
  Activity,
  Plus,
  Globe2,
  IndianRupee,
  CalendarDays,
  PanelTop,
  FlaskConical,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import { api, languages, Overview, Metrics, num, money } from "./data";
import {
  ForecastForm,
  Results,
  Explorer,
  Sentiment,
  Performance,
  Methodology,
} from "./tools";
const nav = [
  [
    "Workspace",
    [
      ["overview", "Overview", LayoutDashboard],
      ["hindi", "Hindi cinema", Clapperboard],
      ["regional", "Regional cinema", Globe2],
    ],
  ],
  [
    "Research tools",
    [
      ["similar", "Similar films", Layers3],
      ["sentiment", "Audience sentiment", AudioLines],
      ["performance", "Model performance", ChartNoAxesCombined],
      ["methodology", "Methodology", BookOpen],
    ],
  ],
] as const;
export function Head({ title, sub }: { title: string; sub?: string }) {
  return (
    <header className="title">
      <h1>{title}</h1>
      {sub && <p>{sub}</p>}
    </header>
  );
}
export function Panel({
  title,
  children,
  aside,
}: {
  title: string;
  children: React.ReactNode;
  aside?: React.ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panelhead">
        <h2>{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}
export default function Workspace({ view }: { view: string }) {
  const [data, D] = useState<Overview>(),
    [metrics, M] = useState<Metrics>(),
    [error, E] = useState(""),
    [open, O] = useState(false),
    [measure, S] = useState("median");
  useEffect(() => {
    api<Overview>("overview")
      .then(D)
      .catch((e) => E(e.message));
    api<Metrics>("models/metrics")
      .then(M)
      .catch((e) => E(e.message));
  }, []);
  const name =
    nav.flatMap((n) => [...n[1]]).find((n) => n[0] === view)?.[1] ||
    "Forecast results";
  return (
    <div className="shell">
      <aside className={open ? "sidebar open" : "sidebar"}>
        <Link href="/" className="brand">
          <i>
            <Clapperboard />
          </i>
          CinePredict <em>AI</em>
        </Link>
        <nav>
          {nav.map(([group, items]) => (
            <div key={group}>
              <small>{group}</small>
              {items.map(([path, label, Icon]) => (
                <Link
                  key={path}
                  aria-current={path === view ? "page" : undefined}
                  href={path === "overview" ? "/" : "/" + path}
                >
                  <Icon size={18} />
                  {label}
                </Link>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidefoot">
          <Database size={17} />
          <div>
            Local workspace
            <small>
              {data?.mode === "demo"
                ? "Fictional demo data"
                : data
                  ? "Verified data mode"
                  : "Connecting to API"}
            </small>
          </div>
        </div>
      </aside>
      <main>
        <div className="top">
          <button
            className="mobile"
            onClick={() => O(!open)}
            aria-label="Toggle navigation"
          >
            <Menu />
          </button>
          <PanelTop size={16} /> Workspace <ChevronRight size={14} />{" "}
          <b>{name}</b>
          <span className="status">
            <i />
            {data?.mode === "demo"
              ? "Demo workspace"
              : data
                ? "Research workspace"
                : "Local workspace"}
          </span>
        </div>
        <div className="content">
          {error && (
            <p role="alert" className="notice">
              {error}
            </p>
          )}
          {view === "overview" ? (
            <>
              <div className="hero">
                <div className="eyebrow">
                  <span /> INDIAN CINEMA INTELLIGENCE
                </div>
                <h1>Box Office Observatory</h1>
                <p>
                  Forecast theatrical collections and explore the films
                  <br className="wide" /> behind each prediction.
                </p>
                <Link className="primary" href="/hindi">
                  <Plus size={16} /> New forecast
                </Link>
                <Link className="ghost" href="/similar">
                  Explore films <ChevronRight size={15} />
                </Link>
              </div>
              <div className="sectiontitle">
                <h2>Market overview</h2>
                <span>
                  <Database size={14} />
                  {data?.mode === "demo"
                    ? "Fictional research fixture"
                    : "Curated local catalog"}
                </span>
              </div>
              <div className="cards">
                {(
                  [
                    [
                      Film,
                      "Historical films",
                      data ? num(data.total) : "—",
                      "Films with lifetime collections",
                    ],
                    [
                      Globe2,
                      "Original languages",
                      data ? Object.keys(data.languages).length : "—",
                      "Represented in the catalog",
                    ],
                    [
                      IndianRupee,
                      "Median collection",
                      data?.median != null ? money(data.median) : "—",
                      "Lifetime India net",
                    ],
                    [
                      FlaskConical,
                      "Evaluated models",
                      metrics?.comparisons
                        ? new Set(metrics.comparisons.map((x) => x.model)).size
                        : "—",
                      "Chronological validation",
                    ],
                  ] as const
                ).map(([Icon, label, v, caption]) => (
                  <div className="stat" key={label}>
                    <div>
                      <Icon size={17} />
                      {label}
                    </div>
                    <strong>{v}</strong>
                    <small>{caption}</small>
                  </div>
                ))}
              </div>
              <div className="split">
                <Panel
                  title="Historical performance"
                  aside={
                    <select
                      aria-label="Chart metric"
                      value={measure}
                      onChange={(e) => S(e.target.value)}
                    >
                      <option value="median">Median India net</option>
                      <option value="count">Film count</option>
                    </select>
                  }
                >
                  <p className="muted">
                    {measure === "median"
                      ? "Median lifetime collection in INR crore"
                      : "Cataloged films"}{" "}
                    by release year
                  </p>
                  {data?.years.length ? (
                    <div className="chart">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart
                          data={data.years}
                          margin={{ left: -18, right: 12, top: 12 }}
                        >
                          <defs>
                            <linearGradient
                              id="fill"
                              x1="0"
                              y1="0"
                              x2="0"
                              y2="1"
                            >
                              <stop stopColor="#d5a463" stopOpacity=".34" />
                              <stop
                                offset="1"
                                stopColor="#d5a463"
                                stopOpacity="0"
                              />
                            </linearGradient>
                          </defs>
                          <CartesianGrid
                            vertical={false}
                            stroke="#30343b"
                            strokeDasharray="3 5"
                          />
                          <XAxis
                            dataKey="year"
                            tickLine={false}
                            tick={{ fill: "#a5a7ad", fontSize: 12 }}
                          />
                          <YAxis
                            tick={{ fill: "#a5a7ad", fontSize: 12 }}
                            tickLine={false}
                          />
                          <Tooltip
                            contentStyle={{
                              background: "#191e25",
                              border: "1px solid #4d5158",
                            }}
                          />
                          <Area
                            name={
                              measure === "median"
                                ? "India net (₹ cr)"
                                : "Films"
                            }
                            type="linear"
                            dataKey={measure}
                            stroke="#ecb874"
                            strokeWidth={2.5}
                            fill="url(#fill)"
                          />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  ) : (
                    <p className="empty">
                      {data
                        ? "Import collections to view the historical series."
                        : "Loading historical series…"}
                    </p>
                  )}
                </Panel>
                <Panel
                  title="Language distribution"
                  aside={<Globe2 size={18} />}
                >
                  <p className="muted">Films by original language</p>
                  <div className="bars">
                    {data &&
                      Object.entries(data.languages)
                        .sort((a, b) => b[1] - a[1])
                        .slice(0, 8)
                        .map(([k, n], i) => (
                          <div key={k}>
                            <span>{languages[k]}</span>
                            <i>
                              <b
                                style={{
                                  width:
                                    (100 * n) /
                                      Math.max(
                                        ...Object.values(data.languages),
                                      ) +
                                    "%",
                                  background: i === 0 ? "#e0b477" : "#788996",
                                }}
                              />
                            </i>
                            <strong>{n}</strong>
                          </div>
                        ))}
                  </div>
                  {!data?.total && (
                    <p className="empty">Awaiting catalog records.</p>
                  )}
                </Panel>
              </div>
              <Panel
                title="Recent historical releases"
                aside={<CalendarDays size={18} />}
              >
                <div className="tablewrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Film</th>
                        <th>Market</th>
                        <th>Released</th>
                        <th>India net</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data?.recent.map((r) => (
                        <tr key={r.movie_id}>
                          <td>{r.title}</td>
                          <td>{languages[r.original_language]}</td>
                          <td>{r.release_date}</td>
                          <td>{money(r.revenue)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Panel>
            </>
          ) : view === "hindi" || view === "regional" ? (
            <ForecastForm regional={view === "regional"} />
          ) : view === "results" ? (
            <Results />
          ) : view === "similar" ? (
            <Explorer />
          ) : view === "sentiment" ? (
            <Sentiment />
          ) : view === "performance" ? (
            <Performance m={metrics} />
          ) : (
            <Methodology />
          )}
        </div>
      </main>
    </div>
  );
}
