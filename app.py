import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import base64
from datetime import datetime, timedelta
from auth import get_credentials, get_youtube_service, get_analytics_service

st.set_page_config(page_title="Y's Data Channel", layout="wide", page_icon="🎬")

def get_bg_base64():
    try:
        with open("bg.png", "rb") as f:
            return base64.b64encode(f.read()).decode()
    except:
        return None

bg_b64 = get_bg_base64()
bg_style = f"url('data:image/png;base64,{bg_b64}')" if bg_b64 else "linear-gradient(135deg,#050d1f,#071428)"

st.markdown(f"""
<style>
.stApp {{
    background-image: {bg_style};
    background-size: cover;
    background-position: center top;
    background-attachment: fixed;
}}
.stApp::before {{
    content: '';
    position: fixed;
    inset: 0;
    background: linear-gradient(160deg, rgba(2,8,20,0.85) 0%, rgba(4,14,35,0.80) 40%, rgba(2,10,25,0.90) 100%);
    z-index: 0;
    pointer-events: none;
}}
.block-container {{ position: relative; z-index: 1; padding-top: 1rem !important; }}
[data-testid="stSidebar"] {{ display: none; }}
header {{ visibility: hidden; }}

.dash-title {{
    font-size: 2.0rem; font-weight: 700; letter-spacing: 3px;
    color: #fff; text-align: center;
    text-shadow: 0 0 30px rgba(0,212,170,0.8);
    padding: 14px 0 2px;
}}
.dash-sub {{
    text-align: center; color: rgba(0,212,170,0.5);
    font-size: 0.72rem; letter-spacing: 5px; margin-bottom: 20px;
}}
.big-kpi {{
    background: rgba(5,15,35,0.65);
    border: 1px solid rgba(0,212,170,0.35);
    border-radius: 16px;
    backdrop-filter: blur(14px);
    padding: 22px 16px 18px;
    text-align: center;
}}
.big-kpi-icon {{ font-size: 1.8rem; margin-bottom: 6px; }}
.big-kpi-val {{
    color: #00d4aa; font-size: 2.0rem; font-weight: 700;
    text-shadow: 0 0 20px rgba(0,212,170,0.7); line-height: 1.1;
}}
.big-kpi-unit {{ color: rgba(0,212,170,0.6); font-size: 0.85rem; }}
.big-kpi-label {{ color: rgba(120,180,210,0.8); font-size: 0.8rem; margin-top: 6px; }}
.big-kpi-badge {{
    display: inline-block;
    background: rgba(0,212,170,0.15);
    border: 1px solid rgba(0,212,170,0.4);
    border-radius: 20px;
    padding: 3px 12px; color: #00d4aa;
    font-size: 0.72rem; margin-top: 8px; font-weight: 700;
}}
.impact-card {{
    background: linear-gradient(135deg, rgba(0,20,50,0.7), rgba(0,30,60,0.7));
    border: 1px solid rgba(0,229,255,0.3);
    border-radius: 16px; backdrop-filter: blur(14px);
    padding: 22px 20px; text-align: center;
}}
.impact-val {{
    color: #00e5ff; font-size: 1.9rem; font-weight: 700;
    text-shadow: 0 0 20px rgba(0,229,255,0.6);
}}
.impact-label {{ color: rgba(150,220,240,0.85); font-size: 0.82rem; margin-top: 6px; line-height:1.6; }}
.graph-card {{
    background: rgba(5,15,35,0.55);
    border: 1px solid rgba(0,212,170,0.2);
    border-radius: 14px; backdrop-filter: blur(12px);
    padding: 16px 16px 8px;
}}
.graph-title {{
    color: #7ab8d4; font-size: 0.85rem; letter-spacing: 1px;
    margin-bottom: 8px; border-bottom: 1px solid rgba(0,212,170,0.12); padding-bottom: 6px;
}}
hr {{ border-color: rgba(0,212,170,0.12) !important; }}
[data-testid="stCaptionContainer"] {{ color: rgba(80,130,150,0.6) !important; font-size: 0.7rem !important; }}
</style>
""", unsafe_allow_html=True)

