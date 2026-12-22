"""Local, presentation-only views of verified assistant results."""
from html import escape
from math import cos, sin, pi
import re
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

INK = "#153452"
TEAL = "#087C75"
BLUE = "#416BAC"
PALETTE = [TEAL, BLUE, "#C88430", "#795992", "#668196"]
CSS = """<style>
.scout-answer{background:white;border:1px solid #dce6ed;border-radius:16px;padding:18px 20px;color:#153452;font:15px/1.55 system-ui}
.scout-answer small{display:block;color:#526b80;font-size:12px}
.scout-answer .item{padding:10px 0;border-bottom:1px solid #edf1f4}
.scout-answer .item:last-child{border:0}
.scout-answer .rail{height:9px;background:#eef3f6;border-radius:6px;margin:6px 0;overflow:hidden}
.scout-answer .rail i{display:block;height:100%;border-radius:6px}
.scout-answer .legend{display:flex;flex-wrap:wrap;gap:14px;font-weight:650}
.scout-answer svg{max-height:320px;width:100%}
</style>"""


def name(row):
    label = next((str(row[k]) for k in ('player_name','name','season','academy_category','club',
                  'competition','transfer_date','value_date','from_club') if k in row and pd.notna(row[k])), '')
    return label + (' · Historical' if str(row.get('historical')) in ('1','Yes','True') else '')


def card(content):
    st.html(CSS+'<div class="scout-answer">'+content+'</div>')


def rail(value, color):
    return f'<div class="rail"><i style="width:{min(100,max(0,value)):.2f}%;background:{color}"></i></div>'


def radar(matrix, labels):
    # Geometry only. No numeric skill labels or hover payloads.
    count = len(matrix.columns)
    def point(i, r):
        theta = i*2*pi/count-pi/2
        return 220+110*r*cos(theta),155+110*r*sin(theta)
    def polygon(values, color, opacity):
        coords = ' '.join('%.2f,%.2f'%point(i,v) for i,v in enumerate(values))
        return f'<polygon points="{coords}" fill="{color}" fill-opacity="{opacity}" stroke="{color}" stroke-width="1.6"/>'
    body = '<div class="legend">'+''.join(f'<span style="color:{PALETTE[i]}">● {escape(n)}</span>' for i,n in enumerate(labels))+'</div>'
    body += '<svg viewBox="0 0 440 310" role="img" aria-label="Player profile">'
    for r in (1,.75,.5,.25):
        body += polygon([r]*count,'#dce7ed',.12)
    for i,k in enumerate(matrix.columns):
        x,y = point(i,1.21)
        body += f'<text x="{x}" y="{y}" text-anchor="middle" dominant-baseline="middle" font-family="Arial" font-size="12" fill="{INK}">{escape(str(k))}</text>'
    for i,values in enumerate(matrix.to_numpy()):
        body += polygon(values/100,PALETTE[i],.16)
    return body+'</svg>'


