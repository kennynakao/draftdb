#!/usr/bin/env python3
"""Render the historical replay in data/team_cards.json as accessible static HTML.

    python3 tools/build_team_pages.py
    python3 tools/build_team_pages.py --data data/team_cards.mock.json --out tools/_preview --asset-prefix ../../
"""
import argparse
import csv
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from collections import Counter
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[1]
YEARS = tuple(range(2019, 2026))
REPO = "https://github.com/kennynakao/draftdb/blob/main/"
# Display colors keep the primary on paper legible and preserve the accent on navy.
PALETTES = {
    "ATL": ("#bd2536", "#ffce4a"), "BOS": ("#006634", "#83dfa7"),
    "BKN": ("#191d23", "#d4dee9"), "CHA": ("#291965", "#42c7cd"),
    "CHI": ("#bd1539", "#f599a5"), "CLE": ("#790039", "#ffbc55"),
    "DAL": ("#0053ac", "#7bcafa"), "DEN": ("#152956", "#fbc24f"),
    "DET": ("#c02038", "#8ebcff"), "GSW": ("#20479c", "#ffce48"),
    "HOU": ("#bd143e", "#f097ae"), "IND": ("#14345b", "#ffc54d"),
    "LAC": ("#13316a", "#ff7d87"), "LAL": ("#552583", "#fdb927"),
    "MEM": ("#3a5186", "#a3c4ec"), "MIA": ("#92002e", "#ffbd5f"),
    "MIL": ("#00471b", "#e7d8ab"), "MIN": ("#153559", "#9ae35c"),
    "NOP": ("#162940", "#f2c574"), "NYK": ("#005ba1", "#ff9e49"),
    "OKC": ("#00629a", "#ff8d54"), "ORL": ("#00629e", "#89caff"),
    "PHI": ("#005996", "#ff8a93"), "PHX": ("#342071", "#ff973d"),
    "POR": ("#bd243a", "#ff8087"), "SAC": ("#562b85", "#c3aae8"),
    "SAS": ("#1d2837", "#c4ced4"), "TOR": ("#bc1331", "#ff878d"),
    "UTA": ("#16294a", "#ffef56"), "WAS": ("#133861", "#ff7b8e"),
}
EAST = set("ATL BOS BKN CHA CHI CLE DET IND MIA MIL NYK ORL PHI TOR WAS".split())
ARROW = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 12h17m-7-7 7 7-7 7"/></svg>'
DOWN = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m6 9 6 6 6-6"/></svg>'
SEARCH = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="10" cy="10" r="6.5"/><path d="m15 15 6 6"/></svg>'
CLOSE = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m5 5 14 14M5 19 19 5"/></svg>'
COURT = '''<svg class="rp-court" viewBox="0 0 500 300" preserveAspectRatio="xMaxYMid slice" fill="none" stroke="currentColor" stroke-width="1.2" aria-hidden="true">
<g transform="translate(80 0)"><path d="M420 25h-78a164 164 0 0 0 0 250h78M420 96H290v108h130M398 126v48m-23-24h23"/><circle cx="290" cy="150" r="41"/><circle cx="373" cy="150" r="8"/><path d="M373 118a32 32 0 0 0 0 64m-215-204v390M158 108a42 42 0 0 0 0 84"/></g>
</svg>'''


def esc(x):
    return html.escape(str(x), quote=True) if x is not None and str(x).strip() else "—"


def decimal(x, places=1):
    if x is None:
        return "—"
    target = Decimal(10) ** -places
    x = Decimal(str(x)).quantize(target)
    value = format(abs(x) if not x else x, f",.{places}f")
    return value.replace("-", "−")


def distance(a, b):
    return decimal(abs(Decimal(str(a)) - Decimal(str(b))))


def team_parts(team):
    name = team["name"]
    n = 2 if name.endswith("Trail Blazers") else 1
    parts = name.split()
    return esc(" ".join(parts[:-n])), esc(" ".join(parts[-n:]))