TEAL = '#00d4aa'
GRID = 'rgba(0,212,170,0.07)'
CHART_BASE = dict(
    template='plotly_dark',
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(10,20,40,0.5)',
    font=dict(color='#7ab8d4', size=11),
)

# ============================================================
# API
# ============================================================
@st.cache_resource
def init_services():
    creds = get_credentials()
    return get_youtube_service(creds), get_analytics_service(creds)

@st.cache_data(ttl=3600)
def get_channel_info(_yt):
    ch = _yt.channels().list(part='snippet,statistics', mine=True).execute()['items'][0]
    return {
        'subscribers': int(ch['statistics'].get('subscriberCount', 0)),
        'total_views':  int(ch['statistics'].get('viewCount', 0)),
        'video_count':  int(ch['statistics'].get('videoCount', 0)),
        'published_at': ch['snippet']['publishedAt'][:7],
    }

@st.cache_data(ttl=3600)
def get_channel_id(_yt):
    return _yt.channels().list(part='id', mine=True).execute()['items'][0]['id']

@st.cache_data(ttl=3600)
def get_monthly_overview(_analytics, channel_id, start_date, end_date):
    try:
        res = _analytics.reports().query(
            ids=f'channel=={channel_id}',
            startDate=start_date, endDate=end_date,
            metrics='views,estimatedMinutesWatched,subscribersGained',
            dimensions='month', sort='month'
        ).execute()
        rows = res.get('rows', [])
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows, columns=['month','views','watch_minutes','subs_gained'])
        df['views']         = df['views'].astype(int)
        df['watch_minutes'] = df['watch_minutes'].astype(int)
        df['subs_gained']   = df['subs_gained'].astype(int)
        return df
    except Exception as e:
        st.warning(f"月次データ取得エラー: {e}")
        return pd.DataFrame()

# ============================================================
# INIT
# ============================================================
with st.spinner(""):
    try:
        yt, analytics = init_services()
        ch = get_channel_info(yt)
        channel_id = get_channel_id(yt)
    except Exception as e:
        st.error(f"認証エラー: {e}"); st.stop()

start_date = f"{ch['published_at']}-01"
today = datetime.today()
prev_month = (today.replace(day=1) - timedelta(days=1))
end_date = prev_month.replace(day=1).strftime('%Y-%m-01')

with st.spinner("データ読み込み中..."):
    monthly_df = get_monthly_overview(analytics, channel_id, start_date, end_date)

total_watch_min  = int(monthly_df['watch_minutes'].sum()) if not monthly_df.empty else 0
total_watch_h    = total_watch_min // 60
total_watch_h_man= round(total_watch_h / 10000, 1)
life_minutes     = 80 * 365 * 24 * 60
lives_equiv      = round(total_watch_min / life_minutes, 2)
min_per_person   = round(total_watch_min / max(ch['subscribers'], 1), 1)

# ============================================================
# TITLE
# ============================================================
st.markdown('<div class="dash-title">🎬  Y\'s Data  Channel</div>', unsafe_allow_html=True)
st.markdown('<div class="dash-sub">W A T C H  O U R  G R O W T H</div>', unsafe_allow_html=True)

# チャンネル開設からの日数
channel_start = datetime.strptime(ch['published_at'], '%Y-%m')
days_since = (datetime.today() - channel_start).days
years = days_since // 365
remaining_days = days_since % 365
st.markdown(f"""
<div style="text-align:center;margin-bottom:16px;">
  <span style="background:rgba(0,229,255,0.08);border:1px solid rgba(0,229,255,0.2);
               border-radius:20px;padding:5px 20px;font-size:0.8rem;color:rgba(0,229,255,0.7);
               letter-spacing:2px;">
    📅 チャンネル開設から <b style="color:#00e5ff;font-size:1.0rem;">{days_since}</b> 日目
    <span style="color:rgba(0,229,255,0.5);font-size:0.85rem;">（{years}年 {remaining_days}日）</span>
  </span>
</div>
""", unsafe_allow_html=True)

# ============================================================
# KPI：登録者（1行）→ 再生回数・視聴時間（2列）
# ============================================================
TARGET = 100000
progress = min(ch['subscribers'] / TARGET * 100, 100)
remaining = max(TARGET - ch['subscribers'], 0)

