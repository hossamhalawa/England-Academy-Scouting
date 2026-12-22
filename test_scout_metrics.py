import json
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from scout_metrics import analyse, make_ranks
from scout_assistant import F


def test_custom_metrics():
    path = Path(__file__).resolve().parent / 'data/scouting.sqlite3'
    frame = pd.DataFrame([('a','Pace',50),('a','Passing',80),
                          ('b','Pace',50),('b','Passing',80),
                          ('c','Pace',99),('d','Pace',60),('d','Passing',30)],
                         columns=['canonical_id','attribute','normalized_score'])
    assert dict(make_ranks(frame,{'Pace':40,'Passing':60}))=={'a':1,'b':1,'d':3}
    for weight in [-1,0,float('nan')]:
        try:
            make_ranks(frame,{'Pace':weight})
        except ValueError:
            continue
        raise AssertionError(weight)
    responses = [json.dumps({'sql':'DELETE FROM players'}),
                 json.dumps({'sql':'SELECT COUNT(*) AS players FROM players'})]
    with patch('scout_metrics.model_sql',side_effect=responses) as model:
        result,plan = analyse('how many players?',[],path,lambda:frame,F,'gemini',False)
        assert model.call_count==2 and 'players' in result[0] and plan['sql'].startswith('SELECT')
    with patch('scout_metrics.model_sql',return_value='{"clarification":"No xG available"}'):
        result,plan = analyse('xG?',[],path,lambda:frame,F,'gemini',False)
        assert plan is None and result==('No xG available',None)