def conference(team):
    return "East" if team["abbr"] in EAST else "West"


def help_btn(k, label):
    return f'<button class="info-btn" type="button" data-help="{k}" aria-label="{esc(label)}" aria-haspopup="dialog">?</button>'


def help_text(k, label):
    return f'<button class="rp-help" type="button" data-help="{k}" aria-haspopup="dialog">{esc(label)}</button>'


def emblem(team):
    ab = esc(team["abbr"])
    return f'''<svg viewBox="0 0 80 80" class="rp-emblem" aria-hidden="true">
<path fill="var(--rp-club)" d="M4 9 40 2l36 7v38Q72 63 40 78 8 63 4 47Z"/>
<path fill="none" stroke="var(--rp-trim)" stroke-width="2.2" d="M9 13 40 7l31 6v33Q67 61 40 72 13 61 9 46Z"/>
<path fill="none" stroke="var(--rp-trim)" stroke-width="3" d="M26 19h28M26 53h28M33 60h14"/>
<text x="40" y="46" text-anchor="middle" fill="white" font-family="Barlow Condensed,Arial,sans-serif" font-weight="800" font-size="26" textLength="50" lengthAdjust="spacingAndGlyphs">{ab}</text></svg>'''


def palette(team):
    dark, light = PALETTES[team["abbr"]]
    return f'--rp-club:{dark};--rp-trim:{light}'


def navigation(teams, team=None):
    if team is None:
        return '<div class="rp-path"><a href="@ROOT@index.html">Home</a><span>/</span>Teams</div>'
    opts = ''.join(f'<option value="{esc(t["slug"])}.html"{" selected" if team==t else ""}>{esc(t["name"])}</option>' for t in teams)
    return f'''<div class="rp-path"><a href="index.html">All teams</a><span>/</span>{esc(team["abbr"])}
<label class="rp-swap rp-js">Switch team {DOWN}<select aria-label="Switch team" data-switch>{opts}</select></label></div>'''


def cumulative(teams):
    keys = ("n_picks", "n_cards", "model_better", "team_better", "ties", "slot_value_total",
            "team_better_agreed", "team_better_miss", "team_better_negwar", "war_model_total_pos",
            "war_actual_total_pos", "open_pool_undrafted_picks", "open_pool_war_total", "open_pool_cards",
            "war_actual_total", "war_model_total")
    summaries = [t["summary"] for t in teams]
    out = {k: round(sum(s[k] for s in summaries), 1) for k in keys if all(k in s for s in summaries)}
    out["first_round_only"] = {k: round(sum(s["first_round_only"][k] for s in summaries), 1)
                               for k in summaries[0]["first_round_only"]}
    return out


def bar_geometry(a, b):
    lo, hi = min(a, b, 0), max(a, b, 0)
    width = (hi - lo) or 1
    base = -lo / width * 100
    return base, [(min(base, (n - lo) / width * 100), abs(n / width * 100)) for n in [a, b]]


