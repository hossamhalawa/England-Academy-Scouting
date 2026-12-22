from pathlib import Path
import sqlite3
from contextlib import closing
from scouting_analysis import primary_lane


def test_review_125():
    uri = (Path(__file__).resolve().parent / "data/scouting.sqlite3").as_uri()
    with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT r.*, p.club AS current_club, p.player_name AS current_name,
                   p.position AS current_position, e.field_value AS evidence
            FROM roster_review_125 r JOIN visible_players p USING(canonical_id)
            LEFT JOIN verified_player_field_evidence e ON e.canonical_id=r.canonical_id
                AND e.field_name='position' AND e.source_url=r.position_url
        """).fetchall()
        assert len(rows) == len({r["canonical_id"] for r in rows}) == 125
        for r in rows:
            assert r["current_name"] == r["player_name"] and r["current_club"] == r["club"]
            assert r["identity_url"].startswith("https://") and r["basis"]
            if r["position"]:
                assert r["current_position"] == r["position"] == r["evidence"]
                assert primary_lane(r["current_position"])
                assert r["position_url"].startswith("https://")
                assert r["status"] == "Confirmed player evidence"
        assert sum(bool(r["position"]) for r in rows) == 25
        assert sum(r["status"].startswith("Review") for r in rows) == 2
