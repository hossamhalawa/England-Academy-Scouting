from pathlib import Path
import sqlite3
from import_category3_official_cards import card_hold_reason
from review_staff_records import STAFF


def test_roster():
    db = sqlite3.connect(":memory:")
    with sqlite3.connect((Path(__file__).parent/"data/scouting.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as src:
        src.backup(db)
    for name in STAFF:
        club = "Cheltenham Town"
        assert card_hold_reason(db,club,{"name":name,"position":"Defender"})
        db.execute("INSERT INTO players(canonical_id,player_name,club) VALUES(?,?,?)",("fixture:"+name,name,club))
        assert not db.execute("SELECT 1 FROM visible_players WHERE player_name=? AND club=?",(name,club)).fetchone()
    for pos in ["","Head of Education","Goalkeeper Coach","Assistant Manager"]:
        assert card_hold_reason(db,club,{"name":"Test","position":pos})
    assert not card_hold_reason(db,club,{"name":"Test","position":"Goalkeeper"})
    assert not db.execute("""SELECT 1 FROM visible_players p JOIN roster_person_exclusions e
        ON lower(trim(p.player_name))=e.player_name AND lower(trim(p.club))=e.club""").fetchone()
    assert not db.execute("""SELECT 1 FROM visible_players p JOIN category3_v51_age_provenance a USING(canonical_id)
        WHERE NULLIF(trim(dob),'') IS NULL AND age_numeric=p.age
        AND age_source_type IN ('AGE_COHORT_PROXY_UNVERIFIED','FM26_GAME_AGE_ONLY')
        AND NOT EXISTS (SELECT 1 FROM verified_player_field_evidence e
        WHERE e.canonical_id=p.canonical_id AND field_name='age')""").fetchone()
    db.close()
