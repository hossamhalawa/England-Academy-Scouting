"""Preserve all raw imports. Resolve club keys and superseded snapshots for display."""
from collections import defaultdict
from pathlib import Path
import sqlite3
import re


def repair(db):
    db.row_factory=sqlite3.Row
    ids={r['tm_club_id']:r['club'] for r in db.execute("SELECT * FROM clubs")}
    known=defaultdict(set)
    records=list(db.execute("SELECT * FROM performances"))
    def club_id(row):
        match=re.fullmatch(r'\d{4}\|[^|]+\|(\d+)\|False',row['record_key'])
        return match[1] if match else None
    for r in records:
        code=club_id(r)
        if code and r['club']:
            known[code].add(r['club'])
    db.execute("""CREATE TABLE IF NOT EXISTS season_record_review (
        canonical_id TEXT,record_key TEXT,club_key TEXT,resolved_club TEXT,overlap_key TEXT,
        PRIMARY KEY(canonical_id,record_key))""")
    keyed=defaultdict(list)
    for r in records:
        if not r['record_key'].startswith('master:'):
            keyed[r['canonical_id'],r['season'],r['competition']].append(r)
    db.execute("DELETE FROM season_record_review")
    for r in records:
        code=club_id(r)
        club=None
        if not r['club'] and code in ids and len(known[code])==1:
            label=next(iter(known[code]))
            if label.casefold() in {ids[code].casefold(),ids[code].casefold()+' fc'}:
                club=label
        overlap=None
        if r['record_key'].startswith('master:'):
            group=keyed[r['canonical_id'],r['season'],r['competition']]
            candidates=[t for t in group if t['club']==r['club'] or not t['club'] or not r['club']]
            if len(candidates)>1:
                candidates=[t for t in candidates if all(t[k] is not None and r[k] is not None and t[k]>=r[k]
                            for k in ('appearances','minutes','starts','goals','assists'))]
            if len(candidates)==1:
                overlap=candidates[0]['record_key']
        if club or overlap:
            db.execute("INSERT OR REPLACE INTO season_record_review VALUES (?,?,?,?,?)",
                       (r['canonical_id'],r['record_key'],code,club,overlap))
    db.execute("DROP VIEW IF EXISTS reviewed_performances")
    db.execute("""CREATE VIEW reviewed_performances AS SELECT p.canonical_id,p.record_key,p.season,
        coalesce(nullif(p.club,''),a.resolved_club,p.club) club,p.competition,
        p.appearances,p.starts,p.minutes,p.goals,p.assists
        FROM performances p LEFT JOIN season_record_review a USING(canonical_id,record_key)
        WHERE a.overlap_key IS NULL OR NOT EXISTS (
          SELECT 1 FROM performances b WHERE b.canonical_id=p.canonical_id AND b.record_key=a.overlap_key
        )""")
    print(tuple(db.execute("SELECT count(resolved_club),count(overlap_key),count(distinct canonical_id) FROM season_record_review").fetchone()))


if __name__=="__main__":
    with sqlite3.connect(Path(__file__).parent/"data/scouting.sqlite3") as db:
        db.execute("BEGIN IMMEDIATE")
        repair(db)
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
