"""Merge verified official Category 3 squad cards into the live scouting DB."""
from __future__ import annotations
import json, re, shutil, sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DB=ROOT/'data'/'scouting.sqlite3'
BACKUP=ROOT/'data'/'scouting.sqlite3.backup-before-category3-cards'
STAGE=Path(r'D:\England_Youth_Staging\category3_official_2026-11-12')

def norm(s:str)->str:
    return re.sub(r'[^a-z0-9]+','',s.casefold())


def card_hold_reason(con, club, row):
    name = row['name'].strip()
    key = f'official:category3-cards:{norm(club)}:u18:{norm(name)}'
    if con.execute("""SELECT 1 FROM roster_person_exclusions
            WHERE player_name=lower(?) AND club=lower(?)
            UNION ALL SELECT 1 FROM roster_exclusions WHERE canonical_id=?
            UNION ALL SELECT 1 FROM player_visibility_exclusions WHERE canonical_id=?""",
            (name,club,key,key)).fetchone():
        return "Excluded roster identity"
    role = " ".join(str(row.get(k) or "") for k in
                    ("role","position","job_title","staff_role","profile_url"))
    if re.search(r"coach|staff|manager|physio|therapist|education|analyst|scientist|head of|assistant|director|kit man|safeguard|medic|recruitment|administrator",role,re.I):
        return "Staff role"
    position = str(row.get("position") or "").strip()
    if not re.search(r"\b(gk|df|mf|fw|cf|at|cb|rb|lb|dm|cm|am|st|goalkeeper|keeper|defender|defence|back|midfield|midfielder|forward|striker|winger|attacker|attack)\b",position,re.I):
        return "No explicit playing position on card"
    return ""

def main():
    if not STAGE.exists(): raise SystemExit('staging path missing')
    shutil.copy2(DB,BACKUP)
    con=sqlite3.connect(DB)
    con.execute('PRAGMA foreign_keys=ON')
    now=datetime.now(timezone.utc).isoformat()
    added=updated=memberships=photos=0; clubs=set(); errors=[]
    try:
        con.execute('''CREATE TABLE IF NOT EXISTS roster_sources(
            club TEXT NOT NULL,squad_level TEXT NOT NULL,source_url TEXT NOT NULL,
            source_title TEXT NOT NULL,published_date TEXT,coverage TEXT NOT NULL,
            PRIMARY KEY(club,squad_level,source_url))''')
        club_names={norm(r[0]):r[0] for r in con.execute('SELECT club FROM clubs WHERE academy_category=?',('Category 3',))}
        for folder in sorted(STAGE.iterdir()):
            f=folder/'official_squad_cards.json'
            if not f.exists(): continue
            club=club_names.get(norm(folder.name.replace('-',' ')))
            # Resolve common slug differences from the manifest title.
            if not club:
                m=folder/'manifest.json'
                if m.exists(): club=club_names.get(norm(json.loads(m.read_text(encoding='utf8')).get('club','')))
            if not club: errors.append(f'unknown club {folder.name}'); continue
            rows=json.loads(f.read_text(encoding='utf8'))
            for row in rows:
                if row.get('squad_level')!='U18' or not row.get('name'): continue
                name=re.sub(r'\s+',' ',row['name']).strip(); key=norm(name)
                reason = card_hold_reason(con, club, row)
                if reason:
                    errors.append(f'{club}: {name} held for review ({reason})')
                    continue
                existing=con.execute('SELECT canonical_id,player_name,image_url FROM players WHERE club=?',(club,)).fetchall()
                match=next((x for x in existing if norm(x[1])==key),None)
                if not match:
                    cid=f'official:category3-cards:{norm(club)}:u18:{key}'
                    con.execute('''INSERT INTO players(canonical_id,player_name,club,tm_current_club,academy_clubs,academy_category,source_scope,has_attributes,position,image_url,image_source,profile_url)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',(cid,name,club,club,club,'Category 3','Official club player profile',0,row.get('position') or None,row.get('photo_url') or None,'Official club squad card',row.get('profile_url') or None))
                    added+=1; canonical_id=cid
                else:
                    canonical_id=match[0]
                    if row.get('position'):
                        con.execute('UPDATE players SET position=COALESCE(NULLIF(position,\'\'),?) WHERE canonical_id=?',(row['position'],canonical_id))
                    if row.get('profile_url'):
                        con.execute('UPDATE players SET profile_url=COALESCE(NULLIF(profile_url,\'\'),?) WHERE canonical_id=?',(row['profile_url'],canonical_id))
                    if not match[2] and row.get('photo_url'):
                        con.execute("UPDATE players SET image_url=?,image_source=? WHERE canonical_id=?",(row['photo_url'],'Official club squad card',canonical_id)); photos+=1
                    updated+=1
                con.execute('INSERT OR IGNORE INTO academy_memberships(canonical_id,club,squad_level) VALUES(?,?,?)',(canonical_id,club,'U18'))
                memberships+=con.execute('SELECT changes()').fetchone()[0]
                if row.get('photo_url'):
                    con.execute('''INSERT OR IGNORE INTO player_photo_assets(canonical_id,local_path,source_url,sha256,width,height,status,checked_at,detail)
                        VALUES(?,?,?,?,?,?,?,?,?)''',(canonical_id,None,row['photo_url'],None,None,None,'remote',now,'Official club squad card photo'))
                    photos+=con.execute('SELECT changes()').fetchone()[0]
                clubs.add(club)
            con.execute("INSERT OR REPLACE INTO roster_sources VALUES(?,?,?,?,?,?)",(club,'U18',next((r.get('squad_url') for r in rows if r.get('squad_url')), ''), 'Official club U18 squad cards', None, 'Official roster cards with player photos'))
            con.execute("UPDATE academy_teams SET roster_status='Official squad cards',player_count=(SELECT COUNT(DISTINCT m.canonical_id) FROM academy_memberships m JOIN visible_players p USING(canonical_id) WHERE m.club=? AND squad_level='U18') WHERE club=? AND squad_level='U18'",(club,club))
        con.commit()
        print(json.dumps({'clubs':len(clubs),'players_added':added,'players_updated':updated,'memberships_added':memberships,'photo_assets_added':photos,'backup':str(BACKUP),'errors':errors},ensure_ascii=False,indent=2))
    except Exception:
        con.rollback(); raise
    finally: con.close()

if __name__=='__main__': main()
