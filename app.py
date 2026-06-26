import streamlit as st
import pandas as pd
import plotly.express as px
import numpy as np
import os
import requests
from datetime import date

DATA_DIR = os.path.dirname(__file__)

st.set_page_config(page_title="PB 매출 대시보드", layout="wide", page_icon="📊")

st.markdown(
    """
    <style>
    .block-container {
        padding-left: 2rem !important;
        padding-right: 3rem !important;
        padding-top: 2rem !important;
    }
    [data-testid="stHorizontalBlock"] {
        margin-top: 1rem !important;
        margin-bottom: 1rem !important;
    }
    hr {
        margin-top: 2rem !important;
        margin-bottom: 2rem !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── 날씨 데이터 ──────────────────────────────────────────────────────────────

WEATHER_DESC = {
    0: ("☀️", "맑음"),        1: ("🌤️", "대체로 맑음"),  2: ("⛅", "구름 조금"),
    3: ("☁️", "흐림"),        45: ("🌫️", "안개"),        48: ("🌫️", "안개"),
    51: ("🌦️", "이슬비"),    53: ("🌦️", "이슬비"),     55: ("🌧️", "이슬비"),
    61: ("🌧️", "비"),        63: ("🌧️", "비"),          65: ("🌧️", "강한 비"),
    71: ("🌨️", "눈"),        73: ("🌨️", "눈"),          75: ("❄️", "강한 눈"),
    80: ("🌦️", "소나기"),    81: ("🌧️", "소나기"),      82: ("⛈️", "강한 소나기"),
    95: ("⛈️", "뇌우"),      96: ("⛈️", "뇌우+우박"),   99: ("⛈️", "뇌우+우박"),
}

@st.cache_data(ttl=1800)
def fetch_seoul_weather():
    try:
        url = (
            "https://api.open-meteo.com/v1/forecast"
            "?latitude=37.5665&longitude=126.9780"
            "&current=temperature_2m,apparent_temperature,weathercode"
            "&hourly=temperature_2m"
            "&timezone=Asia%2FSeoul"
            "&forecast_days=1"
        )
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None

# ── 데이터 로드 ───────────────────────────────────────────────────────────────

@st.cache_data
def load_data():
    product = pd.read_excel(os.path.join(DATA_DIR, "B마트_상품마스터_더미데이터.xlsx"))
    orders  = pd.read_excel(os.path.join(DATA_DIR, "B마트_주문데이터_더미데이터.xlsx"))
    df = orders.merge(product, on="product_id", how="left")
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["year_month"] = df["order_date"].dt.to_period("M").astype(str)
    df["is_pb_bool"] = df["is_pb"] == "Y"
    return df

raw = load_data()

# ── 사이드바 필터 ─────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("🔍 필터")
    st.markdown("---")

    # 기간
    all_months = sorted(raw["year_month"].unique())
    st.markdown("**📅 기간 (월)**")
    sel_months = st.multiselect(
        label="기간 선택",
        options=all_months,
        default=all_months,
        label_visibility="collapsed",
    )

    st.markdown("**👥 고객 세그먼트**")
    seg_options = ["신규", "재구매", "VIP"]
    sel_segs = st.multiselect(
        label="세그먼트 선택",
        options=seg_options,
        default=seg_options,
        label_visibility="collapsed",
    )

    st.markdown("**📍 지역**")
    all_regions = sorted(raw["region"].unique())
    sel_regions = st.multiselect(
        label="지역 선택",
        options=all_regions,
        default=all_regions,
        label_visibility="collapsed",
    )

    st.markdown("**📦 카테고리**")
    all_cats = sorted(raw["category"].unique())
    sel_cats = st.multiselect(
        label="카테고리 선택",
        options=all_cats,
        default=all_cats,
        label_visibility="collapsed",
    )

    st.markdown("---")
    if st.button("🔄 필터 초기화", use_container_width=True):
        st.rerun()

    st.caption(f"전체 {len(raw):,}건 중")

# ── 필터 적용 ─────────────────────────────────────────────────────────────────

# 선택 항목이 하나라도 비어 있으면 빈 df 방지 → 전체로 대체
sel_months  = sel_months  or all_months
sel_segs    = sel_segs    or seg_options
sel_regions = sel_regions or all_regions
sel_cats    = sel_cats    or all_cats

df = raw[
    raw["year_month"].isin(sel_months) &
    raw["customer_segment"].isin(sel_segs) &
    raw["region"].isin(sel_regions) &
    raw["category"].isin(sel_cats)
].copy()

pb_df = df[df["is_pb_bool"]]

# 필터 적용 건수 사이드바에 표시
st.sidebar.caption(f"**{len(df):,}건** 표시 중")

# ── 상수 ─────────────────────────────────────────────────────────────────────

SEG_ORDER = ["신규", "재구매", "VIP"]
PALETTE   = {"신규": "#4C72B0", "재구매": "#55A868", "VIP": "#C44E52"}
BAR_GAP   = 0.524
CHART_H   = 270
MARGIN    = dict(t=20, b=30, l=55, r=20)

# ── 빈 데이터 가드 ────────────────────────────────────────────────────────────

if df.empty:
    st.warning("선택한 필터 조건에 해당하는 데이터가 없습니다. 필터를 조정해 주세요.")
    st.stop()

# ── 헤더 ─────────────────────────────────────────────────────────────────────

st.title("📊 PB 매출 대시보드")
st.caption("배민 B마트 | 고객 세그먼트별 PB 상품 매출 증가 전략 수립")

# ── 서울 날씨 ─────────────────────────────────────────────────────────────────

weather = fetch_seoul_weather()

if weather:
    cur       = weather["current"]
    temp      = cur["temperature_2m"]
    feels     = cur["apparent_temperature"]
    wcode     = cur["weathercode"]
    emoji, desc = WEATHER_DESC.get(wcode, ("🌡️", "알 수 없음"))

    # 오늘 시간별 기온 데이터프레임
    today_str = date.today().strftime("%Y-%m-%d")
    hourly_df = pd.DataFrame({
        "time": weather["hourly"]["time"],
        "temp": weather["hourly"]["temperature_2m"],
    })
    hourly_df = hourly_df[hourly_df["time"].str.startswith(today_str)].copy()
    hourly_df["hour"] = hourly_df["time"].str[11:16]   # "HH:MM"

    st.markdown("---")
    st.markdown("#### 🌡️ 서울 현재 날씨")

    w_col1, w_col2, w_col3, w_col4 = st.columns([1, 1, 1, 3])

    with w_col1:
        st.metric("현재 기온", f"{temp}°C")
    with w_col2:
        st.metric("체감 기온", f"{feels}°C")
    with w_col3:
        st.metric("날씨", f"{emoji} {desc}")
    with w_col4:
        fig_w = px.line(
            hourly_df, x="hour", y="temp",
            markers=True,
            labels={"hour": "시각", "temp": "기온 (°C)"},
            title="오늘의 시간별 기온",
        )
        fig_w.update_traces(line_color="#E07B54", marker_color="#E07B54")
        fig_w.update_layout(
            height=160,
            margin=dict(t=30, b=10, l=40, r=10),
            title_font_size=12,
            xaxis=dict(tickangle=-45, tickfont_size=10),
            yaxis=dict(tickfont_size=10),
        )
        st.plotly_chart(fig_w, use_container_width=True)
else:
    st.caption("날씨 정보를 불러올 수 없습니다.")

st.markdown("<br>", unsafe_allow_html=True)
st.markdown("---")

# ── KPI 카드 ─────────────────────────────────────────────────────────────────

total_rev = df["net_sales"].sum()
pb_rev    = pb_df["net_sales"].sum()
pb_rate   = (pb_df["order_id"].nunique() / df["order_id"].nunique() * 100) if len(df) else 0
avg_aov   = pb_df["net_sales"].mean() if len(pb_df) else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("전체 매출",              f"₩{total_rev:,.0f}")
c2.metric("PB 매출",                f"₩{pb_rev:,.0f}")
c3.metric("PB 구매 비율 (주문 기준)", f"{pb_rate:.1f}%")
c4.metric("PB 평균 객단가",          f"₩{avg_aov:,.0f}")

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 행 1 : PB 구매율 | PB 객단가
# ══════════════════════════════════════════════════════════════════════════════

col_a, col_b = st.columns(2, gap="large")

with col_a:
    st.markdown("**① 세그먼트별 PB 상품 구매율**")
    rate_data = (
        df.groupby("customer_segment")
        .apply(lambda g: g["is_pb_bool"].mean() * 100, include_groups=False)
        .reset_index().rename(columns={0: "pb_rate"})
    )
    rate_data["customer_segment"] = pd.Categorical(
        rate_data["customer_segment"], categories=SEG_ORDER, ordered=True
    )
    rate_data = rate_data.sort_values("customer_segment")

    fig1 = px.bar(
        rate_data, x="customer_segment", y="pb_rate",
        color="customer_segment", color_discrete_map=PALETTE,
        text=rate_data["pb_rate"].map(lambda v: f"{v:.1f}%"),
        labels={"customer_segment": "세그먼트", "pb_rate": "PB 구매율 (%)"},
    )
    fig1.update_traces(textposition="outside")
    fig1.update_layout(
        showlegend=False, yaxis_range=[0, 105],
        height=CHART_H, margin=MARGIN, bargap=BAR_GAP,
    )
    st.plotly_chart(fig1, use_container_width=True)

with col_b:
    st.markdown("**② 세그먼트별 PB 상품 평균 객단가**")
    aov_data = (
        pb_df.groupby("customer_segment")["net_sales"]
        .mean().reset_index().rename(columns={"net_sales": "aov"})
    )
    aov_data["customer_segment"] = pd.Categorical(
        aov_data["customer_segment"], categories=SEG_ORDER, ordered=True
    )
    aov_data = aov_data.sort_values("customer_segment")

    fig2 = px.bar(
        aov_data, x="customer_segment", y="aov",
        color="customer_segment", color_discrete_map=PALETTE,
        text=aov_data["aov"].map(lambda v: f"₩{v:,.0f}"),
        labels={"customer_segment": "세그먼트", "aov": "평균 객단가 (₩)"},
    )
    fig2.update_traces(textposition="outside")
    fig2.update_layout(
        showlegend=False,
        height=CHART_H, margin=MARGIN, bargap=BAR_GAP,
    )
    st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 행 2 : 월별 추이 | PB vs 일반 매출
# ══════════════════════════════════════════════════════════════════════════════

col_c, col_d = st.columns(2, gap="large")

with col_c:
    st.markdown("**③ 월별 × 세그먼트별 PB 매출 추이**")
    monthly_seg = (
        pb_df.groupby(["year_month", "customer_segment"])["net_sales"]
        .sum().reset_index()
    )
    monthly_seg["customer_segment"] = pd.Categorical(
        monthly_seg["customer_segment"], categories=SEG_ORDER, ordered=True
    )
    fig3 = px.line(
        monthly_seg.sort_values(["year_month", "customer_segment"]),
        x="year_month", y="net_sales",
        color="customer_segment", color_discrete_map=PALETTE, markers=True,
        labels={"year_month": "월", "net_sales": "PB 매출 (₩)", "customer_segment": "세그먼트"},
    )
    fig3.update_layout(height=CHART_H, margin=MARGIN, xaxis_title="월")
    st.plotly_chart(fig3, use_container_width=True)

with col_d:
    st.markdown("**④ 세그먼트별 PB vs 일반 상품 매출 비중**")
    comp = (
        df.groupby(["customer_segment", "is_pb"])["net_sales"]
        .sum().reset_index()
    )
    comp["is_pb_label"] = comp["is_pb"].map({"Y": "PB 상품", "N": "일반 상품"})
    comp["customer_segment"] = pd.Categorical(
        comp["customer_segment"], categories=SEG_ORDER, ordered=True
    )
    comp = comp.sort_values("customer_segment")

    fig4 = px.bar(
        comp, x="customer_segment", y="net_sales",
        color="is_pb_label", barmode="stack",
        color_discrete_map={"PB 상품": "#E07B54", "일반 상품": "#A8C5DA"},
        labels={"customer_segment": "세그먼트", "net_sales": "매출 (₩)", "is_pb_label": "상품 유형"},
    )
    fig4.update_layout(height=CHART_H, margin=MARGIN, bargap=BAR_GAP)
    st.plotly_chart(fig4, use_container_width=True)

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 행 3 : 카테고리별 PB 매출 | 세그먼트별 할인율
# ══════════════════════════════════════════════════════════════════════════════

col_e, col_f = st.columns(2, gap="large")

with col_e:
    st.markdown("**⑤ 카테고리별 PB 상품 매출**")
    cat_sales = (
        pb_df.groupby("category")["net_sales"]
        .sum().sort_values(ascending=True).reset_index()
    )
    fig5 = px.bar(
        cat_sales, x="net_sales", y="category", orientation="h",
        color="net_sales", color_continuous_scale="Oranges",
        labels={"net_sales": "PB 매출 (₩)", "category": "카테고리"},
    )
    fig5.update_layout(
        height=CHART_H, margin=dict(t=20, b=20, l=20, r=20),
        coloraxis_showscale=False, bargap=BAR_GAP,
    )
    st.plotly_chart(fig5, use_container_width=True)

with col_f:
    st.markdown("**⑥ 세그먼트별 PB 상품 평균 할인율**")
    disc = pb_df.copy()
    disc["discount_rate"] = disc["discount_amount"] / disc["gross_sales"] * 100
    disc_seg = (
        disc.groupby("customer_segment")["discount_rate"]
        .mean().reset_index()
    )
    disc_seg["customer_segment"] = pd.Categorical(
        disc_seg["customer_segment"], categories=SEG_ORDER, ordered=True
    )
    disc_seg = disc_seg.sort_values("customer_segment")

    fig6 = px.bar(
        disc_seg, x="customer_segment", y="discount_rate",
        color="customer_segment", color_discrete_map=PALETTE,
        text=disc_seg["discount_rate"].map(lambda v: f"{v:.1f}%"),
        labels={"customer_segment": "세그먼트", "discount_rate": "평균 할인율 (%)"},
    )
    fig6.update_traces(textposition="outside")
    fig6.update_layout(
        showlegend=False,
        height=CHART_H, margin=MARGIN, bargap=BAR_GAP,
    )
    st.plotly_chart(fig6, use_container_width=True)

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 행 4 : 지역별 PB 매출 | 마진율 버블
# ══════════════════════════════════════════════════════════════════════════════

col_g, col_h = st.columns(2, gap="large")

with col_g:
    st.markdown("**⑦ 지역별 PB 상품 매출**")
    region_sales = (
        pb_df.groupby("region")["net_sales"]
        .sum().sort_values(ascending=False).reset_index()
    )
    fig7 = px.bar(
        region_sales, x="region", y="net_sales",
        color="net_sales", color_continuous_scale="Blues",
        labels={"region": "지역", "net_sales": "PB 매출 (₩)"},
    )
    fig7.update_layout(
        height=CHART_H, margin=MARGIN,
        coloraxis_showscale=False, bargap=BAR_GAP,
    )
    st.plotly_chart(fig7, use_container_width=True)

with col_h:
    st.markdown("**⑧ 카테고리별 PB 마진율 vs 매출 (버블 = 주문 건수)**")
    margin_data = (
        pb_df.groupby("category")
        .agg(avg_margin=("margin_rate", "mean"),
             total_sales=("net_sales", "sum"),
             order_count=("order_id", "count"))
        .reset_index()
    )
    fig8 = px.scatter(
        margin_data, x="avg_margin", y="total_sales",
        size="order_count", color="category", text="category",
        labels={"avg_margin": "평균 마진율", "total_sales": "총 PB 매출 (₩)",
                "order_count": "주문 건수", "category": "카테고리"},
        size_max=45,
    )
    fig8.update_traces(textposition="top center")
    fig8.update_layout(height=CHART_H, margin=MARGIN)
    st.plotly_chart(fig8, use_container_width=True)

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# 행 5 : 고객 만족도 | 인사이트 요약
# ══════════════════════════════════════════════════════════════════════════════

col_i, col_j = st.columns(2, gap="large")

with col_i:
    st.markdown("**⑨ 세그먼트 × PB/일반 별 평균 고객 만족도**")
    rating_data = (
        df.groupby(["customer_segment", "is_pb"])["customer_rating"]
        .mean().reset_index()
    )
    rating_data["is_pb_label"] = rating_data["is_pb"].map({"Y": "PB 상품", "N": "일반 상품"})
    rating_data["customer_segment"] = pd.Categorical(
        rating_data["customer_segment"], categories=SEG_ORDER, ordered=True
    )
    rating_data = rating_data.sort_values("customer_segment")

    fig9 = px.bar(
        rating_data, x="customer_segment", y="customer_rating",
        color="is_pb_label", barmode="group",
        color_discrete_map={"PB 상품": "#E07B54", "일반 상품": "#A8C5DA"},
        text=rating_data["customer_rating"].map(lambda v: f"{v:.2f}"),
        labels={"customer_segment": "세그먼트", "customer_rating": "평균 만족도 (1~5)",
                "is_pb_label": "상품 유형"},
    )
    fig9.update_traces(textposition="outside")
    fig9.update_layout(
        yaxis_range=[0, 5.8],
        height=CHART_H, margin=MARGIN,
        bargap=BAR_GAP, bargroupgap=BAR_GAP,
    )
    st.plotly_chart(fig9, use_container_width=True)

with col_j:
    st.markdown("**📌 전략 인사이트 요약**")
    st.markdown("<br>", unsafe_allow_html=True)

    vip_rate = rate_data.set_index("customer_segment").loc["VIP",  "pb_rate"] \
               if "VIP"  in rate_data["customer_segment"].values else 0
    new_rate = rate_data.set_index("customer_segment").loc["신규", "pb_rate"] \
               if "신규" in rate_data["customer_segment"].values else 0
    top_cat  = cat_sales.sort_values("net_sales", ascending=False).iloc[0]["category"] \
               if len(cat_sales) else "-"

    st.info(
        f"**VIP 세그먼트 PB 구매율: {vip_rate:.1f}%**\n\n"
        "VIP 고객은 PB 상품 신뢰도가 높습니다. "
        "프리미엄 PB 라인업 확대 및 VIP 전용 번들 프로모션이 효과적입니다."
    )
    st.success(
        f"**신규 고객 PB 구매율: {new_rate:.1f}%**\n\n"
        "신규 고객의 첫 PB 구매 유도가 핵심입니다. "
        "첫 구매 PB 할인 쿠폰 및 샘플 번들 제공으로 진입 장벽을 낮추세요."
    )
    st.warning(
        f"**최고 매출 카테고리: {top_cat}**\n\n"
        f"'{top_cat}' 카테고리 PB 매출이 가장 높습니다. "
        "해당 카테고리 SKU 확장 및 정기 구독 옵션 도입을 검토하세요."
    )

st.markdown("---")
st.caption("데이터: B마트_상품마스터_더미데이터.xlsx + B마트_주문데이터_더미데이터.xlsx")
