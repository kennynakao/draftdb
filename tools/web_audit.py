#!/usr/bin/env python3
"""Offline public-page audit. Usage: python3 tools/web_audit.py [website-root]

Checks the 2019–25 release, including generated replay links. It does not run
JavaScript, open individual source data, check external URLs or review licenses.
Claim patterns flag wording for manual review, not a legal determination.
"""
import argparse
from collections import Counter, defaultdict
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
from statistics import mean
from urllib.parse import unquote, urlsplit

PRIMARY = ['index.html', 'teams/index.html', 'compare.html', 'runs.html', 'lab.html']
YEARS = range(2019, 2026)
EXPECTED = {'strict': (0.418, 0.263), 'expanding': (0.506, 0.240)}
CLAIMS = re.compile(
    r"\b(?:licen[sc](?:e[ds]?|ing)|commercial(?:ly)?|contract(?:s|ual)?|"
    r"privacy policy|terms (?:of (?:service|use)|and conditions)|price plans?|"
    r"subscriptions?|subscribe|free trial|sign up|log in|login|buy now|"
    r"book a demo|request access|enterprise|coming soon|lorem ipsum|"
    r"draftdb labs,? inc|all rights reserved|pricing)\b", re.I)
URLS = re.compile(r"""(?:url\(\s*['"]?|@import\s+['"])([^'"\s)]+)""", re.I)


def source(path):
    return path.read_text(encoding='utf-8')


def clean(text):
    return ' '.join(text.split())


class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.raw, self.ids, self.urls, self.refs = raw, Counter(), [], []
        self.labels, self.help, self.nav, self.switch = [], set(), [], []
        self.records, self.buttons, self.items, self.summaries = [], [], {}, defaultdict(list)
        self.in_nav = self.hidden = self.pick = None
        self.name, self.current, self.depth = None, [], 0
        self.feed(raw)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get('class') or '').split()
        ident = a.get('id')
        if ident is not None:
            self.ids[ident] += 1
        for k in ('for', 'aria-controls', 'aria-labelledby', 'aria-describedby'):
            self.refs.extend((a.get(k) or '').split())
        if tag in ('style', 'script'):
            self.hidden = tag
        if tag == 'nav':
            self.in_nav = 'db-nav' in classes
        if tag == 'a' and self.in_nav:
            self.nav.append((a.get('href', ''), a.get('aria-current') == 'page'))
        for k in ('href', 'src', 'poster', 'action'):
            if k in a or k == 'href' and tag == 'a':
                self.urls.append((tag, a.get(k) or ''))
        if tag == 'option' and (a.get('value') or '').endswith('.html'):
            self.switch.append(a['value'])
            self.urls.append(('option', a['value']))
        for k in ('style', 'fill', 'stroke', 'mask', 'clip-path'):
            self.urls.extend(('image', u) for u in URLS.findall(a.get(k, '')))
        if 'data-help' in a:
            self.help.add(a['data-help'])
        self.labels.extend(a.get(k) or '' for k in ('title', 'aria-label', 'alt', 'data-note'))
        if tag == 'meta' and a.get('name') == 'description':
            self.labels.append(a.get('content', ''))
        if tag == 'article' and 'rp-pick' in classes:
            self.pick = ident
            self.items[ident] = a.get('data-result')
        if 'rp-summary-player' in classes:
            self.name, self.current, self.depth = tag, [], 0
        if self.name == tag:
            self.depth += 1
        if 'data-compare' in a:
            self.buttons.append(a)
        if tag == 'li' and 'data-filter-record' in a:
            self.records.append(a)

    def handle_endtag(self, tag):
        if self.name == tag:
            self.depth -= 1
            if not self.depth:
                self.summaries[self.pick].append(clean(' '.join(self.current)))
                self.name = None
        if self.hidden == tag:
            self.hidden = None
        if tag == 'nav':
            self.in_nav = False
        if tag == 'article':
            self.pick = None

    def handle_data(self, text):
        if self.hidden == 'style':
            self.urls.extend(('style', u) for u in URLS.findall(text))
        if not self.hidden:
            self.labels.append(text)
        if self.name:
            self.current.append(text)


def target(path, raw):
    parts = urlsplit(raw)
    if parts.netloc or parts.scheme in ('https', 'http', 'mailto', 'tel', 'data'):
        return None, None
    if parts.scheme or raw in ('', '#') or raw.startswith('/'):
        return '<invalid>', ''
    p = unquote(parts.path)
    if p.endswith('/'):
        p += 'index.html'
    dest = posixpath.normpath(posixpath.join(posixpath.dirname(path), p)) if p else path
    return dest, unquote(parts.fragment)


