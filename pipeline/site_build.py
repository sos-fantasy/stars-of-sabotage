"""Render the static site into an output folder.

Pages share one layout so the header, footer, fonts, and icons match.
The scoring tables on the method page come from config/scoring.yml, so
the published rules always match the rules the engine uses.
"""
from __future__ import annotations

import shutil
from html import escape
from pathlib import Path

import agents
from score import load_config

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

DESCRIPTION = ("Sabotage fantasy football stats: NFL players and defenses ranked by incompletions, "
               "sacks, turnovers, missed kicks, and points allowed.")


NAV = (("board", "./", "Leaderboard"), ("compare", "compare.html", "Compare"), ("defenses", "defenses.html", "Defenses"), ("video", "video.html", "Video"), ("matchups", "matchups.html", "Matchups"),
       ("depth", "depth.html", "Depth Charts"), ("supers", "super-stars.html", "Super Stars"), ("method", "method.html", "Scoring"))

HEAD_SEARCH = """<div class="hsearch" data-search role="search">
    <label class="sr-only" for="q-head">Search players and teams</label>
    <input id="q-head" type="search" placeholder="Search players, teams" autocomplete="off" spellcheck="false"
      role="combobox" aria-expanded="false" aria-controls="q-head-list" aria-autocomplete="list">
    <ul id="q-head-list" role="listbox" class="results" hidden></ul>
  </div>"""

BIG_SEARCH = """<section class="bigsearch" data-search role="search" aria-label="Find a player or defense">
  <div class="field">
    <svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
    <label class="sr-only" for="q-big">Search players and teams</label>
    <input id="q-big" type="search" placeholder="Find a player or defense, any season since 1999" autocomplete="off" spellcheck="false"
      role="combobox" aria-expanded="false" aria-controls="q-big-list" aria-autocomplete="list">
    <div class="spos" role="group" aria-label="Limit to a position">
      <button type="button" data-spos="ALL" aria-pressed="true">All</button><button type="button" data-spos="QB" aria-pressed="false">QB</button><button type="button" data-spos="RB" aria-pressed="false">RB</button><button type="button" data-spos="WR" aria-pressed="false">WR</button><button type="button" data-spos="TE" aria-pressed="false">TE</button><button type="button" data-spos="K" aria-pressed="false">K</button><button type="button" data-spos="DEF" aria-pressed="false">DEF</button>
    </div>
  </div>
  <ul id="q-big-list" role="listbox" class="results" hidden></ul>
</section>"""


def layout(title: str, body: str, *, page: str, noindex: bool, scripts: str = "", dv: str = "",
           file: str = "", meta: dict | None = None) -> str:
    robots = '<meta name="robots" content="noindex">\n' if noindex else ""
    nav = "".join(
        f'<a href="{href}"{" aria-current=\"page\"" if key == page else ""}>{label}</a>'
        for key, href, label in NAV
    )
    search = "" if page == "board" else HEAD_SEARCH   # the home page has the big search instead
    scripts = ('<script type="module" src="assets/common.js"></script>\n'
               '<script type="module" src="assets/webmcp.js"></script>\n' + scripts)
    desc = escape(agents.PAGES[file][1] if file in agents.PAGES else DESCRIPTION)
    head = agents.head_tags(file, title, meta)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{robots}<title>{escape(title)}</title>
<meta name="description" content="{desc}">
<meta name="theme-color" content="#15140f">
<meta name="p:domain_verify" content="a34207844a252040ade648a9d1ae5886"/>
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{agents.BASE}assets/og-image.jpg">
{head}<link rel="icon" href="favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="assets/favicon-32.png">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
<link rel="preload" href="assets/fonts/anton-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/jetbrains-mono-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/styles.css">
</head>
<body class="page-{page}" data-dv="{escape(dv)}">
<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <a class="brand" href="./" aria-label="Stars of Sabotage home">
    <picture><source srcset="assets/whoopsie-sm.webp" type="image/webp"><img src="assets/whoopsie-sm.png" alt="" width="44" height="49"></picture>
    <span class="wordmark">Stars of <em>Sabotage</em></span>
  </a>
  <nav aria-label="Main">{nav}</nav>
  {search}
</header>
<main id="main">
{body}
</main>
<footer class="site-foot">
  <div class="follow"><span class="follow-label">Follow us</span><nav class="follow-links" aria-label="Stars of Sabotage on social media"><a href="https://www.instagram.com/starsofsabotage/" target="_blank" rel="noopener me" aria-label="Stars of Sabotage on Instagram" title="Instagram"><svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false"><path fill="currentColor" d="M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077"/></svg></a><a href="https://www.facebook.com/starsofsabotage" target="_blank" rel="noopener me" aria-label="Stars of Sabotage on Facebook" title="Facebook"><svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false"><path fill="currentColor" d="M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z"/></svg></a><a href="https://x.com/starsofsabotage" target="_blank" rel="noopener me" aria-label="Stars of Sabotage on X" title="X"><svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false"><path fill="currentColor" d="M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z"/></svg></a><a href="https://www.pinterest.com/starsofsabotage/" target="_blank" rel="noopener me" aria-label="Stars of Sabotage on Pinterest" title="Pinterest"><svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false"><path fill="currentColor" d="M12.017 0C5.396 0 .029 5.367.029 11.987c0 5.079 3.158 9.417 7.618 11.162-.105-.949-.199-2.403.041-3.439.219-.937 1.406-5.957 1.406-5.957s-.359-.72-.359-1.781c0-1.663.967-2.911 2.168-2.911 1.024 0 1.518.769 1.518 1.688 0 1.029-.653 2.567-.992 3.992-.285 1.193.6 2.165 1.775 2.165 2.128 0 3.768-2.245 3.768-5.487 0-2.861-2.063-4.869-5.008-4.869-3.41 0-5.409 2.562-5.409 5.199 0 1.033.394 2.143.889 2.741.099.12.112.225.085.345-.09.375-.293 1.199-.334 1.363-.053.225-.172.271-.401.165-1.495-.69-2.433-2.878-2.433-4.646 0-3.776 2.748-7.252 7.92-7.252 4.158 0 7.392 2.967 7.392 6.923 0 4.135-2.607 7.462-6.233 7.462-1.214 0-2.354-.629-2.758-1.379l-.749 2.848c-.269 1.045-1.004 2.352-1.498 3.146 1.123.345 2.306.535 3.55.535 6.607 0 11.985-5.365 11.985-11.987C23.97 5.39 18.592.026 11.985.026L12.017 0z"/></svg></a></nav></div>
  <p id="foot-status" class="foot-status"></p>
  <p>Data: <a href="https://github.com/nflverse/nflverse-data">nflverse</a>, licensed <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Scores are computed by Stars of Sabotage and are not official.</p>
  <p>Not affiliated with or endorsed by the NFL, any NFL team, Yahoo, ESPN, CBS Sports, or Sleeper.</p>
  <p><a href="about.html">About</a> · <a href="contact.html">Contact</a> · <a href="privacy.html">Privacy policy</a> · <a href="mailto:{agents.EMAIL}">{agents.EMAIL}</a></p>
