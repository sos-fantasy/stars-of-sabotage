// WebMCP: read-only tools for AI agents running in the visitor's browser.
// Chrome's current API is document.modelContext. navigator.modelContext is the older
// name, kept for checkers and browsers that still look there. No support, no effect.
import { getJSON, toObjs, dataVersion, loadIndex, rank } from "./common.js?v=cf4ba57446";

const get = (name) => getJSON(`data/${name}?v=${dataVersion()}`);
const POS = ["QB", "RB", "WR", "TE", "K", "DEF"];
const cap = (n, d) => Math.max(1, Math.min(50, Math.trunc(Number(n)) || d));
const at = (path) => new URL(path, document.baseURI).href;
const group = (p) => (p === "FB" ? "RB" : p);
const position = { type: "string", enum: POS, description: "Position. DEF means team defenses." };
const limit = { type: "integer", minimum: 1, maximum: 50, description: "How many to return. Default 10." };

export const TOOLS = [
  {
    name: "search_players",
    description: "Find NFL players (since 1999) or team defenses by name. Returns ids for get_player.",
    inputSchema: { type: "object", properties: { query: { type: "string", description: "Player or team name, full or partial." }, position }, required: ["query"] },
    async execute({ query, position: pos = "ALL" }) {
      return rank(await loadIndex(), query, pos).map((e) => (e.kind === "team"
        ? { team: e.id, name: e.name, position: "DEF", url: at(`defenses.html?team=${e.id}`) }
        : { id: e.id, name: e.name, position: e.pos, team: e.team, first_season: e.first, last_season: e.last, url: at(`player.html?id=${e.id}`) }));
    },
  },
  {
    name: "get_leaderboard",
    description: "Season totals in Sabotage points, highest first. Higher means a worse season on the field.",
    inputSchema: { type: "object", properties: { season: { type: "integer", minimum: 1999, description: "Season year. Default is the latest." }, position, limit } },
    async execute({ season, position: pos, limit: n } = {}) {
      const def = pos === "DEF";
      const all = toObjs(await get(def ? "defense-seasons.json" : "player-seasons.json"));
      const year = season || Math.max(...all.map((r) => r.season));
      return {
        season: year,
        rows: all.filter((r) => r.season === year && (def || !pos || group(r.position) === pos))
          .sort((a, b) => b.sabotage_pts - a.sabotage_pts).slice(0, cap(n, 10))
          .map((r, i) => ({ rank: i + 1, ...r })),
      };
    },
  },
  {
    name: "get_player",
    description: "One player's Sabotage points and event counts for each season he played.",
    inputSchema: { type: "object", properties: { id: { type: "string", description: "Player id from search_players, such as 00-0026498." } }, required: ["id"] },
    async execute({ id }) {
      if (!/^\d{2}-\d{7}$/.test(id)) throw new Error("Use a player id from search_players, such as 00-0026498.");
      const p = await get(`players/${id}.json`);
      return { id: p.id, name: p.name, position: p.position, team: p.team, url: at(`player.html?id=${id}`), seasons: toObjs(p.seasons) };
    },
  },
  {
    name: "get_projections",
    description: "Projected Sabotage points for the coming week, with the 10th to 90th percentile range. Assumes the player plays.",
    inputSchema: { type: "object", properties: { position, limit } },
    async execute({ position: pos, limit: n } = {}) {
      const p = await get("projections.json");
      const rows = pos === "DEF" ? p.defenses : p.players.filter((r) => !pos || group(r.pos) === pos);
      return {
        season: p.season, week: p.week, generated: p.generated,
        rows: [...rows].sort((a, b) => b.proj - a.proj).slice(0, cap(n, 10))
          .map(({ name, pos: ps, team, opp, proj, lo, hi }) => ({ name: name || `${team} defense`, position: ps || "DEF", team, opponent: opp, projected: proj, low: lo, high: hi })),
      };
    },
  },
  {
    name: "get_scoring_rules",
    description: "The Sabotage scoring table and how each stat is counted, as Markdown.",
    inputSchema: { type: "object", properties: {} },
    async execute() {
      const r = await fetch("method.md");
      if (!r.ok) throw new Error("method.md " + r.status);
      return r.text();
    },
  },
];

const ctx = document.modelContext || navigator.modelContext;
if (ctx?.registerTool) {
  for (const tool of TOOLS) {
    // One refused tool never blocks the rest or the page.
    Promise.resolve().then(() => ctx.registerTool({ ...tool, annotations: { readOnlyHint: true } }))
      .catch((e) => console.warn("WebMCP", tool.name, e));
  }
}
