from pathlib import Path
from scout_assistant import parse, pool, rank


def test_scout_benchmark():
    path = Path(__file__).resolve().parent / 'data/scouting.sqlite3'
    players = pool(path, path.stat().st_mtime_ns)
    opts = parse('نيثان ونسيم', players)
    rows, _ = rank(players, opts)
    assert [(r[1].name, r[2:6]) for r in rows] == [
        ('Nassim El-Gourja', (30,30,13,13)), ('Nathan Snowball', (58,60,18,20))]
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


def test_chat_speed_and_roster():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=100)
    app.session_state["nav"] = "Scout Assistant"
    app.run()
    assert not app.exception and not app.chat_message and len(app.chat_input)==1
    for question,expected in [("مين اسرع لاعب ف كات ٣","Ayden Thorpe"),
                              ("طب كات 4","Cat 4"),
                              ("مين أسرع لاعب؟","كل الفئات"),
                              ("top speed in km/h","No measured sprint speeds")]:
        app.chat_input[0].set_value(question).run()
        assert not app.exception
        reply = app.session_state["scout_chat"][-1][1][0]
        assert expected in reply and "Sean Hall" not in reply
    assert len(app.chat_message)==8
