"""Review 2026-12-20 v3. Preserve source rows and map manually checked identities."""
from pathlib import Path
import sqlite3
DB=Path(__file__).parent/'data/scouting.sqlite3'
EFL='https://images.gc.eflservices.co.uk/c0eadad0-aba0-11f1-ab8f-c3717d4e1e2b.pdf'
pairs=[
('Gillingham','Jo Orpwood','Joe Orpwood','2000421986','https://database.footballmanagerblog.org/fm26/players/2000421986-joe-orpwood','DOB 14 Apr 2008 and club profile 134'),
('Doncaster Rovers','Joshua Butler','Josh Butler','2000505671','https://www.doncasterroversfc.co.uk/teams/u18s/Josh-Butler50','Club U18 midfield card'),
('Swindon Town','Josh Terry','Joshua Lewis Terry','2000378218',EFL,'Registered full name and central midfield'),
('Swindon Town','Charlie Summers','Charlie David Summers','2000493932',EFL,'Registered full name, goalkeeper, right foot and height'),
('AFC Wimbledon','Harry Robert Hedges','Harry Hedges','2000396554','https://www.afcwimbledon.co.uk/news/2026/december/07/harry-hedges--on-the-rise/','Club academy progression and EFL registration'),
('AFC Wimbledon','Joe Paul Kirby','Joe Kirby','2000396513','https://www.afcwimbledon.co.uk/news/2026/december/07/loan-watch--kai-jennings-scores-a-stunner/','Club midfielder and EFL registration'),
('Plymouth Argyle','Sebastian Roger Campbell','Seb Campbell','2000469443','https://www.pafc.co.uk/player/336','Registered midfielder and club card'),
('Grimsby Town','Kristian Lee Catchpole','Kristian Catchpole','2000462978','https://gtfc.co.uk/catchpole-signs-first-professional-contract/','Club professional contract and EFL registration'),
('Walsall','Stan Straw','Stanley Thomas Straw','2000396463','https://www.saddlers.co.uk/news/2026/november/03/stan-straw-extends-loan-with-redditch-united/','EFL registration and professional contract, centre-back'),
('Walsall','Stan Straw','Stanley Straw','1453896','https://www.transfermarkt.us/stan-straw/profil/spieler/1453896','TM names Stanley Straw, Walsall official U18 defender card')]
def migrate(db):
 run=db.execute
 def lookup(club,n):
  rows=run("select canonical_id from players where club=? and player_name=?",(club,n)).fetchall()
  if len(rows)!=1: raise ValueError(n)
  return rows[0][0]
 run("create table if not exists identity_review_v3(source_id text primary key,target_id text,external_id text,evidence text,reason text,reviewed text)")
 for c,primary,alias,key,url,reason in pairs:
  target=lookup(c,primary);src=lookup(c,alias)
  if run("select 1 from identity_review_v3 where source_id=?",(src,)).fetchone():continue
  if key!='1453896':
   for cid in (src,target):
    links=run("""select efem_id from efem_enrichment where canonical_id=? and status='complete'
         union select profile_url from footyshoe_enrichment where canonical_id=? and status='complete'
         union select source_url from scouting_workbook_attributes where canonical_id=?""",(cid,)*3)
    if not any(key in str(v) for v, in links):raise ValueError(cid)
  elif target!='TM:1453896' or not src.endswith(':stanleystraw'):raise ValueError(src)
  for table in ['performances','transfers','injuries','market_values','official_match_evidence']:
   if run(f"select 1 from {table} where canonical_id=?",(src,)).fetchone():raise ValueError((table,src))
  run("insert into identity_review_v3 values(?,?,?,?,?,'2026-12-20')",(src,target,key,url,reason))
  run("insert or ignore into player_aliases values(?,?,?,?)",(target,alias,url,src))
  run("insert or ignore into academy_memberships select ?,club,squad_level from academy_memberships where canonical_id=?",(target,src))
  for table in ['scouting_workbook_profiles','scouting_workbook_attributes','scouting_workbook_profile_metrics','scouting_workbook_radar_axes','official_club_profiles','player_photo_sources']:
   cols=[v[1] for v in run(f'pragma table_info({table})')]
   fields=','.join('?' if v=='canonical_id' else '"'+v+'"' for v in cols)
   run(f"insert or ignore into {table} select {fields} from {table} where canonical_id=?",(target,src))
  if alias in ('Josh Butler','Seb Campbell','Stanley Straw'):
   photo=run("select local_path,source_url,sha256,width,height from player_photo_assets where canonical_id=? and status='cached'",(src,)).fetchone()
   if photo and not run("select 1 from photo_review_rejections where image_url=?",(photo[1],)).fetchone():
    run("""update player_photo_assets set local_path=?,source_url=?,sha256=?,width=?,height=?,status='cached',checked_at=CURRENT_TIMESTAMP,detail=? where canonical_id=? and status!='cached'""",(*photo,'Official card from '+src,target))
  run("insert into player_visibility_exclusions(canonical_id,reason,source_url) values(?,?,?)",(src,'v3 linked to '+target+' / '+reason,url))
 club='Crewe Alexandra'
 match='https://www.crewealex.net/news/2026/december/02/fa-youth-cup---blackburn-0-crewe-1/'
 opponent='https://www.rovers.co.uk/news/2026/december/02/report--rovers-under-18s-0-1-crewe-alexandra-under-18s/'
 roster='https://youthhawk.co.uk/wiki/Blackburn_Rovers_0-1_Crewe_Alexandra_%282026-27_FA_Youth_Cup%29'
 for link,label in [(match,'Club starting XI and bench'),(opponent,'Opponent confirms unused substitutes'),(roster,'Secondary full-name cross-check')]:
  run("insert or ignore into roster_sources values(?,'U18',?,'FA Youth Cup 2026/27','2026-12-02',?)",(club,link,label))
 starters='Luke Unsworth,Gael Nsenga,Bobby Curran,Tom Graves,Morgan Laws-Randall,Zlatan Etuhu,Max Wilson,Ryan Chadwick,Lucas Swann,Joel Ewusi,Noah Bell'.split(',')
 bench='Leon Maiden,Zane Whelan,Seb Scott-Phillips,Jacob Worthington,Kian Taylor,Luca Ceraolo'.split(',')
 for name in starters+bench:
  if not run("select 1 from players where club=? and player_name=?",(club,name)).fetchone():
   cid='official:crewe:u18:20261202:'+name.lower().replace(' ','-')
   run("insert into players(canonical_id,player_name,club,academy_clubs,active_squads,academy_category,source_scope) values(?,?,?,?,'U18','Category 3','FA Youth Cup 2026-12-02 / v3 match squad only')",(cid,name,club,club))
  cid=lookup(club,name)
  run("insert or ignore into academy_memberships values(?,?,'U18')",(cid,club))
  run("insert or ignore into official_match_evidence values(?,?,'2026-12-02','Blackburn Rovers 0-1 Crewe Alexandra','FA Youth Cup',?,?)",(cid,match,'Started' if name in starters else 'Unused substitute','Goal' if name=='Ryan Chadwick' else ''))
 run("""update academy_teams set player_count=(select count(distinct canonical_id) from academy_memberships m join visible_players using(canonical_id) where m.club=academy_teams.club and m.squad_level=academy_teams.squad_level)""")
if __name__=='__main__':
 with sqlite3.connect(DB) as db:migrate(db)
