"""Refresh static Compare and Runs data. Run from repo root with python3 tools/build_public_stats.py .
Only the public board, input tables and the published aggregate Gen99 file are read.
"""
import csv
from pathlib import Path
import json
import math
import sys

METRICS = ['pts36', 'reb36', 'ast36', 'stl36', 'blk36', 'ts_pct']


def rows(file):
    with file.open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def number(raw):
    if raw in ('', 'nan', 'NA', 'None'):
        return None
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError('Non-finite measurement')
    return int(value) if value.is_integer() else value


def player(member, row):
    year = int(member['season'])
    if year != int(row['draft_year']):
        raise ValueError('Input class mismatch')
    games = number(row['col_gp'])
    minutes = number(row['intl_minutes'])
    level = number(row['intl_last_level'])
    gap = number(row['intl_season_gap'])
    if games and games > 0:
        source, exposure = 'col', games
    elif level in (2, 3, 4) and gap in (0, 1) and minutes and minutes > 0:
        source, exposure = 'intl', minutes
    else:
        source, exposure = None, None
    values = [number(row[source+'_'+m]) if source else None for m in METRICS]
    return dict(name=member['player'], year=year, pick=number(member['actual_pick']),
                rank=int(member['model_rank']), age=number(row['bio_age_at_draft']),
                pos=row['bio_pos'], height=number(row['bio_height_in']), weight=number(row['bio_weight_lb']),
                source=source, exposure=exposure, values=values)


def project(repo):
    board = list(rows(repo/'model/board_current_2019_2025.csv'))
    data = {}
    cohort = {}
    for year in range(2019, 2026):
        source = list(rows(repo/f'data/tests/test_{year}_inputs.csv'))
        records = {r['pid']: r for r in source}
        if len(records) != len(source):
            raise ValueError('Duplicate source row')
        group = [r for r in board if int(r['season']) == year]
        cohort[year] = len(group)
        if sorted(int(r['model_rank']) for r in group) != list(range(1, len(group)+1)):
            raise ValueError('Missing model ranks')
        for member in group:
            data[member['pid']] = player(member, records[member['pid']])
    if len(data) != len(board) or len(data) != 392:
        raise ValueError('Review cohort or adjust the data window')
    for p in data.values():
        p['radar'] = []
        for j, value in enumerate(p['values']):
            if value is None:
                p['radar'].append(None)
                continue
            ref = [r['values'][j] for r in data.values() if r['source'] == p['source'] and r['values'][j] is not None]
            pct = 100 * (sum(v < value for v in ref) + .5 * ref.count(value)) / len(ref)
            p['radar'].append(round(pct, 1))
        p['values'] = [round(x, 2) if x is not None else None for x in p['values']]
    archive = json.loads((repo/'model/VERIFIED_VERIFIED_main_gen99_results.json').read_bytes())['rows']
    strict = {r['season']:r for r in archive if r['kind'] == 'BLIND'}
    expanded = {r['season']:r for r in archive if r['kind'] == 'BLINDX'}
    if set(strict) != set(cohort) or set(expanded) != set(cohort)-{2019} or len(archive) != 13:
        raise ValueError('Unexpected verification windows')
    classes = []
    for y, count in cohort.items():
        r = strict[y]
        if y in expanded and (r['k'] != expanded[y]['k'] or abs(r['draft']-expanded[y]['draft']) > 1e-9):
            raise ValueError('Different scoring horizon or control')
        classes.append([y, r['k'], count, r['stack'], r['draft'], expanded.get(y, {}).get('stack')])
    return data, classes


def update(path, data):
    marker, end = '/* DATA BEGIN */', '/* DATA END */'
    text = path.read_text(encoding='utf-8')
    if text.count(marker) != 1 or text.count(end) != 1:
        raise ValueError(f'Expected one generated dataset in {path.name}')
    js = json.dumps(data, ensure_ascii=True, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c')
    path.write_text(text.split(marker)[0]+marker+' '+js+' '+end+text.split(end)[1], encoding='utf-8')


if __name__ == '__main__':
    players, classes = project(Path(sys.argv[1]))
    web = Path(sys.argv[2] if len(sys.argv)>2 else sys.argv[1])
    update(web/'js/compare.js', players)
    update(web/'js/runs.js', classes)
    print(len(players), 'players,', len(classes), 'classes')
