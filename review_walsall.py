"""2026-12-20 identity review v1. Keep both underlying source rows."""
import sqlite3
from pathlib import Path

db = sqlite3.connect(Path(__file__).parent / 'data/scouting.sqlite3')
target = 'TM:1453897'
card = 'official:category3-cards:walsall:u18:mclloydoben'
opta = 'https://theanalyst.com/players/7091/mclloyd-oben'
with db:
    run = db.execute
    assert run("SELECT dob FROM players WHERE canonical_id=?", (target,)).fetchone() == ('2008-02-19',)
    assert run("SELECT appearances,minutes FROM performances WHERE canonical_id=? AND competition='EFL Trophy' AND season='25/26'", (target,)).fetchone() == (3,67)
    url, digest, w, h = run("SELECT source_url,sha256,width,height FROM player_photo_assets WHERE canonical_id=? AND status='cached'", (card,)).fetchone()
    run("""UPDATE player_photo_assets SET status='cached',local_path=?,source_url=?,sha256=?,width=?,height=?,checked_at=CURRENT_TIMESTAMP,detail=?
           WHERE canonical_id=? AND status='unavailable'""",
        ('data/player_photos/5df90e25fdaff0a4c4a126d0.jpg',url,digest,w,h,'Identity review v1: '+card,target))
    run("INSERT OR IGNORE INTO player_aliases VALUES(?,?,?,?)",(target,'McLloyd Oben',opta,card))
    run("INSERT OR IGNORE INTO player_visibility_exclusions(canonical_id,reason,source_url) VALUES(?,?,?)",
        (card,'Identity review v1: TM:1453897 matches DOB, club, position and Trophy record',opta))
    # Club profiles corroborate the same club and 2026/27 registration.
    for suffix, slug in [('levi-tindall','levi-tindall'), ('adrian-olufolajinmi-oluwande','adrian-oluwande')]:
        cid = 'official:pl-2026-27:bournemouth:u21:' + suffix
        assert run("SELECT 1 FROM academy_memberships WHERE canonical_id=? AND club='Bournemouth' AND squad_level='U21'", (cid,)).fetchone()
        run("INSERT OR IGNORE INTO academy_memberships VALUES(?, 'Bournemouth', 'U18')", (cid,))
        run("INSERT OR IGNORE INTO roster_sources VALUES('Bournemouth','U18',?,?,NULL,?)",
            ('https://www.afcb.co.uk/teams/under-18s/'+slug+'50', 'Official U18 profile 2026/27',
             slug.replace('-', ' ').title()+' / 2026 scholarship, reviewed 2026-12-20 v1'))
    run("""UPDATE academy_teams SET player_count=(SELECT count(distinct canonical_id)
         FROM academy_memberships JOIN visible_players USING(canonical_id) WHERE academy_memberships.club=academy_teams.club AND academy_memberships.squad_level=academy_teams.squad_level)
         """)
    assert run("select count(*) from player_aliases where canonical_id=? and alias='McLloyd Oben'",(target,)).fetchone()==(1,)
