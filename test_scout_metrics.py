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


def test_visuals():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("""
from scout_visuals import show
import pandas as pd
df=pd.DataFrame([dict(player_name='Test',skill_Pace=79,skill_Passing=67,skill_Finishing=60)])
show('رادار',('hidden formula',df),{})
show('season',('',pd.DataFrame({'season':['24/25','25/26'],'goals':[3,5]})),{})
""",default_timeout=40).run()
    assert not app.exception and not app.dataframe
    assert app.get("image") and app.get("plotly_chart")
    assert all("hidden formula" not in m.value for m in app.markdown)


def test_arabic_dm_radar():
    from scout_metrics import normalize_role_filter, role_shortlist
    from scout_assistant import norm
    from streamlit.testing.v1 import AppTest
    query = "ابتكر مؤشر لاختيار أفضل 3 لاعبين وسط دفاعي في كات 3 واعرضهم على رادار."
    assert normalize_role_filter("p.position = 'DM'") == "p.lane = 'DM'"
    assert normalize_role_filter("position='Left-Back'") == "position='Left-Back'"
    assert role_shortlist(norm(query), F)
    assert not role_shortlist(norm(query+" تحت 18"), F)
    app = AppTest.from_file(str(Path(__file__).with_name("app.py")),default_timeout=120)
    app.session_state["nav"]="Scout Assistant"
    app.run()
    app.chat_input[0].set_value(query).run()
    result = app.session_state["scout_chat"][-1][1][1]
    assert not app.exception and not app.dataframe and len(app.get("image")) == 1
    assert result.player_name.nunique()==3