def scoreboard(s, label):
    a, b = s["war_actual_total"], s["war_model_total"]
    first = s["first_round_only"]
    choices = [
        ("All rounds", a, b, f'{s["n_cards"]} matched slots across the 2019–25 drafts. Higher WAR means more wins added.'),
        ("First round", first["war_actual_total"], first["war_model_total"],
         f'First-round results • Team wins {first["team_better"]} • DraftDB wins {first["model_better"]}. Ties are included in total WAR.'),
    ]
    if s.get("open_pool_cards") == s["n_cards"]:
        choices.append(("Open pool", a, s["open_pool_war_total"],
                        f'A separate replay includes undrafted players. The model took them at {s["open_pool_undrafted_picks"]} of these {s["n_cards"]} slots.'))
    if "war_actual_total_pos" in s:
        choices.append(("Floor at 0", s["war_actual_total_pos"], s["war_model_total_pos"],
                        "Here every negative WAR counts as zero. This shows how much below-replacement seasons affect the gap."))
    switches = ''.join(f'<button type="button" data-compare data-open-pool="{str(name == "Open pool").lower()}" data-team="{x}" data-model="{y}" data-note="{esc(note)}" aria-pressed="{str(i==0).lower()}">{name}</button>' for i,(name,x,y,note) in enumerate(choices))
    zero, bars = bar_geometry(a,b)
    def row(text, value, ix):
        left, length = bars[ix]
        return f'''<div class="rp-bar"><div><span>{text}</span><b>{decimal(value)}</b></div><div class="rp-track" style="--rp-zero:{zero:.4f}%"><i style="left:{left:.4f}%;width:{length:.4f}%;transform-origin:{"right" if value<0 else "left"}"></i></div></div>'''
    return f'''<section class="rp-score" aria-label="WAR comparison">
{COURT}<div class="rp-kicker">Wins above replacement {help_btn('war','What is WAR?')}</div>
<div class="rp-bars" aria-live="polite" aria-atomic="true">{row(label, a, 0)}{row('DraftDB picks', b, 1)}
<p class="rp-note">{esc(choices[0][3])}</p></div>
<div class="rp-modes rp-js" role="group" aria-label="Choose a comparison">{switches}</div></section>'''


def score_strip(s, club):
    a,m,even = s['team_better'],s['model_better'],s['ties']
    n = s['n_cards']
    segments = ''.join(f'<i style="flex:{count}"></i>' for count in (a, m, even))
    return f'''<div class="rp-strip">
<div><span class="rp-meta">Total picks</span><strong>{s["n_picks"]}</strong></div>
<div><span class="rp-meta">Matched slots {help_btn("replay","How does the replay assign players?")}</span><strong>{n}</strong></div>
<div class="rp-record"><span class="rp-meta">Who won each pick?</span>
<div class="rp-result"><span>{club} <b>{a}</b></span><span>DraftDB <b>{m}</b></span><span>Ties <b>{even}</b></span></div>
<div aria-hidden="true">{segments}</div></div>
<div><span class="rp-meta">Slot value {help_btn("slot","How is slot value estimated?")}</span><strong>{decimal(s.get("slot_value_total"))} <small>WAR</small></strong></div></div>'''


def hero(teams, team=None):
    if team:
        s = team["summary"]
        city,nick = team_parts(team)
        club = esc(team['abbr'])
        headline = f'<h1 class="rp-name{" rp-long" if len(nick)>10 else ""}"><span>{city}</span> {nick}</h1>'
        intro = f'<div class="rp-id">{emblem(team)}<div class="rp-kicker">{conference(team)}ern Conference<br>2019–2025 drafts</div></div>'
        a,b = s["war_actual_total"], s["war_model_total"]
        winner = ("The " + nick) if a>b else "DraftDB"
        message = (f'{winner} led by <b>{distance(a,b)} WAR</b> across {s["n_cards"]} matched picks.' if a!=b else
                   f'Both sides earned the same total WAR across {s["n_cards"]} matched picks.')
        message += ' See who each side chose when the team was on the clock.'
        label = club + " picks"
    else:
        s = cumulative(teams)
        headline = '<h1 class="rp-name">Team <em>replays</em></h1>'
        intro = f'<div class="rp-kicker"><i></i>{len(teams)} teams &nbsp; / &nbsp; 2019–2025 drafts</div>'
        club = "Teams"
        message = 'What if every team followed the same draft board? Compare the real picks with DraftDB’s choices, one slot at a time.'
        label = "Team picks"
    return f'''{navigation(teams, team)}
<div class="rp-hero"><div class="rp-intro">{intro}{headline}
<p>{message}</p>
<div class="rp-links">{help_text("replay","How the replay works")} {help_text("war","What is WAR?")}</div></div>
{scoreboard(s,label)}</div>
{score_strip(s,club)}'''


