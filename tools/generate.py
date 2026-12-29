#!/usr/bin/env python3
"""Write one Polestar dungeon guide per dungeon and faction from the QuestieDB extract.

Usage:
  python3 -I tools/extract.py QUESTIEDB QUESTIE build/data.json
  python3 -I tools/generate.py build/data.json [POLESTAR_CLONE]

Each guide: prerequisite chains (accept, objectives, hand-in) in dependency order,
picking up the dungeon's quests, the run (enter, objectives inside), the hand-ins,
and further runs for follow-up quests. Quest titles, givers and their coordinates
come from Polestar's own data when it compiles the guide; this script writes ids,
the places of objectives outside the dungeon and the entrances.
"""
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = json.load(open(os.path.join(ROOT, 'pack.json'), encoding='utf-8'))['id']
GUIDES = os.path.join(ROOT, 'guides')
VERSIONS = os.path.join(ROOT, 'tools', 'versions.json')

data = json.load(open(sys.argv[1], encoding='utf-8'))
POLESTAR = sys.argv[2] if len(sys.argv) > 2 else None

Q = {int(k): v for k, v in data['quests'].items()}
D = {int(k): v for k, v in data['dungeons'].items()}
NPC = {int(k): v for k, v in data['npcs'].items()}
OBJ = {int(k): v for k, v in data['objects'].items()}
ITEM = {int(k): v for k, v in data['items'].items()}
SPOTS = data['spots']
for k, v in json.load(open(os.path.join(ROOT, 'tools', 'overrides.json'), encoding='utf-8')).items():
    if k.isdigit() and int(k) in Q:
        Q[int(k)].update({f: x for f, x in v.items() if not f.startswith('_')})

RACE = {1: 'Human', 2: 'Orc', 3: 'Dwarf', 4: 'NightElf', 5: 'Undead', 6: 'Tauren', 7: 'Gnome', 8: 'Troll',
        95: 'Skyborne', 96: 'Skyborne'}
SIDE = {1: 'A', 3: 'A', 4: 'A', 7: 'A', 95: 'A', 2: 'H', 5: 'H', 6: 'H', 8: 'H', 96: 'H'}
CLASS = {1: 'Warrior', 2: 'Paladin', 3: 'Hunter', 4: 'Rogue', 5: 'Priest', 7: 'Shaman', 8: 'Mage',
         9: 'Warlock', 11: 'Druid'}
FACTIONS = {'A': 'Alliance', 'H': 'Horde'}

# Polestar's curated entrances (live map percent), by dungeon name slug
ENTRANCES = {}
if POLESTAR:
    p = os.path.join(POLESTAR, 'data', 'codex', 'entrances.json')
    if os.path.exists(p):
        for e in json.load(open(p, encoding='utf-8'))['entrances']:
            ENTRANCES[e['key']] = (e['map'], e['x'], e['y'])
ENTRANCE_ALIAS = {'the-deadmines': 'deadmines', 'the-stockade': 'stormwind-stockade',
                  'the-temple-of-atalhakkar': 'sunken-temple', 'temple-of-ahnqiraj': 'ahnqiraj-temple'}


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower().replace("'", '')).strip('-')


def fmt(v):
    return ('%.1f' % v).rstrip('0').rstrip('.') if isinstance(v, float) else str(v)


def eligible(q, side):
    if q['fa'] and q['fa'] != side:
        return False
    if q['rm'] and not any(SIDE.get(r) == side for r in q['rm']):
        return False
    return True


def cond(q, side):
    """Conditions beyond the guide's faction: races, classes."""
    out = []
    if q['rm']:
        out += sorted({RACE[r] for r in q['rm'] if SIDE.get(r) == side and r in RACE})
    if q['cm']:
        out += [CLASS[c] for c in sorted(CLASS) if q['cm'] & (1 << (c - 1))]
    return tuple(out)


def place_of(kind, eid):
    e = (NPC if kind == 'npc' else OBJ).get(eid)
    return e and e.get('at')


def map_of(ent):
    if not ent or ent[0] == 'item':
        return None
    p = place_of(*ent)
    return p.get('m') if p else None


def start_of(q):
    if q['sn']:
        return ('npc', q['sn'][0])
    if q['so']:
        return ('obj', q['so'][0])
    if q['si']:
        return ('item', q['si'][0])
    return None


def finish_of(q):
    if q['fn']:
        return ('npc', q['fn'][0])
    if q['fo']:
        return ('obj', q['fo'][0])
    return None


def ename(ent):
    if not ent:
        return 'Other'
    kind, eid = ent
    src = NPC if kind == 'npc' else OBJ if kind == 'obj' else ITEM
    return (src.get(eid) or {}).get('en') or ('#%d' % eid)


