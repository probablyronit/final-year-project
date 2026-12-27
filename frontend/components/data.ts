export const languages: Record<string, string> = {
  hi: "Hindi",
  te: "Telugu",
  ta: "Tamil",
  ml: "Malayalam",
  kn: "Kannada",
  bn: "Bengali",
  mr: "Marathi",
  pa: "Punjabi",
  gu: "Gujarati",
  or: "Odia",
  as: "Assamese",
  ur: "Urdu",
  kok: "Konkani",
  bho: "Bhojpuri",
  en: "English",
};
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch("/api/" + path, {
    cache: "no-store",
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!res.ok) {
    const d = await res.json().catch(() => ({}));
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : Array.isArray(d.detail)
          ? d.detail.map((x: { msg: string }) => x.msg).join(". ")
          : "The API is unavailable. Check the backend connection.",
    );
  }
  return res.json();
}
export type Movie = {
  movie_id: string;
  title: string;
  original_language: string;
  release_date: string;
  genres?: string[];
  cast?: string[];
  plot?: string;
  director?: string;
  budget?: number;
  poster_url?: string;
};
export type Neighbor = Movie & {
  revenue: number;
  score: number;
  reasons: string[];
  release_year: number;
};
export type Sent = {
  sample_size: number;
  positive_ratio: number | null;
  negative_ratio: number | null;
  neutral_ratio: number | null;
  mean_score: number | null;
};
export type Result = {
  movie: Movie;
  prediction: number;
  lower: number;
  upper: number;
  nominal_coverage: number;
  data_mode: string;
  model: string;
  model_version: string;
  neighbors: Neighbor[];
  warnings: string[];
  missing: string[];
  metrics: { mae: number; n: number };
  sentiment: { trailer: Sent; comparables: Sent };
  features: { feature: string; importance: number; kind: string }[];
  secondary: Record<
    string,
    { prediction: number; lower: number; upper: number }
  >;
};
export type Overview = {
  total: number;
  median: number | null;
  mode: string;
  languages: Record<string, number>;
  recent: (Movie & { revenue: number })[];
  years: { year: number; median: number; count: number }[];
};
export type Metrics = {
  unavailable?: string;
  data_mode: string;
  model_version: string;
  winner: { model: string; configuration: string };
  test: Record<string, number>;
  counts: Record<string, number>;
  ablations: {
    configuration: string;
    test: { mae: number };
    mae_change_from_metadata: number;
  }[];
  comparisons: {
    model: string;
    configuration: string;
    transform: string;
    validation: { mae: number; rmse: number };
  }[];
  slices: Record<string, { n: number; metrics: { mae: number } | null }>;
};
export const num = (v: number) =>
  v.toLocaleString("en-IN", { maximumFractionDigits: 1 });
export const money = (v: number) => "₹" + num(v) + " cr";
export const day = () =>
  new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