def field(label, value):
    return f'<div><dt>{label}</dt><dd>{value}</dd></div>'


def player(p, year, model=False):
    who = "DraftDB pick" if model else "Team pick"
    if not p:
        return f'<section><div class="rp-meta">{who}</div><h3>No entry</h3><p>The replay reached the end of its ranked list before this selection.</p></section>'
    rank = f'#{p["model_rank"]}' if p.get("model_rank") else "Unranked"
    club = field("College or club",esc(p['org']))
    stats = field(f'{year} model rank',rank)+field("Seasons scored",esc(p.get('seasons_scored')))
    if model:
        draft = f'#{p["actual_pick"]} · {esc(p["drafted_by"])}' if p.get("actual_pick") else "—"
        bottom = field("Real selection",draft)
    elif p.get("pid") is None:
        bottom = field("Data gap","No outcome record. The source assigns 0 WAR.")
    elif p.get("games") is not None:
        bottom = field("NBA playing time",f'{decimal(p["games"],0)} games · {decimal(p.get("minutes"),0)} min')
    else:
        bottom = ''
    return f'''<section><div class="rp-meta">{who}</div><h3>{esc(p['name'])}</h3>
<div class="rp-tally">{decimal(p["war"])} <small>WAR</small></div><dl>{club}{stats}{bottom}</dl></section>'''


def outcome(p):
    other = p.get("model_choice")
    if not other:
        return 'Team only', 'No model pick', 'This slot is excluded from the matched totals because there was no model pick.'
    a = p['actual']
    if p['verdict']=='tie':
        if a['pid'] is not None and a['pid']==other['pid']:
            return 'Same pick','Same pick','Both sides chose the same player.'
        return 'Tie','Tie','The two players finished within 0.05 WAR of each other.'
    gap = decimal(abs(p['delta_war']))
    side = 'Team' if p["verdict"]=='team' else 'DraftDB'
    reason = ''
    if p.get('loss_reason')=='agreed_taken_earlier':
        reason += ' The model also rated the team’s player highly. Another team had already taken him in the replay.'
    elif p.get('loss_reason')=='model_miss_negwar':
        reason += ' The model ranked the team’s player lower. Its own pick finished below replacement level.'
    elif p.get('loss_reason')=='model_miss':
        reason += ' The model ranked the team’s choice lower than this draft position.'
    elif other.get("actual_pick") and other['actual_pick'] < p['pick']:
        reason += ' The model’s player went earlier in the real draft. He was still available in the simulated order.'
    if not reason:
        reason = f'{esc((a if p["verdict"]=="team" else other)["name"])} recorded more wins above replacement over the seasons scored.'
    return f'{side} +{gap}',f'{side} +{gap} WAR',reason.strip()


def extra(p):
    hindsight, extra_pool = p.get('best_hindsight'),p.get('open_pool_choice')
    text = ''
    if hindsight:
        h = hindsight
        text += f'''<div><div class="rp-meta">Best later pick in hindsight</div><b>{esc(h["name"])} · {decimal(h["war"])} WAR</b>
<p>{esc(h["drafted_by"])} picked him at #{h["actual_pick"]}. He recorded the most WAR among players taken later in the real draft.</p></div>'''
    if extra_pool:
        q = extra_pool
        status = f'He went #{q["actual_pick"]} in the real draft.' if q.get('actual_pick') else 'He went undrafted.'
        text += f'''<div><div class="rp-meta">Open-pool replay</div><b>{esc(q["name"])} · {decimal(q["war"])} WAR</b>
<p>A separate model can also take undrafted players. {status}</p></div>'''
    return f'<div class="rp-other">{text}</div>' if text else ''


