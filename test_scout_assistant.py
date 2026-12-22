from pathlib import Path
from scout_assistant import parse, pool, rank


def test_scout_benchmark():
    path = Path(__file__).resolve().parent / 'data/scouting.sqlite3'
    players = pool(path, path.stat().st_mtime_ns)
    opts = parse('نيثان ونسيم', players)
    rows, _ = rank(players, opts)
    assert [(r[1].name, r[2:6]) for r in rows] == [
        ('Nassim El-Gourja', (30,30,16,16)), ('Nathan Snowball', (58,60,18,20))]
    assert not rank(players, opts, False)[0] or all(r[3]>=15 for r in rank(players, opts, False)[0])
    opts = parse('أفضل ٥ أظهرة شمال من كات ٣ مقارنة بكات ١',players)
    assert opts['role']=='LB' and opts['cats']==[3]
    assert rank(players,opts)[0][0][1].name=='Nathan Snowball'
    follow = parse('Cat 4 only',players,opts)
    assert follow['cats']==[4] and follow['role']=='LB'
    assert parse('Top 5 Cat 3 & 4 by crossing',players)['metrics']==['Crossing']
