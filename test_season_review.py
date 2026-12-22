from contextlib import closing
from pathlib import Path
import sqlite3

from scout_questions import execute


def test_season_review():
    path=Path(__file__).resolve().parent/'data/scouting.sqlite3'
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        assert db.execute('PRAGMA quick_check').fetchone()==('ok',)
        # Separate teams in the same competition both count.
        rows=db.execute("""SELECT club,minutes FROM reviewed_performances
            WHERE canonical_id='TM:1045122' AND season='24/25'
            AND competition='U18 Premier League'""").fetchall()
        assert sorted(rows)==[('Arsenal FC',138),('Chelsea FC',118)]
        # Overlapping imports must never count twice.
        sql="""SELECT SUM(minutes) FROM performances WHERE canonical_id='TM:1005844'
            AND season='26/27' AND competition='Premier League 2'"""
        assert db.execute(sql.replace('FROM performances','FROM reviewed_performances')).fetchone()==(81,)
        assert execute(path,True,{},sql)[1]==[(81,)]
        assert db.execute("""SELECT count(*) FROM season_record_review r
            JOIN performances a USING(canonical_id,record_key)
            JOIN performances b ON b.canonical_id=r.canonical_id AND b.record_key=r.overlap_key
            WHERE b.season<>a.season OR b.competition<>a.competition""").fetchone()==(0,)
        assert db.execute("""SELECT COUNT(*) FROM season_record_review r JOIN clubs c
            ON r.club_key=c.tm_club_id WHERE resolved_club IS NOT NULL
            AND lower(resolved_club) NOT IN (lower(c.club),lower(c.club||' FC'))""").fetchone()==(0,)