def render_pick(p, year):
    a,b = p['actual'], p.get('model_choice')
    decision = p['verdict'] if b else "none"
    brief, full, why = outcome(p)
    slot = f'Round {p["round"]} · Pick {p["pick"]}'
    title = f'{year} draft · {slot}'
    value = f' · Slot value {decimal(p["slot_value"],2)} WAR' if p.get('slot_value') is not None else ''
    def summary_player(q,who):
        return f'<span class="rp-summary-player"><span><small>{who}</small>{esc(q["name"]) if q else "No model pick"}</span><b>{decimal(q["war"]) if q else "—"}</b></span>'
    return f'''<article id="p{year}-{p["pick"]}" data-filter-record data-round="{p['round']}" data-result="{decision}" data-year="{year}" class="rp-pick">
<details><summary>
<span class="rp-slot"><b>#{p['pick']}</b> <small>Rd {p['round']}</small></span>
{summary_player(a,"Team")}{summary_player(b,"DraftDB")}
<span class="rp-edge">{brief}</span><span class="rp-open">{ARROW}</span></summary>
<div class="rp-detail">
<div class="rp-meta">{title}{value}</div>
<div class="rp-versus">{player(a,year)}{player(b,year,True)}</div>
<div class="rp-why"><b>{full}</b><p>{why}</p></div>
{extra(p)}
<p class="rp-fine">WAR estimates wins above replacement in the seasons scored. The gap uses unrounded totals. Model rank is the order within this draft. The team shown held the slot when the selection was announced.</p>
</div></details></article>'''


def year_group(d, audit):
    y = d['year']
    rows = d["picks"]
    cards = [r for r in rows if r["model_choice"]]
    if cards:
        def total(side):
            return decimal(sum(Decimal(str(audit.get((y,c['pick']),{}).get(side+'_war',c['actual' if side=='actual' else 'model_choice']['war']))) for c in cards))
        desc = f'Team {total("actual")} · DraftDB {total("model")} WAR'
    else:
        desc = 'No matched slots' if rows else 'No picks'
    content = ''.join(render_pick(p,y) for p in rows)
    titles = '''<div class="rp-colheads rp-meta" aria-hidden="true"><span>Pick</span><span>Team selection <i>WAR</i></span><span>DraftDB selection <i>WAR</i></span><span>Edge</span></div>''' if rows else ''
    return f'''<section class="rp-year" id="y{y}" aria-labelledby="y{y}-h">
<div class="rp-year-head"><h3 id="y{y}-h">{y} <span>draft</span></h3><span>{desc}</span></div>
{titles}{content}</section>'''


def search_box(label):
    return f'<label class="rp-search">{SEARCH}<input type="search" aria-label="{label}" placeholder="{label}" autocomplete="off"></label>'


def selector(label,key,options):
    opts = ''.join(f'<option value="{esc(value) if value else ""}">{esc(name)}</option>' for value,name in options)
    return f'<label class="rp-select"><select aria-label="{label}" data-filter="{key}">{opts}</select>{DOWN}</label>'