def dataset(raw):
    return json.loads(raw.split('/* DATA BEGIN */', 1)[1].split('/* DATA END */', 1)[0])


def audit(root):
    errors, counts = [], Counter()

    def check(condition, detail):
        if not condition:
            errors.append(detail)

    def claims(label, text):
        for match in sorted(set(m.group() for m in CLAIMS.finditer(text))):
            errors.append(f'{label} wording needs review: {match!r}')

    paths = [root/name for name in PRIMARY if name != 'teams/index.html']
    paths += sorted((root/'teams').glob('*.html'))
    pages = {p.relative_to(root).as_posix(): Page(source(p)) for p in paths}
    assets = {p.relative_to(root).as_posix() for folder in ('js', 'css', 'assets', 'images', 'fonts')
              for p in (root/folder).rglob('*') if p.is_file()}
    counts['pages'] = len(pages)
    teams = set(pages) - set(PRIMARY)
    check(len(teams) == 30 and set(PRIMARY) <= set(pages), 'expected five primary pages and 30 team pages')
    topics = set(re.findall(r'^\s*(\w+):\s*\[', source(root/'js/shell.js'), re.M)) | {'guide'}
    reached = set()
    for path, page in pages.items():
        check(all(n == 1 and k.strip() for k, n in page.ids.items()),
              f'{path} missing or duplicated IDs: {[k for k,n in page.ids.items() if n > 1 or not k.strip()]}')
        check({'top', 'main', 'db-nav'} <= set(page.ids), f'{path} shared page landmarks')
        for ref in page.refs:
            check(ref in page.ids, f'{path} unresolved form or ARIA reference {ref!r}')
        check(page.help <= topics, f'{path} unknown guide entries {page.help-topics}')
        counts['guide_controls'] += len(re.findall(r'\bdata-help="\w+"', page.raw))
        links = [target(path, u)[0] for u, _ in page.nav]
        current = [dest for dest, (_, active) in zip(links, page.nav) if active]
        check(links == PRIMARY, f'{path} primary navigation {links}')
        check(current == ['teams/index.html' if path in teams else path], f'{path} active page {current}')
        if path in teams:
            options = [target(path, url)[0] for url in page.switch]
            check(len(options) == 30 and set(options) == teams, f'{path} team switcher')
        imports = set()
        for kind, u in page.urls:
            dest, frag = target(path, u)
            if dest is None:
                continue
            counts['local_references'] += 1
            if kind == 'option':
                counts['team_switch_targets'] += 1
            if dest in pages:
                if path == 'teams/index.html' and kind == 'a':
                    reached.add(dest)
                if frag:
                    counts['fragments'] += 1
                    check(frag in pages[dest].ids, f'{path} broken fragment {u!r}')
            else:
                check(dest in assets, f'{path} missing or invalid {kind} target {u!r}')
                imports.add(dest)
        required = {'js/shell.js', 'css/shell.css'}
        if path == 'index.html':
            required.update(('css/home.css', 'js/archive.js', 'js/home.js'))
        elif path in ('runs.html', 'compare.html'):
            required.update(('css/'+path[:-5]+'.css','js/'+path[:-5]+'.js'))
        elif path.startswith('teams/'):
            required.update(('css/team.css','js/team.js'))
        check(required <= imports, f'{path} missing CSS or JS {sorted(required-imports)}')
        claims(path, clean(' '.join(page.labels)))
        for js in re.findall(r'<script>(.*?)</script>', page.raw, flags=re.S|re.I):
            claims(path+' inline script', re.sub(r'/\*.*?\*/|^\s*//[^\n]*', '', js, flags=re.M|re.S))
    check(teams <= reached, f'teams index does not link to {sorted(teams-reached)}')
    for file in sorted(assets):
        raw = source(root/file) if file.endswith(('.css','.js')) else ''
        if file.endswith('.css'):
            for url in URLS.findall(raw):
                dest, _ = target(file, url)
                check(dest is None or dest in assets or url.startswith('#'), f'{file} missing {url!r}')
        elif file.endswith('.js'):
            claims(file, re.sub(r'/\*.*?\*/|^\s*//[^\n]*', '', raw, flags=re.M | re.S))
    archive = json.loads(source(root/'js/archive.js').split('window.DraftArchive=',1)[1].strip().rstrip(';'))
    players = dataset(source(root/'js/compare.js'))
    classes = dataset(source(root/'js/runs.js'))
    lab = json.loads(pages['lab.html'].raw.split('type="application/json">',1)[1].split('</script>',1)[0])
    counts['comparison_profiles'] = len(players)
    check(len(players) == 392 and len(classes) == 7, 'Compare/Results class or player count')
    check([r[0] for r in classes] == list(YEARS), 'Results classes out of order')
    for mode, expected in EXPECTED.items():
        rows = archive['scores'][mode]
        idx = 3 if mode == 'strict' else 5
        check(rows == [[r[0], r[1], r[idx], r[4]] for r in classes if r[idx] is not None],
              f'home and results disagree on {mode} scores')
        values = tuple(round(mean(r[i] for r in rows), 3) for i in [2,3])
        check(values == expected, f'unexpected {mode} mean {values}')
        if mode == 'expanding':
            default = pages['index.html'].raw.split('class="dd-numbers"',1)[1].split('<p',1)[0]
            check(re.findall(r'<b>([.\d]+)</b>',default) == [f'{v:.3f}' for v in values], 'home fallback scores')
    for year, k, n, *_ in classes:
        ranks = sorted(p['rank'] for p in players.values() if p['year'] == year)
        check(ranks == list(range(1,n+1)), f'{year} Compare ranks vs Results totals')
        check(k == min(5, 2026-year), f'{year} wrong horizon')
    check(len(lab['per_class']) == 7 and sum(c['paired']['n'] for c in lab['per_class']) == 385,
          'lab reconstructed board coverage')
    check(abs(lab['tiles']['model_strict']['spearman'] - EXPECTED['strict'][0]) < .001, 'lab strict score')
    row = re.search(r'<tr><td>DraftDB model, expanding window</td>(.*?)</tr>', pages['runs.html'].raw)
    values = re.findall(r'<td>([\d.]+)</td>',row.group(1)) if row else []
    for i,key in enumerate(('spearman','teams_sp','vo_pick','teams_vo','was','teams_was')):
        val = lab['tiles']['model_expanding'][key]
        check(len(values)==6 and float(values[i]) == (round(val) if key.endswith('was') else val),
              f'lab vs results reconstructed {key} {val}')
    index = {r['data-name']: r for r in pages['teams/index.html'].records}
    check(len(index) == len(archive['teams']) == 30, 'team index coverage')
    slots, matched = {}, set()
    for code, (label, slug) in archive['teams'].items():
        path = f'teams/{slug}.html'
        if path not in pages or label not in index:
            errors.append(f'{label} missing team page or index row')
            continue
        team = pages[path]
        summary = index[label]
        active = [r for r in team.buttons if r.get('aria-pressed') == 'true']
        check(len(active) == 1 and all(active[0][k] == summary[k] for k in ('data-team','data-model')),
              f'{path} aggregate WAR differs from team index')
        check(sum(x != 'none' for x in team.items.values()) == int(summary['data-record']),
              f'{path} matched-pick total differs from team index')
        for anchor, result in team.items.items():
            check(anchor not in slots, f'duplicate draft slot {anchor}')
            slots[anchor] = (path, result)
            if result != 'none':
                matched.add(anchor)
    checked = set()
    for year, pick, code, a, aw, b, bw, diff in archive['picks']:
        anchor = f'p{year}-{pick}'
        path = 'teams/'+archive['teams'][code][1]+'.html'
        check(anchor not in checked, f'duplicate home replay {anchor}')
        checked.add(anchor)
        check(anchor in pages[path].ids and slots.get(anchor, (None,))[0] == path, f'home link {path}#{anchor}')
        names = pages[path].summaries.get(anchor)
        # JavaScript toFixed and the team pages show signed zero as 0.0.
        expected = [f'Team {a} {aw or 0:.1f}', f'DraftDB {b} {bw or 0:.1f}']
        actual = [v.replace('−','-') for v in names or []]
        check(actual == expected, f'{path}#{anchor} player or WAR mismatch')
        winner = 'model' if diff > 0 else 'team' if diff < 0 else 'tie'
        check(slots.get(anchor, (None,None))[1] == winner, f'{path}#{anchor} inconsistent winner')
        check(abs(diff - (bw - aw)) <= .11, f'{path}#{anchor} WAR difference')
    counts.update(replay_links=len(checked), draft_slots=len(slots))
    check(len(slots) == 413 and matched == checked and len(matched) == 385, 'replay coverage or mapping')
    totals = Counter(result for _,result in slots.values())
    check(totals == Counter(team=198, model=173, tie=14, none=28), f'unexpected replay totals {totals}')
    return counts, errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, nargs='?', default=Path.cwd())
    args = parser.parse_args()
    try:
        counts, errors = audit(args.root.resolve())
    except (ValueError, OSError, AttributeError, KeyError, IndexError, TypeError) as exc:
        parser.error(f'Cannot parse public site: {exc}')
    print(json.dumps(dict(counts=counts, errors=len(errors)), sort_keys=True))
    for issue in errors:
        print('FAIL',issue)
    raise SystemExit(bool(errors))