</footer>
{scripts}
</body>
</html>
"""


BOARD_BODY = """
<section class="hero">
  <picture class="hero-art"><source srcset="assets/whoopsie-240.webp 240w, assets/whoopsie.webp 480w" sizes="(max-width: 720px) 120px, 168px" type="image/webp"><img src="assets/whoopsie-sm.png" alt="Sketch of a wide-eyed kid in a yellow beanie, mouth open in an O" width="240" height="267" fetchpriority="low"></picture>
  <div>
    <p class="eyebrow">A fantasy football league for everything that goes <span>wrong</span></p>
    <h1>The <span class="hl">Leaderboard</span></h1>
    <p class="lede">Every NFL player and defense since 1999, ranked by Sabotage points. <a href="method.html">How scoring works</a>.</p>
    <p class="weekline" id="weekline" aria-live="polite"></p>
  </div>
</section>

__BIG_SEARCH__

<section class="wreck" id="wreck" aria-labelledby="wreck-title" hidden>
  <h2 id="wreck-title"><span id="wreck-week"></span> wreckage report</h2>
  <div class="wreck-grid" id="wreck-grid"></div>
</section>

<section class="board" aria-labelledby="board-title">
  <h2 id="board-title" class="sr-only">Player and defense rankings</h2>
  <form class="controls" id="controls" onsubmit="return false">
    <div class="ctl">
      <label for="f-season">Season</label>
      <select id="f-season"></select>
    </div>
    <div class="ctl" id="weeks-ctl">
      <label for="f-from">Weeks</label>
      <div class="pair"><select id="f-from"></select><span>to</span><select id="f-to"></select>
        <button type="button" id="b-full" class="toggle" aria-pressed="true">Full season</button></div>
    </div>
    <fieldset class="ctl seg" id="rows-ctl" hidden>
      <legend>Rows</legend>
      <div class="segbtns">
        <button type="button" data-rows="career" aria-pressed="true">Career</button>
        <button type="button" data-rows="season" aria-pressed="false">Single seasons</button>
      </div>
    </fieldset>
    <fieldset class="ctl chips" id="f-pos">
      <legend>Position</legend>
    </fieldset>
    <div class="ctl">
      <label for="f-team">Team</label>
      <select id="f-team"><option value="">All teams</option></select>
    </div>
    <fieldset class="ctl seg">
      <legend>Show</legend>
      <div class="segbtns">
        <button type="button" data-view="total" aria-pressed="true">Totals</button>
        <button type="button" data-view="pg" aria-pressed="false">Per game</button>
      </div>
    </fieldset>
    <fieldset class="ctl seg">
      <legend>Columns</legend>
      <div class="segbtns">
        <button type="button" data-cols="pts" aria-pressed="true">Points</button>
        <button type="button" data-cols="cnt" aria-pressed="false">Stats</button>
      </div>
    </fieldset>
    <div class="ctl small">
      <label for="f-min">Min games</label>
      <input id="f-min" type="number" min="0" max="18" inputmode="numeric" value="0">
    </div>
    <div class="ctl grow">
      <label for="f-q">Find</label>
      <input id="f-q" type="search" placeholder="Player or team" autocomplete="off">
    </div>
    <div class="ctl actions">
      <button type="button" id="b-reset" class="ghost">Reset</button>
      <button type="button" id="b-csv" class="ghost">CSV</button>
    </div>
  </form>
  <p class="histnote" id="histnote" hidden>Past seasons are scored under the current Sabotage rules (v{version}) using Yahoo's points-allowed rule. Team codes follow nflverse, which uses today's abbreviations, so the 2012 Chargers show as LAC.</p>
  <p class="count" id="count" aria-live="polite"></p>
  <div class="table-wrap" id="table-wrap" tabindex="0" aria-label="Leaderboard table, scrolls sideways on small screens">
    <table id="board">
      <thead></thead>
      <tbody><tr><td class="loading">Loading the damage report&hellip;</td></tr></tbody>
    </table>
  </div>
  <p class="more-row"><button type="button" id="b-more" class="ghost" hidden>Show more</button></p>
  <p class="hint">Click a column to sort. Click again to flip it, a third time to reset. Shift-click adds a second sort.</p>
</section>
"""


PLAYER_BODY = """
<section class="phero">
  <div>
    <p class="eyebrow">Player</p>
    <h1 id="p-name">Loading&hellip;</h1>
    <p class="pmeta" id="p-meta"></p>
  </div>
  <div class="pctl">
    <div class="ctl">
      <label for="p-season">Season</label>
      <select id="p-season"></select>
    </div>
    <a class="btn" id="p-compare" href="compare.html">Compare</a>
  </div>
</section>
<div id="p-body">
  <div class="next-box" id="p-next" hidden></div>
  <section class="tiles" id="p-tiles" aria-label="Summary"></section>
  <section class="tape" aria-labelledby="tape-h">
    <h2 id="tape-h">Accomplishments</h2>
    <p class="hint" id="p-tape-note"></p>
    <div class="tape-head"><span>Stat</span><span class="r">Count</span><span class="r">Sabotage</span><span class="ph">Position percentile</span></div>
    <div id="p-tape"></div>
  </section>
  <section aria-labelledby="p-chart-title">
    <h2 id="p-chart-title">By week</h2>
    <div class="chart-box" id="p-chart"></div>
  </section>
  <section aria-labelledby="p-log-title">
    <h2 id="p-log-title">Game log</h2>
    <div id="p-log"></div>
  </section>
  <section aria-labelledby="splits-h">
    <h2 id="splits-h">Splits</h2>
    <div id="p-splits"></div>
  </section>