def pick_list(t,audit):
    lookup = {d["year"]: d for d in t["drafts"]}
    years = [lookup.get(y, {"year": y, "picks": []}) for y in reversed(YEARS)]
    buttons = ''.join(f'<a href="#y{d["year"]}"{" class=rp-empty" if not d["picks"] else ""}>{d["year"]}</a>' for d in years)
    yr = selector('Draft year','year',[('', 'All years')] + [(str(d['year']),d['year']) for d in years])
    rd = selector('Draft round','round',[('', 'Both rounds'),('1','Round 1'),('2','Round 2')])
    choices = [('team','Team ahead'),('model','DraftDB ahead'),('tie','Ties'),('none','Team only')]
    present = {p['verdict'] if p["model_choice"] else 'none' for d in years for p in d['picks']}
    filt = selector('Pick result','result',[('', 'All results')]+[i for i in choices if i[0] in present])
    return f'''<section class="rp-browser" aria-labelledby="picks-h"><div class="rp-browser-top">
<h2 id="picks-h">Pick by pick</h2><nav aria-label="Jump to a draft" class="rp-years">{buttons}</nav></div>
<div class="rp-filters rp-js">{search_box('Find a player')}{yr}{rd}{filt}</div>
<div class="rp-sub"><span data-count role="status">{t['summary']['n_picks']} picks</span><button type="button" class="rp-help" data-reset hidden>Clear filters</button>
<span>Open a pick for stats and alternatives.</span></div>
<div class="rp-no-results" hidden>No matching picks. Clear the filters or try another player.</div>
{''.join(year_group(d,audit) for d in years)}</section>
<dialog id="rp-dialog" class="rp-dialog" aria-labelledby="rp-modal-heading">
<div class="rp-modal-head"><h2 id="rp-modal-heading">Pick details</h2><button type="button" data-close aria-label="Close pick details" autofocus>{CLOSE}</button></div>
<div class="rp-modal-content"></div>
<div class="rp-modal-foot"><button type="button" data-move="-1">{ARROW} Previous pick</button>
<span class="rp-meta" data-place aria-live="polite"></span>
<button type="button" data-move="1">Next pick {ARROW}</button></div>
</dialog>'''


def directory(teams):
    conf = selector('Conference','conf',[('', 'Both conferences'),('East','Eastern'),('West','Western')])
    lo,hi = min(0,*(t["summary"][k] for t in teams for k in ("war_actual_total","war_model_total"))),max(1,*(t["summary"][k] for t in teams for k in ("war_actual_total","war_model_total")))
    zero = -lo/(hi-lo)*100
    def team_row(t):
        s=t["summary"]
        a,b=s['war_actual_total'],s['war_model_total']
        vals = (("team",a),("model",b))
        bars = ''.join(f'<i style="left:{min(zero,(n-lo)/(hi-lo)*100):.3f}%;width:{abs(n)/(hi-lo)*100:.3f}%;transform-origin:{"right" if n<0 else "left"}"></i>' for _,n in vals)
        return f'''<li data-filter-record data-conf="{conference(t)}" data-name="{esc(t['name'])}" data-record="{s["n_cards"]}" data-team="{a}" data-model="{b}" data-edge="{a-b}" style="{palette(t)}">
<a href="{esc(t['slug'])}.html">
<span class="rp-team">{emblem(t)}<span>{esc(t["name"])}<small>{conference(t)} · {s["n_cards"]} matched</small></span></span>
<span class="rp-team-fig">{decimal(a)}</span><span class="rp-team-fig">{decimal(b)}</span>
<span class="rp-contrast" style="--rp-zero:{zero:.3f}%" aria-hidden="true">{bars}</span>
<span class="rp-wins">{s['team_better']} <span>/</span> {s['model_better']} <span>/</span> {s['ties']}</span>
<span class="rp-open">{ARROW}</span></a></li>'''
    sort = selector("Sort teams","sort",[("name","Team name"),("team","Most team WAR"),("model","Most DraftDB WAR"),("edge","Team WAR lead"),("deficit","DraftDB WAR lead"),("record","Most matched picks")])
    return f'''<section class="rp-browser rp-directory" aria-labelledby="list-h">
<div class="rp-browser-top"><h2 id="list-h">Find a team</h2>{help_text("slot","Why draft position matters")}</div>
<div class="rp-filters rp-js">{search_box("Search team or city")}{conf}{sort}</div>
<div class="rp-sub"><span role="status" data-count>{len(teams)} teams</span><button type="button" class="rp-help" data-reset hidden>Clear filters</button>
<span>Results show team wins, DraftDB wins and ties.</span></div>
<div class="rp-no-results" hidden>No matching teams. Try a city, nickname or team abbreviation.</div>
<div class="rp-directory-label rp-meta"><span>Team</span><span>Team WAR</span><span>DraftDB WAR</span><span><i></i> Team &nbsp; <i></i> DraftDB</span><span>Results</span></div>
<ul class="rp-clubs">{''.join(team_row(t) for t in teams)}</ul></section>'''