def inside(ent, aid):
    """Is this start/finish inside dungeon aid?"""
    if not ent or ent[0] == 'item':
        return False
    p = place_of(*ent)
    return bool(p and p.get('dg'))  # any instance: Polestar's data has no places inside


def handed_in_inside(q):
    f = finish_of(q)
    if not f or f[0] == 'item':
        return False
    p = place_of(*f)
    return bool(p and p.get('dg'))


def objective_spot(q, near):
    """Nearest objective cluster outside any instance: (map, x, y) or None."""
    for o in q['obj']:
        key = ('t%d' % q['_id']) if o[0] == 't' else '%s%d' % (o[0], o[1])
        pts = SPOTS.get(key)
        if pts:
            pts = sorted(pts, key=lambda p: 0 if near and p[0] == near else 1)
            return tuple(pts[0])
    return None


def entrance(aid):
    d = D[aid]
    key = slug(d['en'])
    e = ENTRANCES.get(ENTRANCE_ALIAS.get(key, key))
    if e:
        return e
    return tuple(d['ent'][0]) if d['ent'] else None


def only(c):
    return ('  only ' + ','.join(c) + '\n') if c else ''


def title(i):
    return ' "%s"' % Q[i]['en'].replace('"', "'")


def goal_mod(ent, verb, qid=None):
    at = ''
    if qid and Q[qid].get('at') and ent and ent[0] != 'item':
        p = place_of(*ent)
        if p and 'm' in p:
            at = ' map %d @%s,%s' % (p['m'], fmt(p['x']), fmt(p['y']))
    return goal_mod_(ent, verb) + at


def goal_mod_(ent, verb):
    if not ent:
        return ''
    if ent[0] == 'obj':
        return ' object %d' % ent[1]
    if ent[0] == 'item' and verb == 'accept':
        return ' item %d' % ent[1]
    return ''