</div>
"""

COMPARE_BODY = """
<section class="phero">
  <div>
    <p class="eyebrow">Compare players</p>
    <h1>Battlefield</h1>
    <p class="pmeta">Up to four players, one season or whole careers, side by side.</p>
  </div>
</section>
<section class="picker" aria-label="Players">
  <ul class="cmp-chips" id="c-chips"></ul>
  <div class="hsearch cpick" id="c-pick" role="search">
    <label class="sr-only" for="q-cmp">Add a player</label>
    <input id="q-cmp" type="search" placeholder="Add a player" autocomplete="off" spellcheck="false"
      role="combobox" aria-expanded="false" aria-controls="q-cmp-list" aria-autocomplete="list">
    <ul id="q-cmp-list" role="listbox" class="results" hidden></ul>
  </div>
  <p class="hint" id="c-pick-hint"></p>
  <p class="hint" id="c-try">Or try <a href="compare.html?ids=00-0031503,00-0023682&amp;season=career">Jameis Winston vs Ryan Fitzpatrick, careers</a>. On the <a href="./">leaderboard</a>, the + next to any name adds that player here.</p>
</section>
<div id="c-body" hidden>
  <form class="controls" onsubmit="return false" aria-label="Range">
    <div class="ctl"><label for="c-season">Season</label><select id="c-season"></select></div>
    <div class="ctl" id="c-weeks"><label for="c-from">Weeks</label>
      <div class="pair"><select id="c-from"></select><span>to</span><label class="sr-only" for="c-to">To week</label><select id="c-to"></select>
        <button type="button" id="c-full" class="toggle" aria-pressed="true">Full season</button></div></div>
    <fieldset class="ctl seg"><legend>Show</legend><div class="segbtns">
      <button type="button" data-cview="tot" aria-pressed="true">Totals</button>
      <button type="button" data-cview="pg" aria-pressed="false">Per game</button></div></fieldset>
  </form>
  <p class="notice" id="c-mixed" hidden>These players play different positions, and each position scores different events. Compare the rows that apply to both before reading much into the totals.</p>
  <p class="hint" id="c-scope"></p>
  <section aria-labelledby="c-table-h">
    <h2 id="c-table-h">Side by side</h2>
    <div id="c-table"></div>
  </section>
  <section aria-labelledby="c-chart-title">
    <h2 id="c-chart-title">By week</h2>
    <div class="chart-box" id="c-chart"></div>
  </section>
  <section aria-labelledby="c-break-h">
    <h2 id="c-break-h">Where the points come from</h2>
    <div id="c-break"></div>
  </section>
</div>
"""

MATCHUPS_BODY = """
<section class="hero">
  <picture class="hero-art"><source srcset="assets/whoopsie-240.webp 240w, assets/whoopsie.webp 480w" sizes="(max-width: 720px) 120px, 168px" type="image/webp"><img src="assets/whoopsie-sm.png" alt="Sketch of a wide-eyed kid in a yellow beanie, mouth open in an O" width="240" height="267" fetchpriority="low"></picture>
  <div>
    <p class="eyebrow">Projections, <span id="m-week">this week</span></p>
    <h1>The <span class="hl">Matchups</span></h1>
    <p class="lede">Who is set up to sabotage this week, if they play. Every projection comes with a likely range, because this league runs on things going wrong. <a href="method.html#projections">How projections work</a> · <a href="improvements.html">How they did last week</a>.</p>
  </div>
</section>
<section aria-labelledby="m-top-h">
  <h2 id="m-top-h">Top projections</h2>
  <div class="segbtns mtabs" id="m-tabs" role="group" aria-label="Position"></div>
  <div id="m-top"><p class="loading">Loading&hellip;</p></div>
</section>
<section aria-labelledby="m-res-h">
  <h2 id="m-res-h">Projected vs actual</h2>
  <p class="hint">Each player's last projection before his game kicked off, kept after the game so it can be checked against what he scored. Results fill in once the game is over and nflverse posts the stats, usually within a few hours.</p>
  <div class="resctl"><div class="ctl"><label for="m-res-week">Week</label><select id="m-res-week"></select></div>
    <div class="ctl"><span class="lbl">Sort</span><div class="segbtns" id="m-res-sort" role="group" aria-label="Sort"></div></div></div>
  <div class="segbtns mtabs" id="m-res-tabs" role="group" aria-label="Position"></div>
  <div id="m-res"><p class="loading">Loading&hellip;</p></div>
</section>
<section aria-labelledby="m-games-h">
  <h2 id="m-games-h">Every game</h2>
  <div class="ggrid" id="m-games"></div>
</section>
<p class="hint">Forecasts from <a href="https://open-meteo.com/">Open-Meteo.com</a> (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>). Expected scores come from the betting spread and total and are shown as game context only.</p>
"""

DEPTH_BODY = """
<section class="phero">
  <div>
    <p class="eyebrow">Depth charts, <span id="d-week">this week</span></p>
    <h1>Depth Charts</h1>
    <p class="pmeta">Who starts at quarterback, running back, receiver, tight end and kicker, with today's injury designations. Anyone ruled out is crossed off and the next man up is marked as starting. The <a href="matchups.html">Matchups</a> page projects the same starters.</p>
  </div>
  <div class="ctl"><label for="d-team">Team</label><select id="d-team"></select></div>
</section>
<div id="d-body"><p class="loading">Loading&hellip;</p></div>
<section aria-labelledby="d-changes-h">
  <h2 id="d-changes-h">Changes in the last week</h2>
  <p class="hint">Moves among the starters compared with the chart from seven days earlier, plus anyone starting in place of an injured teammate.</p>
  <div id="d-changes"></div>
</section>
<p class="hint">Depth charts and injury reports from <a href="https://github.com/nflverse">nflverse</a>, refreshed through the day. Questionable, Doubtful and Out come from the team's final injury report of the week, usually posted two days before the game. Earlier in the week a player can show Did not practice or Limited practice. IR, PUP, NFI (non-football injury) and Suspended come from the league's roster lists. A designation from last week is labeled with its week until the new report is out. Doubtful players are counted as not playing.</p>
"""

IMPROVE_BODY = """
<section class="phero">
  <div>
    <p class="eyebrow">Projection review</p>
    <h1>Room for Improvement</h1>
    <p class="pmeta">Every week, our five biggest projection misses, what drove them, and what we plan to test next. <a href="method.html#projections">How projections work</a>.</p>
  </div>
  <div class="ctl"><label for="i-week">Week</label><select id="i-week"></select></div>