def learn(data,s,league):
    missed = s["n_picks"]-s["n_cards"]
    reasons = ''
    if 'team_better_agreed' in s:
        reasons = f'''<details><summary>Why did the team win {s["team_better"]} {"comparison" if s["team_better"]==1 else "comparisons"}? {DOWN}</summary>
<p>At {s["team_better_agreed"]} of those slots, a different team had already selected the real pick in the replay. At {s["team_better_negwar"]} more, DraftDB ranked the real pick lower and chose someone with negative WAR. That leaves {s["team_better_miss"]} other misses.</p></details>'''
    extra = 'League totals add each team’s published totals. ' if league else ''
    return f'''<section class="rp-learn" id="how" aria-labelledby="how-h">
<div><div class="rp-kicker">Field guide</div><h2 id="how-h">Reading the results</h2>
<p>Team credit follows the announced selection. Trades can change where a player actually suited up.</p>
<div class="rp-links">{help_text("rank","Model rank")}{help_text("pool","Open pool")}{help_text("horizon","Seasons scored")}</div></div>
<div class="rp-faq" id="honest">
<details><summary>Who was still available? {DOWN}</summary><p>The replay starts from the top of the draft. At each slot it gives the team the highest-ranked player still on DraftDB’s list, then removes that player. Someone who went earlier in real life can still be available here. Each player goes once per replay.</p></details>
<details><summary>Which picks count toward the totals? {DOWN}</summary><p>Both sides use the same {s["n_cards"]} matched slots. {str(missed)+" additional picks had no remaining player on the model board." if missed else "Every selection had a model pick."} A tie means the gap was at most 0.05 WAR. {extra}Totals and gaps can differ slightly from the displayed numbers because of rounding.</p></details>
{reasons}
<details><summary>What does a zero mean? {DOWN}</summary><p>A zero can mean a player contributed at replacement level, never played or had no outcome record. Missing records appear with a note in the pick details. WAR covers up to five seasons. Players drafted in 2022–25 have shorter windows, so compare players within the same draft.</p></details>
<details><summary>What did the model use? {DOWN}</summary><p>This snapshot uses the {esc(data["boards_used"])} board. It ranks drafted players using college and international results, measurements, scouting grades and mock rankings. The open-pool replay uses a separate strict board with more eligible players, including undrafted prospects.</p><p>On the published 2020–25 expanding test, average rank correlation was 0.506 for DraftDB and 0.240 for draft order. The strict 2019–25 test scored 0.418 and 0.263. These scores describe the full ranking. Pick wins measure something different.</p>
<p>{help_text('correlation','Rank correlation')} · {help_text('expanding','Expanding board')} · {help_text('strict','Strict board')}</p>
<p>Model recipe · {esc(data["model"]["label"])}</p></details>
</div></section>
<div class="rp-source"><span>Snapshot · {esc(data["generated"])}</span><a href="{REPO}data/team_cards.json">Pick data ↗</a>
<a href="{REPO}model/CURRENT_MODEL.json">Model settings ↗</a><a href="{REPO}docs/METRICS.md">Scoring guide ↗</a></div>'''


def shell(out, name, prefix):
    blocks = []
    for key in ('HEADER','FOOTER'):
        block='<!--'+key+'-->'
        for p in (out/name,out/'index.html',ROOT/'teams'/name,ROOT/'teams/index.html'):
            if p.exists():
                match=re.search(rf'<!--{key}-->(.*?)<!--/{key}-->',p.read_text(encoding='utf-8'),re.S)
                if match:
                    block=match.group()
                    if prefix!='../' and p.parent==ROOT/'teams':
                        block=block.replace('="../',f'="{prefix}')
                    break
        blocks.append(block)
    return blocks