# 登録者：1列フル幅
st.markdown(f"""<div class="big-kpi" style="border-color:rgba(0,229,255,0.5);box-shadow:0 0 24px rgba(0,229,255,0.12);margin-bottom:12px;">
    <div class="big-kpi-icon">👥</div>
    <div class="big-kpi-val" style="color:#00e5ff;text-shadow:0 0 20px rgba(0,229,255,0.8);font-size:2.8rem;">{ch['subscribers']:,}<span class="big-kpi-unit" style="color:rgba(0,229,255,0.6);"> 人</span></div>
    <div class="big-kpi-label">チャンネル登録者数</div>
    <div class="big-kpi-badge" style="border-color:rgba(0,229,255,0.5);color:#00e5ff;background:rgba(0,229,255,0.12);">🎉 1万人突破！</div>
    <div style="margin-top:14px;max-width:600px;margin-left:auto;margin-right:auto;">
      <div style="display:flex;justify-content:space-between;font-size:0.75rem;color:rgba(0,229,255,0.5);margin-bottom:5px;">
        <span>🎯 次の目標：10万人で🥈銀の盾GET</span>
        <span>{progress:.1f}%</span>
      </div>
      <div style="background:rgba(0,229,255,0.08);border-radius:10px;height:10px;overflow:hidden;">
        <div style="width:{progress}%;background:linear-gradient(90deg,#00e5ff,#00ff9d);
                    height:100%;border-radius:10px;box-shadow:0 0 10px rgba(0,229,255,0.6);"></div>
      </div>
      <div style="font-size:0.7rem;color:rgba(0,229,255,0.4);margin-top:5px;text-align:right;">
        あと {remaining:,} 人
      </div>
    </div>
</div>""", unsafe_allow_html=True)

# 再生回数・視聴時間：2列
k2, k3 = st.columns(2)

with k2:
    st.markdown(f"""<div class="big-kpi" style="border-color:rgba(0,255,157,0.5);box-shadow:0 0 24px rgba(0,255,157,0.10);">
        <div class="big-kpi-icon">▶️</div>
        <div class="big-kpi-val" style="color:#00ff9d;text-shadow:0 0 20px rgba(0,255,157,0.8);">{ch['total_views']:,}<span class="big-kpi-unit" style="color:rgba(0,255,157,0.6);"> 回</span></div>
        <div class="big-kpi-label">総再生回数</div>
        <div class="big-kpi-badge" style="border-color:rgba(0,255,157,0.5);color:#00ff9d;background:rgba(0,255,157,0.10);">累計 {ch['total_views']//10000}万回超え</div>
    </div>""", unsafe_allow_html=True)