</section>
<div id="i-week-body"><p class="loading">Loading&hellip;</p></div>
<section aria-labelledby="i-tally-h">
  <h2 id="i-tally-h">What keeps causing misses</h2>
  <p class="hint">Every reviewed week so far. Some of each miss is plain randomness. Fumbles and interceptions especially do not repeat, so projections will never be perfect. The goal is to shrink the part we can explain.</p>
  <div id="i-tally"></div>
</section>
"""

VIDEO_BODY = """
<section class="hero">
  <picture class="hero-art"><source srcset="assets/whoopsie-240.webp 240w, assets/whoopsie.webp 480w" sizes="(max-width: 720px) 120px, 168px" type="image/webp"><img src="assets/whoopsie-sm.png" alt="Sketch of a wide-eyed kid in a yellow beanie, mouth open in an O" width="240" height="267" fetchpriority="low"></picture>
  <div>
    <p class="eyebrow">Worst plays of the week</p>
    <h1>Reel Good <span class="hl">Sabotage</span></h1>
    <p class="lede">The week's worst plays on video, next to the players who scored the most Sabotage points.</p>
    <div class="ctl inline" id="v-pick"><label for="v-week">Week</label><select id="v-week"></select></div>
  </div>
</section>
<div class="vlayout">
  <section id="v-main" aria-live="polite"><p class="loading">Loading&hellip;</p></section>
  <aside class="topcard" id="v-culprits" aria-label="Top five that week"></aside>
</div>
<section aria-labelledby="v-more-h">
  <h2 id="v-more-h" hidden>Earlier weeks</h2>
  <div class="vgrid" id="v-more"></div>
</section>
<p class="hint">Videos are hosted on YouTube and made by their channels, not by Stars of Sabotage.</p>
"""

DEFENSES_BODY = """
<section class="hero">
  <picture class="hero-art"><source srcset="assets/whoopsie-240.webp 240w, assets/whoopsie.webp 480w" sizes="(max-width: 720px) 120px, 168px" type="image/webp"><img src="assets/whoopsie-sm.png" alt="Sketch of a wide-eyed kid in a yellow beanie, mouth open in an O" width="240" height="267" fetchpriority="low"></picture>
  <div>
    <p class="eyebrow">Points allowed, Yahoo rule</p>
    <h1>The <span class="hl">Defenses</span></h1>
    <p class="lede">Every team defense, ranked by Sabotage points from points allowed. <a href="method.html">How points allowed is counted</a>.</p>
    <div class="ctl inline"><label for="d-season">Season</label><select id="d-season"></select></div>
  </div>
</section>
<section class="topcard" aria-labelledby="d-top-title">
  <p class="label">Top five</p>
  <h2 id="d-top-title">Most generous defenses</h2>
  <ol class="top5" id="d-top"></ol>
</section>
<section aria-labelledby="d-table-h">
  <h2 id="d-table-h">Season table</h2>
  <p class="hint">Bucket columns count games in each points-allowed range. Click a header to sort.</p>
  <div id="d-table"></div>
</section>
<section aria-labelledby="d-grid-h">
  <h2 id="d-grid-h">Week by week</h2>
  <p class="hint">Points allowed each week. Darker cells earned more Sabotage points (up to 42 for 35 or more allowed).</p>
  <div id="d-grid"></div>
</section>
"""


OFFENSE_LABELS = {
    "incomplete_pass": "Incomplete pass",
    "sack_taken": "Sack taken",
    "rush_attempt": "Rushing attempt",
    "reception": "Reception",
    "fumble": "Fumble",
    "fumble_lost": "Fumble lost (adds to the fumble)",
    "interception_thrown": "Interception thrown",
    "pick_six_thrown": "Pick six thrown (adds to the interception)",
}


def _rows(pairs):
    return "\n".join(f'<tr><td>{escape(a)}</td><td class="num">{b}</td></tr>' for a, b in pairs)


def method_body() -> str:
    cfg = load_config()
    o, k, d = cfg["offense"], cfg["kicker"], cfg["defense"]["points_allowed"]
    offense = _rows((OFFENSE_LABELS[key], val) for key, val in o.items())
    kicker = _rows([(f"Field goal missed, {b} yards", v) for b, v in k["fg_missed"].items()]
                   + [("PAT missed", k["pat_missed"])])
    defense = _rows((f"{b} points allowed" if b != "0" else "Shutout (0 allowed)", v) for b, v in d.items())
    lost = o["fumble"] + o["fumble_lost"]
    six = o["interception_thrown"] + o["pick_six_thrown"]
    return METHOD_BODY.format(version=escape(cfg["version"]), offense=offense, kicker=kicker,
                              defense=defense, lost=lost, six=six, projections=projections_section())


POS_NAMES = {"QB": "Quarterbacks", "RB": "Running backs", "WR": "Wide receivers", "TE": "Tight ends",
             "K": "Kickers", "DEF": "Defenses"}


def projections_section() -> str:
    """How projections work, with the backtest table from config/backtest.json."""
    import json
    p = ROOT / "config" / "backtest.json"
    if not p.exists():
        return ""
    bt = json.loads(p.read_text())
    rows = []
    for grp in ("players", "defenses"):
        for pos in ("QB", "RB", "WR", "TE", "K", "DEF"):
            v = bt[grp].get(pos)
            if not v:
                continue
            m, b, l4 = v["proj"], v["b_std"], v.get("b_last4")
            rng = f'{round(v["range_hit"] * 100)}%' if "range_hit" in v else ""
            rows.append(f"<tr><td>{POS_NAMES[pos]}</td><td class=\"num\">{m['mae']:.2f}</td><td class=\"num\">{b['mae']:.2f}</td>"
                        f"<td class=\"num\">{'' if not l4 else format(l4['mae'], '.2f')}</td>"
                        f"<td class=\"num\">{m['spearman']:.2f}</td><td class=\"num\">{b['spearman']:.2f}</td><td class=\"num\">{rng}</td></tr>")
    s = bt["seasons"]
    return f"""