def build(aid, side):
    d = D[aid]
    name = d['en']
    dungeon_qs = sorted(i for i, q in Q.items() if q['dg'] == aid and eligible(q, side) and not q['rep'])
    if not dungeon_qs:
        return None

    # prerequisite closure, keeping one quest of every exclusive group
    chosen, order = {}, []

    def take(i, depth=0):
        if i in chosen or depth > 30 or i not in Q:
            return i in chosen
        q = Q[i]
        q['_id'] = i
        if not eligible(q, side):
            return False
        if any(x in chosen for x in q['ex']):
            return False
        if not (q['sn'] or q['so'] or q['si']):
            return False
        needs = []
        for p in q['pre'] + q['pre1']:
            if p in Q and (Q[p].get('bc') is None) and handed_in_inside(Q[p]) and eligible(Q[p], side):
                if p in q['pre'] or all(handed_in_inside(Q[x]) for x in q['pre1'] if x in Q and eligible(Q[x], side)):
                    return False
        for p in [p for p in q['pre'] if not (Q.get(p) or {}).get('bc')]:
            if take(p, depth + 1):
                needs.append(p)
            else:
                return False  # a required prerequisite this side cannot do
        if q['pre1']:
            picked, seen_cond = [], set()
            options = [p for p in q['pre1'] if not (Q.get(p) or {}).get('bc')] or q['pre1']
            for p in options:
                if p in Q and eligible(Q[p], side):
                    c = cond(Q[p], side)
                    if c in seen_cond:
                        continue
                    if take(p, depth + 1):
                        picked.append(p)
                        seen_cond.add(c)
            if not picked:
                return False
            needs += picked
        chosen[i] = needs
        order.append(i)
        return True

    for i in dungeon_qs:
        take(i)
    if not any(i in chosen for i in dungeon_qs):
        return None

    depth = {}

    def dep(i):
        if i not in depth:
            depth[i] = 0
            depth[i] = 1 + max((dep(p) for p in chosen[i]), default=-1)
        return depth[i]
    for i in chosen:
        dep(i)

    leads = {}
    for i in chosen:
        if Q[i]['dg'] == aid:
            stack = list(chosen[i])
            while stack:
                p = stack.pop()
                leads.setdefault(p, set()).add(i)
                stack += chosen.get(p, [])

    ent = entrance(aid)
    lines = []
    w = lines.append
    w('# Generated by tools/generate.py from QuestieDB (Forever data). Edit the generator, not this file.')
    w('guide %s/%s-%s' % (PACK, slug(name), FACTIONS[side].lower()))
    w('title %s' % name)
    w('category Dungeons')
    w('faction %s' % FACTIONS[side])
    lo, hi = max(1, d['lo']), max(d['lo'], d['hi'], 1)
    w('levels %d-%d' % (lo, hi))
    w('coords live')
    if ent:
        w('zone map %d' % ent[0])
    w('keywords dungeon quests, %s' % ', '.join(sorted({slug(name).replace('-', ' ')})))
    w('version @VERSION@')
    w('')

    steps = []  # [title, cond, body]

    def step(title, body, c=(), where=None):
        if not body:
            return
        if where is None:
            for b in body:
                m = re.search(r' map (\d+) @', b)
                if m:
                    where = int(m.group(1))
                    break
        last = steps[-1] if steps else None
        # same person right after: one step (hand in, then pick up the next quest)
        if last and last[0] == title and last[1] == c and not title.startswith('Inside') and last[3] == where and \
                not any(b.startswith(('enter ', 'when ')) for b in body + last[2]):
            last[2] += [b for b in body if not (b.startswith('tip ') and any(x.startswith('tip ') for x in last[2]))]
            return
        steps.append([title, c, list(body), where])

    def render():
        zone = ent[0] if ent else None
        for title, c, body, where in steps:
            w('step %s' % title)
            if c:
                w(only(c).rstrip('\n'))
            # name the zone on every step that sets one after an `only` step, so hidden steps don't leave it wrong
            if where and (where != zone or c):
                w('  zone map %d' % where)
                zone = where if not c else None
            body = [b for b in body if b.startswith('when ')] + [b for b in body if b.startswith('tip ')] + \
                [b for b in body if not b.startswith(('tip ', 'when '))]
            for b in body:
                w('  ' + b)
            w('')

    def sort_key(ent_):
        p = place_of(*ent_) if ent_ and ent_[0] != 'item' else None
        if p and 'm' in p:
            return (0, p['m'], p['x'], p['y'])
        return (1, 0, 0, 0)

    def lead_tip(ids):
        targets = sorted({t for i in ids for t in leads.get(i, ())})
        if not targets or all(Q[i]['dg'] == aid for i in ids):
            return None
        names = [Q[t]['en'] for t in targets][:3]
        more = len(targets) - len(names)
        return 'tip Leads to %s%s.' % (', '.join(names), ' and %d more' % more if more > 0 else '')

    # phase: how many runs of this dungeon a quest has to wait for (follow-ups of
    # dungeon quests come after the run of the quest before them)
    phase = {}

    def ph(i):
        if i not in phase:
            phase[i] = 0
            phase[i] = max((ph(p) + (1 if Q[p]['dg'] == aid else 0) for p in chosen[i]), default=0)
        return phase[i]
    for i in chosen:
        ph(i)

    runs = 0
    for k in range(0, max(phase.values()) + 1):
        in_phase = [i for i in chosen if phase[i] == k]
        run_qs = sorted(i for i in in_phase if Q[i]['dg'] == aid)
        later_inside = []
        for lvl in sorted({depth[i] for i in in_phase}):
            layer = sorted(i for i in in_phase if depth[i] == lvl)

            # 1. pick up
            groups = {}
            for i in layer:
                s = start_of(Q[i])
                if Q[i]['dg'] == aid and (inside(s, aid) or (s and s[0] == 'item')):
                    later_inside.append(i)  # picked up inside the dungeon
                    continue
                groups.setdefault((s, cond(Q[i], side)), []).append(i)
            here_now = steps[-1][0] if steps else None
            for (s, c), ids in sorted(groups.items(), key=lambda kv: (ename(kv[0][0]) != here_now, sort_key(kv[0][0]))):
                body = []
                t = lead_tip(ids)
                if t:
                    body.append(t)
                if s and s[0] == 'item':
                    body.insert(0, 'tip Starts from %s.' % ename(s))
                for i in ids:
                    body.append('accept %d%s%s lvl %d' % (i, title(i), goal_mod(s, 'accept', i), max(1, Q[i]['req'])))
                step(ename(s), body, c, map_of(s))

            # 2. objectives outside this dungeon
            for i in layer:
                q = Q[i]
                c = cond(q, side)
                s = start_of(q)
                near = (place_of(*s) or {}).get('m') if s and s[0] != 'item' else None
                # a dungeon quest's objectives are the run's work, even where its mobs also live outside
                spot = objective_spot(q, near) if q['dg'] != aid else None
                if spot:
                    step(q['en'], ['complete %d%s map %d @%s,%s' % (i, title(i), spot[0], fmt(spot[1]), fmt(spot[2]))], c)
                    if i in run_qs:
                        run_qs.remove(i)
                elif q['dg'] == aid:
                    continue  # done in the run
                elif q['dg'] and q.get('hasobj'):
                    other = D.get(q['dg'])
                    oe = entrance(q['dg'])
                    body = ['tip %s is done in %s.' % (q['en'], other['en'] if other else 'a dungeon')]
                    if other and oe:
                        body.append('enter "%s" map %d @%s,%s' % (other['en'], oe[0], fmt(oe[1]), fmt(oe[2])))
                    body.append('complete %d%s' % (i, title(i)))
                    step(other['en'] if other else q['en'], body, c)
                elif q.get('hasobj'):
                    step(q['en'], ['complete %d%s' % (i, title(i))], c)

            # 3. hand in what is not a quest of this run
            groups = {}
            for i in layer:
                if Q[i]['dg'] == aid and i in run_qs:
                    continue
                f = finish_of(Q[i])
                groups.setdefault((f, cond(Q[i], side)), []).append(i)
            nxt = {ename(start_of(Q[i])) for i in in_phase if depth[i] == lvl + 1}
            for (f, c), ids in sorted(groups.items(), key=lambda kv: (ename(kv[0][0]) in nxt, sort_key(kv[0][0]))):
                step(ename(f), ['turnin %d%s%s' % (i, title(i), goal_mod(f, 'turnin', i)) for i in ids], c, map_of(f))

        if not run_qs and not later_inside:
            continue

        # 4. the run. Polestar's data has no places inside instances: what is picked
        # up or handed in inside goes in the tip; quests picked up inside are handed in
        # outside behind `when onquest`.
        runs += 1
        picks, gives = [], []
        for i in later_inside:
            s = start_of(Q[i])
            src = ('%s (item)' % ename(s)) if s and s[0] == 'item' else ename(s)
            picks.append('%s from %s' % (Q[i]['en'], src))
        for i in sorted(set(run_qs) | set(later_inside)):
            f = finish_of(Q[i])
            if inside(f, aid):
                gives.append('%s to %s' % (Q[i]['en'], ename(f)))
        parts = []
        if picks:
            parts.append('pick up ' + '; '.join(picks))
        if gives:
            parts.append('hand in ' + '; '.join(gives))
        body = []
        if parts:
            body.append('tip Inside: %s.' % ' / '.join(parts))
        if ent:
            body.append('enter "%s" map %d @%s,%s' % (name, ent[0], fmt(ent[1]), fmt(ent[2])))
        for i in run_qs:
            if i in later_inside:
                continue  # never accepted by a goal of the guide
            c = cond(Q[i], side)
            body.append('complete %d%s%s' % (i, title(i), (' only ' + ','.join(c)) if c else ''))
        step(name if runs == 1 else '%s, again' % name, body)

        # 5. hand in the run's quests
        groups = {}
        for i in run_qs:
            f = finish_of(Q[i])
            if inside(f, aid) or i in later_inside:
                continue
            groups.setdefault((f, cond(Q[i], side)), []).append(i)
        for (f, c), ids in sorted(groups.items(), key=lambda kv: sort_key(kv[0][0])):
            step(ename(f), ['turnin %d%s%s' % (i, title(i), goal_mod(f, 'turnin', i)) for i in ids], c, map_of(f))
        for i in later_inside:
            f = finish_of(Q[i])
            if f and not inside(f, aid):
                step(ename(f), ['when onquest %d' % i, 'turnin %d%s%s' % (i, title(i), goal_mod(f, 'turnin', i))],
                     cond(Q[i], side), map_of(f))

    render()
    text = '\n'.join(lines).rstrip() + '\n'
    return '%s-%s' % (slug(name), FACTIONS[side].lower()), text, len(steps), len([i for i in chosen if Q[i]['dg'] == aid])


