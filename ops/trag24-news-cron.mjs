// Cloudflare Worker: deploy as a module and add Cron Trigger */15 * * * *.
// Add TRAG24_GITHUB_TOKEN as a Worker secret. A fine-grained token scoped
// to trag24-portal with Actions: Read and write is sufficient for dispatch.
// The Worker does not define an HTTP entry point and accepts no public trigger.
// Use only one deployment of this scheduled Worker per repository.
const PUBLIC_NEWS = "https://www.trag24.rs/news.json";
const REPOSITORY = "https://api.github.com/repos/trag24-srbija/trag24-portal";
const WORKFLOW = REPOSITORY + "/actions/workflows/trag24-vesti.yml";
const SOURCE_NEWS = "https://raw.githubusercontent.com/trag24-srbija/trag24-portal/main/news.json";
const MAX_AGE_MS = 20 * 60_000;
const MAX_PUBLISH_DELAY_MS = 10 * 60_000;
const ACTIVE_STATES = new Set(["queued", "in_progress", "requested", "waiting", "pending"]);

async function timestamp(url, fetcher, now) {
  const response = await fetcher(url + "?cron_check=" + now, {
    headers: { Accept: "application/json", "Cache-Control": "no-cache" },
  });
  if (!response.ok) throw new Error("news.json: HTTP " + response.status);
  const data = await response.json();
  const value = data.updated_at;
  const parsed = typeof value === "string" && /(?:Z|[+-]\d\d:\d\d)$/.test(value)
    ? Date.parse(value)
    : NaN;
  if (!Number.isFinite(parsed) || parsed > now + 60_000) {
    throw new Error("news.json: invalid updated_at");
  }
  return parsed;
}

export async function refresh(env, fetcher = fetch, now = Date.now()) {
  const publicAt = await timestamp(PUBLIC_NEWS, fetcher, now);
  if (now - publicAt <= MAX_AGE_MS) return "public_fresh";

  const sourceAt = await timestamp(SOURCE_NEWS, fetcher, now);
  if (sourceAt > publicAt && now - sourceAt <= MAX_PUBLISH_DELAY_MS) {
    return "publication_pending";
  }
  if (sourceAt > publicAt) {
    throw new Error("GitHub Pages stale: newer news.json already exists on main");
  }
  if (now - sourceAt <= MAX_AGE_MS) return "source_fresh";
  if (!env.TRAG24_GITHUB_TOKEN) throw new Error("Missing TRAG24_GITHUB_TOKEN");

  const headers = {
    Accept: "application/vnd.github+json",
    Authorization: "Bearer " + env.TRAG24_GITHUB_TOKEN,
    "Content-Type": "application/json",
    "User-Agent": "TRAG24-Cloudflare-Cron",
    "X-GitHub-Api-Version": "2022-11-28",
  };
  const runs = await fetcher(WORKFLOW + "/runs?branch=main&per_page=20", { headers });
  if (!runs.ok) throw new Error("GitHub workflow status: HTTP " + runs.status);
  const data = await runs.json();
  if (!Array.isArray(data.workflow_runs)) throw new Error("Invalid GitHub workflow status");
  if (data.workflow_runs.some((run) => ACTIVE_STATES.has(run.status))) return "workflow_active";

  const currentPublicAt = await timestamp(PUBLIC_NEWS, fetcher, Date.now());
  if (currentPublicAt > publicAt) return "publication_advanced";

  const dispatch = await fetcher(WORKFLOW + "/dispatches", {
    method: "POST",
    headers,
    body: JSON.stringify({ ref: "main" }),
  });
  if (dispatch.status !== 204 && dispatch.status !== 200) {
    throw new Error("GitHub workflow dispatch: HTTP " + dispatch.status);
  }
  return "dispatched";
}

export default {
  async scheduled(_event, env) {
    console.log(await refresh(env));
  },
};