<h2 id="projections">How projections work</h2>
<p>Sabotage points are a sum of events, so we project the events and multiply by their point values. For each player we estimate incompletions, sacks, carries, catches, fumbles, lost fumbles, interceptions and pick sixes from his recent games, weighting the latest games most and pulling small samples toward the average for his position. Then we adjust for the game and his role: the betting spread and total (a team expected to trail throws more), what the opponent's defense has allowed, home or away, roof, the wind forecast, and his share of offensive snaps over his last three games. We also tested the injury report (Questionable, limited practice); it did not improve the projections once snap share was in, so it is not used.</p>
<p>Defenses get a range of likely points allowed, centered on the opponent's expected score from the spread and total, and we average the Sabotage points across that range.</p>
<p>Kickers get their season average. A model built on kick distance, wind and the kicker's track record did worse than the plain average in testing, because missed kicks barely repeat from one week to the next.</p>
<p>Every projection assumes the player plays. Players listed out, doubtful, or on injured reserve are left off. The likely range runs from the 10th to the 90th percentile of what happened to players with similar projections. Betting lines are used only as game context. This site does not give betting advice.</p>
<h3>How well it worked</h3>
<p>We replayed every regular-season week from {s[0]} to {s[-1]}. Each week's projections used only games played before that week, then we compared them with what happened. Average miss is the typical gap between projection and result, in Sabotage points (lower is better). Rank match measures how well the projected order of players matched the real order, from 0 (random) to 1 (perfect).</p>
<div class="table-wrap plain"><table><thead><tr><th>Position</th><th class="num">Average miss, ours</th><th class="num">Season average</th><th class="num">Last 4 games</th><th class="num">Rank match, ours</th><th class="num">Season average</th><th class="num">Results inside range</th></tr></thead><tbody>
{"".join(rows)}
</tbody></table></div>
<p>The spread and total in the test are the lines nflverse records for each game. Live projections use the current lines, which can move before kickoff.</p>
<p>Each week we review the five biggest misses on the <a href="improvements.html">projection review page</a>, with what drove them and what we plan to test.</p>
<p>Forecasts come from <a href="https://open-meteo.com/">Open-Meteo.com</a>, licensed under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>
"""


METHOD_BODY = """
<article class="prose">
<p class="eyebrow">Scoring rules v{version}</p>
<h1>How Sabotage <span class="hl">scoring</span> works</h1>
<p class="lede">Most fantasy formats reward good football. This one rewards the plays that hurt a team: incompletions, sacks, turnovers, missed kicks, and defenses that give up points. Higher totals mean more sabotage.</p>

<h2>The scoring table</h2>
<h3>Offense: QB, RB, WR, TE</h3>
<div class="table-wrap plain"><table><thead><tr><th>Event</th><th class="num">Points</th></tr></thead><tbody>
{offense}
</tbody></table></div>
<p>A lost fumble earns both lines: {lost} points. A pick six earns both lines too: {six} points.</p>

<h3>Kickers</h3>
<div class="table-wrap plain"><table><thead><tr><th>Event</th><th class="num">Points</th></tr></thead><tbody>
{kicker}
</tbody></table></div>

<h3>Team defense</h3>
<div class="table-wrap plain"><table><thead><tr><th>Points allowed</th><th class="num">Points</th></tr></thead><tbody>
{defense}
</tbody></table></div>
<p>A shutout scores nothing. A defense that good was not sabotaging anyone.</p>

<h2>How each stat is counted</h2>
<p>Fumbles count for any offensive player, on any play where his team has the ball or he is returning a kick or punt. That includes a quarterback who drops or botches a snap. A lost fumble goes to the last offensive player who lost control of the ball. Fumbles by defensive players never count.</p>
<p>Field goal distance is the full kick distance: from the spot of the hold to the goalposts. It is the number you hear on the broadcast.</p>
<p>Blocked field goals and blocked extra points count as misses. A blocked 23-yard try scores the same as a missed 23-yard try.</p>
<p>Targets (passes thrown his way) are shown in the Stats view and game logs but score nothing. They show how often a team tries to get a player the ball. nflverse has no target counts for 2003 to 2008, so those seasons show a blank.</p>
<p>Rushing attempts include quarterback kneel-downs, because official NFL statistics record them as carries. Spikes to stop the clock count as incomplete passes for the same reason.</p>

<h2>Points allowed, and why it is not always the final score</h2>
<p>A defense is charged only for points it actually gave up. Points the other team scored against the offense do not count against the defense. We follow the same rule Yahoo uses, since Stars of Sabotage leagues are scored on Yahoo.</p>
<div class="table-wrap plain"><table><thead><tr><th>Opponent scores on</th><th>Counts against the defense?</th></tr></thead><tbody>
<tr><td>Offensive touchdowns and field goals</td><td>Yes</td></tr>
<tr><td>Kickoff and punt return touchdowns</td><td>Yes. Special teams belong to the defense unit</td></tr>
<tr><td>Every extra point and two-point conversion</td><td>Yes, even after a pick six</td></tr>
<tr><td>Interception return touchdowns (pick sixes)</td><td>No</td></tr>
<tr><td>Fumble return touchdowns</td><td>No</td></tr>
<tr><td>Blocked field goal return touchdowns</td><td>No</td></tr>
<tr><td>Safeties</td><td>No</td></tr>
<tr><td>Defensive two-point returns</td><td>No</td></tr>
</tbody></table></div>
<div class="example">
<p class="eyebrow">Example</p>
<p><strong>Arizona at the Giants, 2026 Week 4.</strong> The Giants scored 36. Six of those came on a pick six with 11 seconds left, and the game ended without an extra point try. Arizona's defense is charged with 36 minus 6, which is 30. That lands in the 28-34 bucket, so Arizona scores 35 Sabotage points for the week instead of 42.</p>
</div>
<p>The other big platforms draw the line in about the same place. All of them count kick and punt return touchdowns against the defense. ESPN leaves out pick sixes and fumble return touchdowns. CBS Sports leaves out points scored against the offense, naming pick sixes and safeties. Sleeper leaves out touchdowns the defense scores itself, and charges every extra point. The help pages for ESPN and Sleeper do not say how safeties are handled.</p>

<h2>Where the data comes from</h2>
<p>Game statistics come from <a href="https://github.com/nflverse/nflverse-data">nflverse</a>, published under the <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> license. We do not use any fantasy platform's data.</p>
<p>Scores update several times on game days and once each morning. The NFL issues stat corrections from Monday through Wednesday, so every week is marked provisional until 10 AM Eastern on the Thursday after its last game, then final.</p>