with k3:
    st.markdown(f"""<div class="big-kpi" style="border-color:rgba(255,215,0,0.5);box-shadow:0 0 24px rgba(255,215,0,0.10);">
        <div class="big-kpi-icon">⏱️</div>
        <div class="big-kpi-val" style="color:#ffd700;text-shadow:0 0 20px rgba(255,215,0,0.8);">{total_watch_h_man}<span class="big-kpi-unit" style="color:rgba(255,215,0,0.6);"> 万時間</span></div>
        <div class="big-kpi-label">累計視聴時間</div>
        <div class="big-kpi-badge" style="border-color:rgba(255,215,0,0.5);color:#ffd700;background:rgba(255,215,0,0.10);">合計 {total_watch_h:,} 時間</div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ============================================================
# 中段：グラフ2つ
# ============================================================
g1, g2 = st.columns(2)

with g1:
    st.markdown('<div class="graph-card"><div class="graph-title">📈  月別再生回数の推移</div>', unsafe_allow_html=True)
    if not monthly_df.empty:
        fig1 = go.Figure()
        fig1.add_trace(go.Scatter(
            x=monthly_df['month'], y=monthly_df['views'],
            mode='lines+markers',
            line=dict(color='#00ff9d', width=2.5),
            marker=dict(color='#00ff9d', size=6),
            fill='tozeroy', fillcolor='rgba(0,255,157,0.07)',
            hovertemplate='%{x}<br>%{y:,}回<extra></extra>'
        ))
        fig1.update_layout(
            **CHART_BASE, height=260,
            margin=dict(t=10, b=30, l=40, r=10),
            yaxis=dict(gridcolor=GRID, zeroline=False, tickformat=','),
            xaxis=dict(gridcolor='rgba(0,0,0,0)', tickangle=-45, nticks=8),
            showlegend=False,
        )
        st.plotly_chart(fig1, use_container_width=True)
    st.markdown('</div>', unsafe_allow_html=True)

with g2:
    st.markdown('<div class="graph-card"><div class="graph-title">📊  月別 登録者増加数の推移</div>', unsafe_allow_html=True)
    if not monthly_df.empty:
        fig2 = go.Figure()
        fig2.add_trace(go.Bar(
            x=monthly_df['month'], y=monthly_df['subs_gained'],
            marker=dict(
                color=monthly_df['subs_gained'],
                colorscale=[[0,'rgba(0,80,200,0.7)'],[0.5,'rgba(0,229,255,0.85)'],[1,'rgba(0,255,157,0.95)']],
                line=dict(width=0),
            ),
            hovertemplate='%{x}<br>+%{y:,}人<extra></extra>'
        ))
        fig2.update_layout(
            **CHART_BASE, height=260,
            margin=dict(t=10, b=30, l=40, r=10),
            yaxis=dict(gridcolor=GRID, zeroline=False, tickformat=','),
            xaxis=dict(gridcolor='rgba(0,0,0,0)', tickangle=-45, nticks=8),
            showlegend=False,
        )
        st.plotly_chart(fig2, use_container_width=True)
    st.markdown('</div>', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ============================================================
# 下段：3つのインパクト指標
# ============================================================
i1, i2, i3 = st.columns(3)

with i1:
    st.markdown(f"""<div class="impact-card" style="border-color:rgba(255,120,0,0.5);box-shadow:0 0 20px rgba(255,120,0,0.08);">
        <div style="color:rgba(255,120,0,0.7);font-size:0.72rem;letter-spacing:2px;margin-bottom:10px;">👤 PER PERSON</div>
        <div class="impact-val" style="color:#ff7800;text-shadow:0 0 16px rgba(255,120,0,0.7);">{round(min_per_person/60,1):,.1f}<span style="font-size:1.1rem;"> 時間</span></div>
        <div class="impact-label" style="color:rgba(255,180,100,0.8);">登録者1人あたりの<br>平均累計視聴時間</div>
    </div>""", unsafe_allow_html=True)

with i2:
    st.markdown(f"""<div class="impact-card" style="border-color:rgba(255,0,180,0.4);box-shadow:0 0 20px rgba(255,0,180,0.07);">
        <div style="color:rgba(255,0,180,0.6);font-size:0.72rem;letter-spacing:2px;margin-bottom:10px;">🌍 TOTAL IMPACT</div>
        <div class="impact-val" style="color:#ff44cc;text-shadow:0 0 16px rgba(255,0,180,0.7);">{total_watch_h:,}<span style="font-size:1.1rem;"> 時間</span></div>
        <div class="impact-label" style="color:rgba(255,150,220,0.8);">全視聴者が使った時間の合計<br><span style="color:rgba(255,100,200,0.5);font-size:0.78rem;">＝ 人間 {lives_equiv} 人分の一生</span></div>
    </div>""", unsafe_allow_html=True)

with i3:
    st.markdown(f"""<div class="impact-card" style="border-color:rgba(0,229,255,0.4);box-shadow:0 0 20px rgba(0,229,255,0.07);">
        <div style="color:rgba(0,229,255,0.6);font-size:0.72rem;letter-spacing:2px;margin-bottom:10px;">📹 CONTENT</div>
        <div class="impact-val" style="color:#00e5ff;text-shadow:0 0 16px rgba(0,229,255,0.7);">{ch['video_count']}<span style="font-size:1.1rem;"> 本</span></div>
        <div class="impact-label" style="color:rgba(100,210,240,0.8);">公開動画数<br><span style="color:rgba(0,180,220,0.5);font-size:0.78rem;">チャンネル開設 {ch['published_at']} から</span></div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)
st.caption(f"データ取得: {datetime.now().strftime('%Y-%m-%d %H:%M')}  ·  YouTube Analytics API  ·  チャンネル開設から累計")