versions = json.load(open(VERSIONS)) if os.path.exists(VERSIONS) else {}
os.makedirs(GUIDES, exist_ok=True)
written = set()
summary = []
for aid in sorted(D, key=lambda a: (D[a]['raid'], D[a]['lo'], D[a]['en'])):
    for side in ('A', 'H'):
        r = build(aid, side)
        if not r:
            continue
        gid, text, steps, nq = r
        h = hashlib.sha256(text.encode()).hexdigest()[:16]
        v = versions.get(gid, {'version': 0, 'hash': ''})
        if v['hash'] != h:
            v = {'version': v['version'] + 1, 'hash': h}
        versions[gid] = v
        sub = 'raids' if D[aid]['raid'] else 'dungeons'
        path = os.path.join(GUIDES, sub, gid + '.guide')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(text.replace('@VERSION@', str(v['version'])))
        written.add(os.path.relpath(path, GUIDES))
        summary.append('%-34s %-8s %3d quests %3d steps' % (D[aid]['en'], FACTIONS[side], nq, steps))

# remove guides that no longer exist
for dirpath, _, files in os.walk(GUIDES):
    for fn in files:
        rel = os.path.relpath(os.path.join(dirpath, fn), GUIDES)
        if fn.endswith('.guide') and rel not in written:
            os.remove(os.path.join(dirpath, fn))
json.dump(versions, open(VERSIONS, 'w'), indent=1, sort_keys=True)
print('\n'.join(summary))
print('%d guides' % len(written), file=sys.stderr)