{projections}
<h2>Rule versions</h2>
<p>Every score on this site records the rule version that produced it. If the league changes its rules, past seasons are rescored under a new version, and the old version stays on record.</p>
<p>The archive goes back to 1999, the first season nflverse has play-by-play for. Every past season is scored under the current rules, including Yahoo's points-allowed rule, so a 2005 score means what it would mean today. Seasons before 2021 had 16 games, so compare per-game numbers across eras.</p>
</article>
"""


def _q(**kw) -> str:
    from urllib.parse import urlencode
    return "./?" + urlencode({k: v for k, v in kw.items() if v not in (None, "")})


def _holder_line(h: dict, scope: str, is_def: bool) -> str:
    when = f"{h['season']} Week {h['week']}" if scope == "game" else f"{h['season']} season"
    vs = f" vs {escape(h['opp'])}" if scope == "game" and h.get("opp") else ""
    team = "" if is_def else f" <span class=\"tm\">{escape(h['team'])}</span>"
    if scope == "game":
        link = _q(season=h["season"], **{"from": h["week"], "to": h["week"]}, pos="DEF" if is_def else None,
                  q=h["team"].lower() if is_def else h["name"])
    else:
        link = _q(season=h["season"], pos="DEF" if is_def else None, q=h["team"].lower() if is_def else h["name"])
    live = ' <span class="badge in_progress">Active season</span>' if h.get("current") else ""
    return f'<a href="{escape(link)}">{escape(h["name"])}</a>{team} <span class="when">{when}{vs}</span>{live}'


def supers_body(rec: dict) -> str:
    first, last = rec["first_season"], rec["last_season"]
    parts = [f"""
<section class="hero">
  <picture class="hero-art"><source srcset="assets/whoopsie-240.webp 240w, assets/whoopsie.webp 480w" sizes="(max-width: 720px) 120px, 168px" type="image/webp"><img src="assets/whoopsie-sm.png" alt="Sketch of a wide-eyed kid in a yellow beanie, mouth open in an O" width="240" height="267" fetchpriority="low"></picture>
  <div>
    <p class="eyebrow">Hall of shame, {first} to {last}</p>
    <h1>Super <span class="hl">Stars</span></h1>
    <p class="lede">The worst single game and the worst single season since {first} for every stat Sabotage scores. Every number is real. The commentary is ours.</p>
    <p class="weekline"><span>Seasons before 2021 had 16 games, so some season records had one fewer game to work with. Records update as the current season plays.</span></p>
  </div>
</section>"""]
    group_order = list(rec["groups"])
    for g in group_order:
        stats = [s for s in rec["stats"] if s["group"] == g]
        if not stats:
            continue
        parts.append(f'<section class="rec-group" aria-labelledby="g-{g.replace(" ", "-")}">'
                     f'<h2 id="g-{g.replace(" ", "-")}">{escape(rec["groups"][g])}</h2>')
        for s in stats:
            is_def = s["stat"] == "points_allowed"
            parts.append(f'<div class="rec-row"><h3 class="rec-stat">{escape(s["label"])}'
                         f'{f" <small>{s["per"]} Sabotage pts each</small>" if s["per"] else ""}</h3><div class="rec-cards">')
            for r in s["records"]:
                h0 = r["holders"][0]
                tied = ""
                if r["tied"] > 1:
                    others = "; ".join(_holder_line(h, r["scope"], is_def) for h in r["holders"][1:])
                    more = r["tied"] - len(r["holders"])
                    tied = (f'<p class="tied">Shared with {others}'
                            f'{f" and {more} more" if more > 0 else ""}.</p>')
                worth = (f'<span class="worth">{r["sabotage_pts"]:,} Sabotage pts</span>'
                         if r["sabotage_pts"] is not None and s["stat"] != "sabotage_pts" else "")
                notes = "".join(f'<p class="note">{escape(h["note"])}</p>' for h in r["holders"] if h.get("note"))
                label = "Single game" if r["scope"] == "game" else "Single season"
                al = r.get("alert")
                badge = (f'<span class="badge {"final" if al["official"] else "provisional"}">{escape(al["title"])}</span>'
                         if al else "")
                # While a record is pending, the alert text replaces the story (it carries the same
                # facts plus the correction deadline). Once official, the regular story returns.
                pending = al and not al["official"]
                body = (f'<p class="alert-note">{escape(al["text"])}</p>' if pending
                        else f'<p class="text">{escape(r["text"])}</p>')
                parts.append(f"""<article class="story rec{" alert" if al else ""}{" official" if al and al["official"] else ""}">
  <p class="label">{label} {badge}</p>
  <p class="big"><span class="num">{r["value"]:,}</span> <span class="unit">{escape(r["unit"])}</span>{worth}</p>
  <p class="holder">{_holder_line(h0, r["scope"], is_def)}</p>
  {body}
  {tied}{notes}
</article>""")
            parts.append("</div></div>")
        parts.append("</section>")
    parts.append('<p class="hint">Records use nflverse play-by-play, which can differ from an official box score by a play in rare cases. Known differences are noted on the record. Defensive points allowed follow the Yahoo rule on the <a href="method.html">scoring page</a>.</p>')
    return "\n".join(parts)


def _hash(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


PRIVACY_BODY = """
<article class="prose">
<p class="eyebrow">Effective November 15, 2026</p>
<h1>Privacy <span class="hl">policy</span></h1>
<p class="lede">Stars of Sabotage is run by Sudden Works LLC. This page covers starsofsabotage.com and the Stars of Sabotage accounts on Instagram, Facebook, X and Pinterest.</p>

<h2>What the website collects</h2>
<p>Nothing that identifies you. The site has no sign-up, no accounts, no forms, no ads and no analytics. It sets no cookies and stores nothing in your browser.</p>
<p>Our web host, Hostinger, keeps standard server logs when any page loads. A log line can include your IP address, browser type, the page requested and the time. We do not use those logs to track or profile visitors.</p>
<p>The Video page shows thumbnails served by YouTube (i.ytimg.com), so loading that page sends your IP address to YouTube. The YouTube player loads only after you press play, from the privacy-enhanced youtube-nocookie.com domain. From that point YouTube's own privacy policy applies.</p>

