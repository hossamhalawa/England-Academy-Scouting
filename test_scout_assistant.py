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

def test_database_questions():
    import sqlite3
    from scout_assistant import F, norm
    from scout_questions import execute, offline
    path = Path(__file__).resolve().parent / 'data/scouting.sqlite3'
    sql = offline(norm("عايز افضل لاعب وسط مدافع ع مستوى قاعدة البيانات"))
    for history in [False, True]:
        columns, rows = execute(path, history, F, sql)
        assert rows and rows[0][6]==1 and rows[0][-2]<=rows[0][-1]
        assert history or not rows[0][5]
    assert execute(path, True, F, offline(norm("كام لاعب عندنا؟")))[1][0][0]>0
    assert execute(path, True, F, offline("top scorer"))[1]
    for query in ["DROP TABLE players","SELECT * FROM sqlite_master","SELECT * FROM attributes"]:
        try:
            execute(path,True,F,query)
        except (ValueError,sqlite3.DatabaseError):
            continue
        raise AssertionError(query)