def skill_view(df, features, query, ar):
    matrix = df[features].rename(columns=lambda k:k.removeprefix("skill_"))
    names = [name(row).replace("Historical","سجل تاريخي") if ar else name(row) for _,row in df.iterrows()]
    lead = names[0]
    if len(matrix)>1 and len(features)==1:
        tied=matrix.iloc[:,0].eq(matrix.iloc[0,0]).sum()
        if tied>1:
            st.write("فيه تعادل في الصدارة." if ar else "The leaders are level.")
        else:
            club=df.iloc[0].get("club","")
            st.write(f"{lead} من {club} في الصدارة." if ar else f"{lead} leads for {club}.")
    elif len(matrix)>1:
        gap = matrix.iloc[0]-matrix.iloc[1]
        if gap.max()>0:
            st.write(f"{lead} متفوّق على {names[1]} في {gap.idxmax()}." if ar else
                     f"{lead} has an edge over {names[1]} in {gap.idxmax()}.")
        elif gap.min()==0 and gap.max()==0:
            st.write("الاتنين متساويين في المقارنة دي." if ar else "The first two are level on this comparison.")
        else:
            st.write(f"{names[1]} متفوّق في {gap.idxmin()}." if ar else f"{names[1]} leads on {gap.idxmin()}.")
    elif len(features)>1:
        key=matrix.iloc[0].idxmax()
        term={"Tackling":"التدخلات","Pace":"السرعة","Crossing":"العرضيات","Dribbling":"المراوغة","Positioning":"التمركز","Passing":"التمرير","Anticipation":"توقّع اللعب","Finishing":"إنهاء الهجمات","Decisions":"اتخاذ القرار","Acceleration":"التسارع","First Touch":"اللمسة الأولى","Vision":"الرؤية","Stamina":"التحمل"}.get(key,key)
        st.write(f"أبرز نقاط قوته في المقارنة دي هي {term}." if ar else
                 f"{lead} stands out most for {matrix.iloc[0].idxmax()}.")
    if len(names)==1 and len(features)==1:
        st.write(lead)
    if len(names)<=3 and 3<=len(features)<=10 and not re.search("bars|أعمدة",query,re.I):
        legend,svg=radar(matrix,names).split("<svg ",1)
        with st.container(border=True,width=500):
            st.html(CSS+'<div class="scout-answer" style="border:0;padding:0;background:transparent">'+legend+'</div>')
            st.image('<svg xmlns="http://www.w3.org/2000/svg" width="440" height="310" '+svg,width=440)
        return
    if len(names)<=3 and len(features)>1:
        html='<div class="legend">'+''.join(f'<span style="color:{PALETTE[i]}">● {escape(n)}</span>' for i,n in enumerate(names))+'</div>'
        for k in matrix.columns:
            html+='<div class="item">'+escape(k)+''.join(rail(v,PALETTE[i]) for i,v in enumerate(matrix[k]))+'</div>'
        card(html)
        return
    shortlist = ''
    for i,(_,row) in enumerate(df.iterrows()):
        title=escape(names[i])
        club=escape(str(row.get('club','')))
        shortlist+=f'<div class="item"><b>{title}</b><small>{club}</small>'
        if len(features)==1:
            shortlist+=rail(matrix.iloc[i,0],TEAL if i==0 else BLUE)
        else:
            shortlist+='<div style="display:flex;gap:10px;flex-wrap:wrap">'
            for k,v in matrix.iloc[i].items():
                shortlist+=f'<div style="flex:1;min-width:96px"><small>{escape(k)}</small>{rail(v,TEAL)}</div>'
            shortlist+='</div>'
        shortlist+='</div>'
    card(shortlist)