<h2>How we post to social media</h2>
<p>A program we run posts our own score cards to the Stars of Sabotage accounts on Instagram, Facebook and Pinterest through each platform's official API. On Pinterest it creates Pins and boards on the Stars of Sabotage account and reads that account's own profile and board list.</p>
<p>The program does not read, collect or store information about any other Pinterest, Instagram, Facebook or X user. It does not read your Pins, boards, followers or messages.</p>
<p>The access tokens that let the program post are stored as encrypted GitHub Actions secrets, which only the account owner can manage. They are used only to post to and manage our own accounts, and are never shared or sold.</p>

<h2>Sharing and selling</h2>
<p>We do not sell or share personal information.</p>

<h2>Children</h2>
<p>The site is a general audience sports stats site. We do not knowingly collect information from anyone, including children under 13.</p>

<h2>Changes</h2>
<p>If this policy changes, the new version will be posted here with a new effective date.</p>

<h2>Contact</h2>
<p>Questions about this policy: <a href="mailto:starsofsabotage@gmail.com">starsofsabotage@gmail.com</a>.</p>
</article>
"""

ABOUT_BODY = """
<article class="prose">
<p class="eyebrow">About the site</p>
<h1>About Stars of <span class="hl">Sabotage</span></h1>
<p class="lede">Stars of Sabotage ranks NFL players and team defenses by the plays that hurt their own team. Incompletions, sacks, fumbles, interceptions, missed kicks and points allowed all score. The most points wins.</p>

<h2>What you can do here</h2>
<p>The <a href="./">leaderboard</a> covers every regular season since 1999, by week or by year. You can <a href="compare.html">compare up to four players</a>, check <a href="matchups.html">this week's projections</a>, see <a href="depth.html">who is starting and who is hurt</a>, or read up on the <a href="super-stars.html">worst games and seasons on record</a>. The <a href="method.html">scoring page</a> lists every rule, so you can set up the same league yourself.</p>

<h2>Where the numbers come from</h2>
<p>Game statistics come from <a href="https://github.com/nflverse/nflverse-data">nflverse</a>. We compute the Sabotage points ourselves. They are not official NFL statistics.</p>

<h2>Who runs it</h2>
<p>Stars of Sabotage is run by Sudden Works LLC. The site is free and carries no ads. To report a wrong number or ask a question, use the <a href="contact.html">contact page</a>.</p>
</article>
"""

CONTACT_BODY = """
<article class="prose">
<p class="eyebrow">Get in touch</p>
<h1>Contact <span class="hl">us</span></h1>
<p class="lede">Email <a href="mailto:starsofsabotage@gmail.com">starsofsabotage@gmail.com</a>.</p>
<p>If a number looks wrong, include the player, the season and the week. Scores stay provisional until 10 AM Eastern on the Thursday after a week's last game, because the NFL issues stat corrections through Wednesday.</p>
<p>We are also on <a href="https://www.instagram.com/starsofsabotage/">Instagram</a>, <a href="https://www.facebook.com/starsofsabotage">Facebook</a>, <a href="https://x.com/starsofsabotage">X</a> and <a href="https://www.pinterest.com/starsofsabotage/">Pinterest</a>.</p>
</article>
"""

CALLBACK_BODY = """
<article class="prose">
<p class="eyebrow">Pinterest connection</p>
<h1>Pinterest <span class="hl">connected</span></h1>
<p class="lede" id="cb-msg">Reading the reply from Pinterest.</p>
<p><code id="cb-code" style="font-size:18px;word-break:break-all"></code></p>
<p><button type="button" id="cb-copy" class="btn" hidden>Copy code</button></p>
<p class="hint">This code works once and expires within minutes. It is useless without the app secret, which never leaves our build system.</p>
</article>
<script>
(() => {
  const q = new URLSearchParams(location.search), code = q.get("code"), err = q.get("error");
  const msg = document.getElementById("cb-msg"), box = document.getElementById("cb-code"), btn = document.getElementById("cb-copy");
  if (err) { msg.textContent = "Pinterest said no: " + err + ". Start the connection again."; return; }
  if (!code) { msg.textContent = "No code in this link. Start the connection from the Pinterest workflow."; return; }
  msg.textContent = "Copy this code into the Pinterest workflow (connect action) to finish.";
  box.textContent = code; btn.hidden = false;
  btn.addEventListener("click", () => navigator.clipboard.writeText(code).then(() => { btn.textContent = "Copied"; }, () => {
    const r = document.createRange(); r.selectNodeContents(box); const s = getSelection(); s.removeAllRanges(); s.addRange(r);
  }));
})();
</script>
"""


HTACCESS = """# Written by pipeline/site_build.py
# Pages revalidate every visit; data refreshes within 5 minutes; versioned assets cache long.
<IfModule mod_headers.c>
  <FilesMatch "\\.(html|xml)$">
    Header set Cache-Control "no-cache"
  </FilesMatch>
  <FilesMatch "\\.(json)$">
    Header set Cache-Control "public, max-age=300"
  </FilesMatch>
  <FilesMatch "\\.(js|css|woff2|png|webp|jpg|ico)$">
    Header set Cache-Control "public, max-age=2592000"
  </FilesMatch>
  <FilesMatch "\\.(md|txt)$">
    Header set Cache-Control "no-cache"
  </FilesMatch>
  # The same address can answer in HTML or Markdown, so caches must keep them apart.
  <FilesMatch "\\.(html|md)$">
    Header merge Vary Accept
  </FilesMatch>
  <FilesMatch "^index\\.(html|md)$">
    Header add Link "</llms.txt>; rel=\\"describedby\\"; type=\\"text/plain\\""
    Header add Link "</index.md>; rel=\\"alternate\\"; type=\\"text/markdown\\""
    Header add Link "</sitemap.xml>; rel=\\"sitemap\\"; type=\\"application/xml\\""
  </FilesMatch>
</IfModule>
<IfModule mod_mime.c>
  AddType text/markdown .md
  AddCharset UTF-8 .md .txt
</IfModule>
# One address per page: www goes to the bare domain for good, path and query kept. The host is
# spelled out so a local or preview copy never redirects. /.well-known/ stays put for certificate checks.
<IfModule mod_rewrite.c>
  RewriteEngine On
  RewriteCond %{HTTP_HOST} ^www\\.starsofsabotage\\.com\\.?(:[0-9]+)?$ [NC]
  RewriteCond %{REQUEST_URI} !^/\\.well-known/
  RewriteRule ^ https://starsofsabotage.com%{REQUEST_URI} [R=301,L]
