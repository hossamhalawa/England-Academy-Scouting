import sqlite3
from pathlib import Path

STAFF = {
    "Sean Hall": "Lead Foundation Phase Coach",
    "Edward Rollason": "Head of Education and SEPco",
}


def apply(db):
    for name, role in STAFF.items():
        slug = name.lower().replace(" ", "")
        key = "official:category3-cards:cheltenhamtown:u18:" + slug
        url = "https://www.ctfc.com/teams/u18s/" + slug
        row = db.execute("SELECT player_name,club FROM players WHERE canonical_id=?", (key,)).fetchone()
        if row and row != (name, "Cheltenham Town"):
            raise ValueError("Roster identity changed")
        evidence = f"{role} | {url} | archived club profile 2026-11-12"
        db.execute("""INSERT INTO player_visibility_exclusions(canonical_id,reason,source_url)
            VALUES (?,?,?) ON CONFLICT(canonical_id) DO UPDATE SET
            reason=excluded.reason,source_url=excluded.source_url""", (key,role,url))
        db.execute("INSERT OR REPLACE INTO roster_person_exclusions VALUES (?, 'cheltenham town', ?)",
                   (name.lower(), evidence))
        db.execute("""INSERT OR REPLACE INTO roster_exclusions
            (canonical_id,exclusion_reason,evidence_note) VALUES (?,?,?)""",(key,role,evidence))
    db.execute("""UPDATE academy_teams SET player_count=(
        SELECT COUNT(DISTINCT m.canonical_id) FROM academy_memberships m
        JOIN visible_players p USING(canonical_id)
        WHERE m.club=academy_teams.club AND m.squad_level=academy_teams.squad_level)
        WHERE club='Cheltenham Town' AND squad_level='U18'""")
    # Original age remains in the provenance table. A later verified value wins.
    db.execute("""UPDATE players SET age=NULL
        WHERE NULLIF(TRIM(dob),'') IS NULL AND EXISTS (
        SELECT 1 FROM category3_v51_age_provenance a WHERE a.canonical_id=players.canonical_id
        AND age_source_type IN ('AGE_COHORT_PROXY_UNVERIFIED','FM26_GAME_AGE_ONLY')
        AND age_numeric=players.age)
        AND NOT EXISTS (SELECT 1 FROM verified_player_field_evidence e
            WHERE e.canonical_id=players.canonical_id AND e.field_name='age')""")
    print("Unverified age rows cleared:", db.execute("SELECT changes()").fetchone()[0])
    if db.execute("PRAGMA integrity_check").fetchone()!=("ok",):
        raise ValueError("Database integrity check failed")


if __name__=="__main__":
    with sqlite3.connect(Path(__file__).parent/"data/scouting.sqlite3") as db:
        apply(db)