def show(query, result, plan):
    message,df=result
    ar=bool(re.search("[ء-ي]",query))
    plan=plan or {}
    if df is None or df.empty:
        if message:
            st.write(message.split("\n\n")[0][:240])
        return
    title=plan.get('title','')
    if title and not re.search(r"[%٪]|weights|الأوزان|طريقة الحساب",title,re.I):
        st.markdown('**'+title+'**')
    features=[k for k in df if k.startswith('skill_')]
    if len(df)>10 and not any(k in df for k in ("season","value_date","transfer_date")):
        start=st.pills("Results",list(range(0,len(df),10)),
            format_func=lambda x:f"{x+1}–{min(x+10,len(df))}",default=0,
            label_visibility="collapsed",key=f"visual_page_{plan.get('turn',0)}") or 0
        df=df.iloc[start:start+10]
    if features and df[features].notna().all().all():
        skill_view(df,features,query,ar)
        return
    numbers=[k for k in df.select_dtypes(include="number") if not re.search(
        r"rank|historical|_id|eligible|total_in_role|score|rating|^age$",k,re.I)]
    labels=[name(row) for _,row in df.iterrows()]
    if not any(labels):
        category=next((k for k in df if df[k].dtype=='object' and k not in ('canonical_id','historical')),None)
        if category:
            labels=df[category].astype(str).tolist()
    if not numbers:
        fields=['club','position','season','from_club','to_club','transfer_date','nationality','foot','dob','age','contract_expiry','market_value','injury']
        cards=[]
        for i,(_,r) in enumerate(df.iterrows()):
            text=' · '.join(escape(str(r[k])) for k in fields if k in r and pd.notna(r[k]) and str(r[k])!=labels[i])
            if labels[i] or text:
                cards.append(f'<div class="item"><b>{escape(labels[i])}</b><small>{text}</small></div>')
        if cards:
            card(''.join(cards))
        else:
            st.info('لا توجد نتيجة قابلة للعرض.' if ar else 'No displayable result.')
        return
    metric='metric_value' if 'metric_value' in numbers else numbers[0]
    unit=metric.replace('_',' ').title()
    if not title and len(df)>1:
        st.markdown('**'+('الهدافون' if ar and metric=='recorded_goals' else unit)+'**')
    if len(df)==1:
        row=df.iloc[0]
        card(f'<b>{escape(labels[0])}</b><div style="display:flex;flex-wrap:wrap;gap:20px">'+''.join(
            f'<div><small>{escape(k.replace("_"," ").title())}</small><strong style="color:{TEAL};font-size:25px">{row[k]:g}</strong></div>'
            for k in numbers if pd.notna(row[k]))+'</div>')
        return
    trend=next((k for k in ('season','value_date','transfer_date','year') if k in df and df[k].nunique()>1),None)
    fig=go.Figure()
    if trend and (df[trend].is_unique or 'player_name' in df and not df.player_name.is_unique):
        groups=df.groupby('player_name') if 'player_name' in df and not df.player_name.is_unique else [(unit,df)]
        for i,(label,rows) in enumerate(groups):
            rows=rows.sort_values(trend)
            fig.add_scatter(x=rows[trend],y=rows[metric],name=str(label),mode='lines+markers',
                            line=dict(color=PALETTE[i%5],width=3),hovertemplate='%{x} · %{y}<extra></extra>')
            if i==0 and rows[metric].notna().any():
                peak=rows.loc[rows[metric].idxmax(),trend]
                prefix = str(label)+" · " if label!=unit else ""
                st.write(prefix+(f"أعلى قيمة كانت في {peak}." if ar else f"The peak was in {peak}."))
        height=290
    elif len(numbers)>1 and re.search('scatter|علاقة|ارتباط|تشتت',query,re.I):
        x,y=numbers[:2]
        fig.add_scatter(x=df[x],y=df[y],text=labels,mode='markers',marker=dict(size=11,color=TEAL),
                        hovertemplate='%{text}<br>%{x} · %{y}<extra></extra>')
        fig.update_xaxes(title=x.replace('_',' '))
        fig.update_yaxes(title=y.replace('_',' '))
        height=310
    else:
        if len(set(labels))<len(labels):
            labels=[f"{v} · {i+1}" for i,v in enumerate(labels)]
        if df[metric].notna().any() and df[metric].nunique()>1:
            best=df[metric].max()
            tops=[labels[i] for i,v in enumerate(df[metric]) if v==best]
            if 0<len(tops)<=3 and all(tops):
                lead=' و '.join(tops) if ar else ' and '.join(tops)
                if len(tops)==1 and len(df)>1 and df[metric].notna().sum()>1 and df[metric].min()>=0:
                    runner=df[metric].nlargest(2).iloc[-1]
                    if runner>0:
                        edge=(best-runner)/runner
                        if edge>=.01:
                            st.write(f"{lead} متقدّم عن أقرب منافس بفارق {edge:.0%}." if ar else f"{lead} is {edge:.0%} ahead of the next result.")
                        else:
                            st.write(f"{lead} متقدّم بفارق بسيط." if ar else f"{lead} leads by a narrow margin.")
                    else:
                        st.write(lead)
                else:
                    st.write(f"أعلى قيمة عند {lead}." if ar else f"Highest value · {lead}")
        series=[metric]
        if metric!='metric_value' and 'goals' in numbers and 'assists' in numbers:
            series=['goals','assists']
        for i,k in enumerate(series):
            fig.add_bar(x=df[k],y=labels,orientation='h',marker_color=PALETTE[i],name=k.replace('_',' '),
                        hovertemplate='%{y} · %{x}<extra></extra>')
        fig.update_yaxes(autorange='reversed',type='category')
        height=max(180,len(df)*38+50)
    fig.update_layout(height=height,margin=dict(l=8,r=15,t=15,b=15),font=dict(color=INK),
                      showlegend=len(fig.data)>1,legend=dict(orientation="h"),bargap=.4,
                      plot_bgcolor="white",paper_bgcolor="white")
    fig.update_xaxes(automargin=True,gridcolor="#EDF1F4")
    fig.update_yaxes(automargin=True)
    st.plotly_chart(fig,theme=None,width="stretch",key=f"scout_plot_{plan.get('turn',0)}",
                    config={"displayModeBar":False,"scrollZoom":False})