</IfModule>
# A client that asks for text/markdown gets the Markdown copy of a page. Addresses with
# a query string (a chosen season or player) stay HTML, since the copy covers one view.
<IfModule mod_rewrite.c>
  RewriteEngine On
  RewriteCond %{HTTP_ACCEPT} text/markdown [NC]
  RewriteCond %{QUERY_STRING} ^$
  RewriteCond %{DOCUMENT_ROOT}/index.md -f
  RewriteRule ^$ index.md [L]
  RewriteCond %{HTTP_ACCEPT} text/markdown [NC]
  RewriteCond %{QUERY_STRING} ^$
  RewriteCond %{DOCUMENT_ROOT}/$1.md -f
  RewriteRule ^([a-z-]+)\\.html$ $1.md [L]
</IfModule>
"""


def _boot_tags(boot: dict | None) -> tuple[str, str]:
    """Inline meta + season list, and preload the current season's data so the
    browser fetches it in parallel with the script instead of after it."""
    if not boot:
        return "", ""
    import json
    m = boot["meta"]
    payload = json.dumps(boot, separators=(",", ":")).replace("</", "<\\/")
    pre = "".join(f'<link rel="preload" href="data/{n}-{m["season"]}.json?v={m["data_hash"]}" as="fetch" crossorigin>\n'
                  for n in ("scores", "defense"))
    return pre, f'<script id="boot" type="application/json">{payload}</script>\n'


def build(out: Path, noindex: bool = True, records: dict | None = None, boot: dict | None = None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SITE / "assets", out / "assets", dirs_exist_ok=True)
    shutil.copy2(SITE / "favicon.ico", out / "favicon.ico")
    (out / ".htaccess").write_text(HTACCESS)
    # Version tags: a new release can never pair new HTML with an old cached script.
    # Leaf modules first, then modules that import them get rewritten and hashed.
    a = out / "assets"
    v = {"css": _hash(a / "styles.css")}
    # In dependency order: each module's imports are already hashed when it is rewritten.
    for mod in ("foot", "common", "webmcp", "stats", "avail", "app", "player", "defenses", "compare", "videos", "matchups",
                "improvements", "depth"):
        src = (a / f"{mod}.js").read_text()
        for dep in [d for d in v if d != "css"]:
            src = src.replace(f'from "./{dep}.js"', f'from "./{dep}.js?v={v[dep]}"')
        (a / f"{mod}.js").write_text(src)
        v[mod] = _hash(a / f"{mod}.js")

    def tag(html: str) -> str:
        html = html.replace('href="assets/styles.css"', f'href="assets/styles.css?v={v["css"]}"')
        for mod in ("foot", "common", "webmcp", "app", "player", "defenses", "compare", "videos", "matchups", "improvements", "depth"):
            html = html.replace(f'src="assets/{mod}.js"', f'src="assets/{mod}.js?v={v[mod]}"')
        return html
    import json
    version = escape(load_config()["version"])
    if boot is None:
        mp, sp = out / "data" / "meta.json", out / "data" / "seasons.json"
        if mp.exists() and sp.exists():
            boot = {"meta": json.loads(mp.read_text()), "seasons": json.loads(sp.read_text())}
    dv = (boot or {}).get("meta", {}).get("data_hash", "")
    pre, boot_tag = _boot_tags(boot)
    page = lambda title, body, key, script, file="": tag(layout(
        title, body, page=key, noindex=noindex, dv=dv, file=file, meta=(boot or {}).get("meta"),
        scripts=f'<script type="module" src="assets/{script}.js"></script>' if script else ""))

    home = page("Stars of Sabotage | Sabotage fantasy football leaderboard",
                BOARD_BODY.replace("{version}", version).replace("__BIG_SEARCH__", BIG_SEARCH), "board", "app", "index.html")
    home = home.replace("</script>\n<script type=\"module\" src=\"assets/app.js", "</script>\n" + boot_tag
                        + "<script type=\"module\" src=\"assets/app.js", 1)
    home = home.replace('<link rel="stylesheet"', pre + f'<link rel="modulepreload" href="assets/foot.js?v={v["foot"]}">\n'
                        + '<link rel="stylesheet"', 1)
    (out / "index.html").write_text(home)
    if records is None:
        rp = out / "data" / "records.json"
        records = json.loads(rp.read_text()) if rp.exists() else None
    if records:
        (out / "super-stars.html").write_text(page("Super Stars | Stars of Sabotage", supers_body(records), "supers", "foot", "super-stars.html"))
    (out / "method.html").write_text(page("How Sabotage scoring works | Stars of Sabotage", method_body(), "method", "foot", "method.html"))
    (out / "player.html").write_text(page("Player | Stars of Sabotage", PLAYER_BODY, "player", "player", "player.html"))
    (out / "defenses.html").write_text(page("Defenses | Stars of Sabotage", DEFENSES_BODY, "defenses", "defenses", "defenses.html"))
    (out / "compare.html").write_text(page("Compare players | Stars of Sabotage", COMPARE_BODY, "compare", "compare", "compare.html"))
    (out / "matchups.html").write_text(page("Matchups and projections | Stars of Sabotage", MATCHUPS_BODY, "matchups", "matchups", "matchups.html"))
    (out / "improvements.html").write_text(page("Projection review | Stars of Sabotage", IMPROVE_BODY, "matchups", "improvements", "improvements.html"))
    (out / "depth.html").write_text(page("Depth charts | Stars of Sabotage", DEPTH_BODY, "depth", "depth", "depth.html"))
    (out / "video.html").write_text(page("Reel Good Sabotage | Stars of Sabotage", VIDEO_BODY, "video", "videos", "video.html"))
    (out / "privacy.html").write_text(page("Privacy policy | Stars of Sabotage", PRIVACY_BODY, "privacy", "foot", "privacy.html"))
    (out / "about.html").write_text(page("About | Stars of Sabotage", ABOUT_BODY, "about", "foot", "about.html"))
    (out / "contact.html").write_text(page("Contact | Stars of Sabotage", CONTACT_BODY, "contact", "foot", "contact.html"))
    cb = page("Pinterest connection | Stars of Sabotage", CALLBACK_BODY, "callback", "")
    if 'name="robots"' not in cb:
        cb = cb.replace("<title>", '<meta name="robots" content="noindex">\n<title>', 1)
    (out / "pinterest-callback.html").write_text(cb)
    agents.write(out, (boot or {}).get("meta"))


if __name__ == "__main__":
    import sys
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "dist"))