def render(data,t,audit,blocks,prefix):
    teams=data['teams']
    title=esc(t['name'])+' draft history' if t else 'Team draft replays'
    body=(pick_list(t,audit) if t else directory(teams))
    stats=t['summary'] if t else cumulative(teams)
    color=palette(t) if t else '--rp-club:#101b2b;--rp-trim:#ff8a57'
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | DraftDB</title>
<meta name="description" content="{title} from 2019 to 2025. See the real picks alongside DraftDB’s replay, with wins above replacement, alternatives and draft context.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800;900&amp;family=IBM+Plex+Mono:wght@400;500;600&amp;family=Inter:wght@400;500;600;700;800&amp;display=swap" rel="stylesheet">
<link rel="stylesheet" href="@ROOT@css/shell.css">
<link rel="stylesheet" href="@ROOT@css/team.css">
<script defer src="@ROOT@js/shell.js"></script>
<script defer src="@ROOT@js/team.js"></script>
</head>
<body>
{blocks[0]}
<main id="main" class="rp" style="{color}">
{hero(teams,t)}
{body}
{learn(data,stats,t is None)}
</main>
{blocks[1]}
</body>
</html>
'''.replace('@ROOT@',esc(prefix) if prefix else '')


class Validate(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack=[]
        self.ids=set()

    def handle_starttag(self,tag,attrs):
        if tag not in 'area base br col embed hr img input link meta param source track wbr'.split():
            self.stack.append(tag)
        v=dict(attrs).get('id')
        if v:
            if v in self.ids: raise ValueError(f'Duplicate id {v}')
            self.ids.add(v)

    def handle_endtag(self,tag):
        if not self.stack or self.stack.pop()!=tag:
            raise ValueError(f'Unbalanced markup at {tag}')


def build(data_file,out,prefix):
    data=json.loads(data_file.read_text(encoding='utf-8'))
    teams=data['teams']
    audit={}
    audit_file = data_file.with_name('team_cards_audit.csv')
    if data_file.name=='team_cards.json' and audit_file.exists():
        with audit_file.open(encoding='utf-8-sig',newline='') as f:
            audit={(int(v["year"]),int(v['pick'])):v for v in csv.DictReader(f)}
    pages={}
    outcomes=Counter()
    for t in [None]+teams:
        name=(t['slug'] if t else 'index')+'.html'
        if not re.fullmatch(r'[a-z0-9-]+\.html',name) or name in pages:
            raise ValueError(f'Invalid team slug {name}')
        content=render(data,t,audit,shell(out,name,prefix),prefix)
        parser=Validate()
        parser.feed(content)
        parser.close()
        if parser.stack: raise ValueError(f'Unclosed tags in {name}')
        if t:
            counts=Counter()
            for year in YEARS:
                if f'y{year}' not in parser.ids: raise ValueError(f'Missing {year}')
            for d in t['drafts']:
                for p in d['picks']:
                    if f'p{d["year"]}-{p["pick"]}' not in parser.ids: raise ValueError('Missing slot')
                    counts[p['verdict'] if p['model_choice'] else 'unmatched']+=1
            summary=t['summary']
            if sum(counts.values())!=summary['n_picks'] or sum(counts[k] for k in ['team','model','tie'])!=summary['n_cards']:
                raise ValueError(f'Inconsistent source counts for {name}')
            outcomes.update(counts)
        pages[name]=content
    out.mkdir(exist_ok=True,parents=True)
    for name,page in pages.items():
        (out/name).write_text(page,encoding='utf-8')
    print(f'{len(pages)} pages, {sum(outcomes.values())} picks, {dict(outcomes)}')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data',type=Path,default=ROOT/'data/team_cards.json')
    ap.add_argument('--out',type=Path,default=ROOT/'teams')
    ap.add_argument('--asset-prefix',default='../')
    args=ap.parse_args()
    build(args.data,args.out,args.asset_prefix)
