import hashlib
import json
import time
import random
from datetime import datetime, timedelta
import requests
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Option Chain Pro",
    layout="wide",
    initial_sidebar_state="collapsed",
)

BASE_URL = "https://piconnect.flattrade.in/PiConnectAPI"
TOKEN_URL = "https://authapi.flattrade.in/trade/apitoken"
AUTH_URL = "https://auth.flattrade.in/?app_key={api_key}"

# --- Flattrade API ఫంక్షన్లు ---
def generate_access_token(api_key: str, api_secret: str, request_code: str):
    raw = (api_key + request_code + api_secret).encode()
    hashed_secret = hashlib.sha256(raw).hexdigest()
    payload = {
        "api_key": api_key,
        "request_code": request_code,
        "api_secret": hashed_secret,
    }
    resp = requests.post(TOKEN_URL, json=payload, timeout=15)
    data = resp.json()
    if data.get("stat") == "Ok" and data.get("token"):
        return data["token"], None
    return None, data.get("emsg", str(data))

def post_api(endpoint: str, jdata: dict, access_token: str):
    url = f"{BASE_URL}/{endpoint}"
    payload = f"jData={json.dumps(jdata)}&jKey={access_token}"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(url, data=payload, headers=headers, timeout=15)
    return resp.json()

def get_spot_price(uid: str, token: str, exch: str, symbol_token: str):
    data = post_api("GetQuotes", {"uid": uid, "exch": exch, "token": symbol_token}, token)
    if data.get("stat") == "Ok":
        return float(data.get("lp", 0))
    return 0.0

def get_candles_live(uid: str, token: str, exch: str, symbol_token: str, interval: str = "5"):
    end_ts = int(time.time())
    start_ts = end_ts - (6 * 60 * 60)  # గత 6 గంటల డేటా
    jdata = {
        "uid": uid,
        "exch": exch,
        "token": symbol_token,
        "st": str(start_ts),
        "et": str(end_ts),
        "intrv": str(interval),
    }
    res = post_api("TPSeries", jdata, token)
    if isinstance(res, list) and len(res) > 0:
        rows = []
        for r in res:
            try:
                rows.append({
                    "Time": r.get("time", ""),
                    "Open": float(r.get("into", 0)),
                    "High": float(r.get("inth", 0)),
                    "Low": float(r.get("intl", 0)),
                    "Close": float(r.get("intc", 0)),
                })
            except Exception:
                continue
        if rows:
            df_c = pd.DataFrame(rows).iloc[::-1].reset_index(drop=True)
            df_c["EMA9"] = df_c["Close"].ewm(span=9, adjust=False).mean()
            df_c["EMA21"] = df_c["Close"].ewm(span=21, adjust=False).mean()
            return df_c
    return pd.DataFrame()

def find_sample_option_symbol(uid: str, token: str, opt_exch: str, search_text: str):
    res = post_api("SearchScrip", {"uid": uid, "exch": opt_exch, "stext": search_text}, token)
    if res.get("stat") == "Ok" and res.get("values"):
        return res["values"][0].get("tsym")
    return None

def fetch_option_chain(uid: str, token: str, opt_exch: str, tsym: str, center_strike: float, count: int):
    jdata = {
        "uid": uid,
        "exch": opt_exch,
        "tsym": tsym,
        "strprc": str(int(center_strike)),
        "cnt": str(count),
    }
    return post_api("GetOptionChain", jdata, token)

def build_chain_dataframe(values: list, uid: str, token: str, opt_exch: str, spot: float, step: int):
    rows_by_strike = {}
    for item in values:
        strike = float(item.get("strprc", 0))
        opt_type = item.get("optt", "")
        tsym = item.get("tsym", "")
        item_token = item.get("token", "")

        quote = post_api("GetQuotes", {"uid": uid, "exch": opt_exch, "token": item_token}, token)
        ltp = float(quote.get("lp", 0)) if quote.get("stat") == "Ok" else 0.0
        oi = int(float(quote.get("oi", 0))) if quote.get("stat") == "Ok" else 0
        poi = int(float(quote.get("poi", 0))) if quote.get("stat") == "Ok" else 0
        chg_oi = oi - poi
        vol = int(float(quote.get("v", 0))) if quote.get("stat") == "Ok" else 0

        if strike not in rows_by_strike:
            rows_by_strike[strike] = {"Strike": int(strike)}

        prefix = "CE" if opt_type == "CE" else "PE"
        rows_by_strike[strike][f"{prefix}_Symbol"] = tsym
        rows_by_strike[strike][f"{prefix}_OI"] = oi
        rows_by_strike[strike][f"{prefix}_ChgOI"] = chg_oi
        rows_by_strike[strike][f"{prefix}_Vol"] = vol
        rows_by_strike[strike][f"{prefix}_LTP"] = ltp

    df = pd.DataFrame(sorted(rows_by_strike.values(), key=lambda x: x["Strike"]))
    for col in ["CE_OI", "CE_ChgOI", "CE_Vol", "CE_LTP", "PE_OI", "PE_ChgOI", "PE_Vol", "PE_LTP"]:
        if col not in df.columns:
            df[col] = 0

    df["Zone"] = df["Strike"].apply(
        lambda s: "ATM" if abs(s - spot) <= (step * 0.5) else ("ITM CE" if s < spot else "ITM PE")
    )
    return df

# --- Demo డేటా జనరేటర్ ---
def generate_demo_chain(index_choice: str, strike_count: int):
    spot = 25942.20 if index_choice == "NIFTY" else 85240.00
    step = 50 if index_choice == "NIFTY" else 100
    atm = round(spot / step) * step
    rows = []
    random.seed(42 if index_choice == "NIFTY" else 99)

    for i in range(-strike_count, strike_count + 1):
        strike = atm + i * step
        dist = abs(i)
        ce_intrinsic = max(0.0, spot - strike)
        pe_intrinsic = max(0.0, strike - spot)
        time_val = max(8.0, (step * 2.2) - dist * (step * 0.16))

        ce_ltp = round(ce_intrinsic + time_val + random.uniform(-3, 3), 2)
        pe_ltp = round(pe_intrinsic + time_val + random.uniform(-3, 3), 2)
        ce_oi = int((1800000 if i >= 0 else 750000) * random.uniform(0.6, 1.5))
        pe_oi = int((1950000 if i <= 0 else 700000) * random.uniform(0.6, 1.5))

        rows.append({
            "CE_OI": ce_oi,
            "CE_ChgOI": int(ce_oi * random.uniform(-0.15, 0.35)),
            "CE_Vol": int(ce_oi * random.uniform(0.2, 0.9)),
            "CE_LTP": ce_ltp,
            "Strike": int(strike),
            "PE_LTP": pe_ltp,
            "PE_Vol": int(pe_oi * random.uniform(0.2, 0.9)),
            "PE_ChgOI": int(pe_oi * random.uniform(-0.15, 0.35)),
            "PE_OI": pe_oi,
            "Zone": "ATM" if i == 0 else ("ITM CE" if i < 0 else "ITM PE"),
        })

    return spot, atm, pd.DataFrame(rows)

def generate_demo_candles(spot: float, interval_min: int = 5):
    random.seed(101 + interval_min)
    bars = 40
    start_dt = datetime.now() - timedelta(minutes=interval_min * bars)
    price = spot - (18 if spot < 40000 else 65)
    step_move = 14 if spot < 40000 else 45
    rows = []

    for i in range(bars):
        t = (start_dt + timedelta(minutes=interval_min * i)).strftime("%H:%M")
        open_p = round(price, 2)
        drift = step_move * 0.14 if i > 15 else -step_move * 0.08
        close_p = round(open_p + random.uniform(-step_move, step_move) + drift, 2)
        high_p = round(max(open_p, close_p) + random.uniform(2, step_move * 0.6), 2)
        low_p = round(min(open_p, close_p) - random.uniform(2, step_move * 0.6), 2)
        rows.append({"Time": t, "Open": open_p, "High": high_p, "Low": low_p, "Close": close_p})
        price = close_p

    df_c = pd.DataFrame(rows)
    df_c["EMA9"] = df_c["Close"].ewm(span=9, adjust=False).mean()
    df_c["EMA21"] = df_c["Close"].ewm(span=21, adjust=False).mean()
    return df_c

# --- రూల్-బేస్డ్ ట్రేడ్ రికమండేషన్ ---
def build_trade_signal(index_choice: str, spot: float, atm: int, step: int, pcr: float, max_ce: int, max_pe: int, df_c: pd.DataFrame):
    trend = "Sideways"
    ema9 = ema21 = spot
    if not df_c.empty and len(df_c) >= 2:
        ema9 = float(df_c["EMA9"].iloc[-1])
        ema21 = float(df_c["EMA21"].iloc[-1])
        if ema9 > ema21:
            trend = "Bullish"
        elif ema9 < ema21:
            trend = "Bearish"

    if trend == "Bullish" and pcr >= 1.05:
        action = "BUY CE (బుల్లిష్ సెటప్)"
        strike = atm - step  # 1-Step ITM CE
        sl = round(spot - (step * 0.6), 1)
        tgt = round(spot + (step * 1.5), 1)
        color = "success"
        reason = f"EMA 9 ({ema9:,.1f}) > EMA 21 ({ema21:,.1f}) మరియు PCR ({pcr:.2f}) బలంగా ఉంది. Support: {int(max_pe):,}."
    elif trend == "Bearish" and pcr <= 0.90:
        action = "BUY PE (బేరిష్ సెటప్)"
        strike = atm + step  # 1-Step ITM PE
        sl = round(spot + (step * 0.6), 1)
        tgt = round(spot - (step * 1.5), 1)
        color = "error"
        reason = f"EMA 9 ({ema9:,.1f}) < EMA 21 ({ema21:,.1f}) మరియు PCR ({pcr:.2f}) బలహీనంగా ఉంది. Resistance: {int(max_ce):,}."
    else:
        action = "WAIT / NO TRADE"
        strike = atm
        sl = 0.0
        tgt = 0.0
        color = "warning"
        reason = f"ట్రెండ్ ({trend}) మరియు PCR ({pcr:.2f}) రెండూ ఒకే దిశలో లేవు. క్లియర్ బ్రేకౌట్ కోసం వేచి ఉండండి."

    return action, strike, sl, tgt, color, reason, trend

# --- మొబైల్ ఫ్రెండ్లీ టాప్ సెట్టింగ్స్ ---
st.title("Option Chain Pro")

with st.expander("సెట్టింగ్స్ & Flattrade API లాగిన్ (ఇక్కడ నొక్కండి)", expanded=True):
    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    with col_m1:
        data_mode = st.selectbox("మోడ్", ["Demo Mode", "Flattrade Live API"])
    with col_m2:
        index_choice = st.selectbox("ఇండెక్స్", ["NIFTY", "SENSEX"])
    with col_m3:
        strike_count = st.slider("స్ట్రైక్స్ (+/-)", 5, 20, 10)
    with col_m4:
        candle_tf = st.selectbox("చార్ట్ టైమ్‌ఫ్రేమ్", ["1", "5", "15"], index=1, format_func=lambda x: f"{x} నిమి.")

    active_token = ""
    user_id = ""
    expiry_filter = f"{index_choice} "
    auto_refresh = False
    refresh_sec = 30

    if data_mode == "Flattrade Live API":
        a1, a2 = st.columns(2)
        with a1:
            user_id = st.text_input("User ID (ఉదా: FT046536)")
            api_key = st.text_input("API Key")
        with a2:
            api_secret = st.text_input("API Secret", type="password")
            expiry_filter = st.text_input("Expiry (ఉదా: NIFTY 24DEC26)", value=f"{index_choice} ")

        if api_key:
            st.markdown(f" [1. ఇక్కడ నొక్కి request_code పొందండి]({AUTH_URL.format(api_key=api_key)})")

        request_code = st.text_input("2. Redirect URL లోని request_code పేస్ట్ చేయండి")

        if "access_token" not in st.session_state:
            st.session_state.access_token = ""

        if st.button("Generate Access Token", use_container_width=True):
            if api_key and api_secret and request_code:
                tok, err = generate_access_token(api_key.strip(), api_secret.strip(), request_code.strip())
                if tok:
                    st.session_state.access_token = tok
                    st.success("Access Token రెడీ అయింది!")
                else:
                    st.error(f"ఎర్రర్: {err}")
            else:
                st.warning("API Key, Secret మరియు request_code అన్నీ ఇవ్వండి.")

        manual_token = st.text_input("Access Token (ఆటోమేటిక్‌గా వస్తుంది లేదా పేస్ట్ చేయండి)", value=st.session_state.access_token, type="password")
        active_token = manual_token.strip()

        r1, r2 = st.columns(2)
        with r1:
            auto_refresh = st.checkbox("Auto Refresh ఆన్")
        with r2:
            refresh_sec = st.selectbox("సమయం (సెకన్లు)", [15, 30, 60], index=1)

# --- డేటా లోడింగ్ ---
step = 50 if index_choice == "NIFTY" else 100

if data_mode == "Demo Mode":
    st.caption("Demo Mode: నమూనా డేటా కనిపిస్తోంది. రేపు Flattrade Live API ఎంచుకుని లైవ్ డేటా చూడండి.")
    spot_price, atm_strike, df = generate_demo_chain(index_choice, strike_count)
    df_candles = generate_demo_candles(spot_price, int(candle_tf))
    sample_tsym = f"{index_choice} DEMO"
else:
    if not (user_id and active_token):
        st.info("పై బాక్స్‌లో మీ Flattrade User ID, API Key, Secret ఇచ్చి Access Token జనరేట్ చేయండి.")
        st.stop()

    spot_exch = "NSE" if index_choice == "NIFTY" else "BSE"
    spot_token = "26000" if index_choice == "NIFTY" else "1"
    opt_exch = "NFO" if index_choice == "NIFTY" else "BFO"

    spot_price = get_spot_price(user_id.strip(), active_token, spot_exch, spot_token)
    atm_strike = round(spot_price / step) * step if spot_price else 0
    sample_tsym = find_sample_option_symbol(user_id.strip(), active_token, opt_exch, expiry_filter.strip() or index_choice)

    if not sample_tsym or spot_price == 0:
        st.warning("Spot ప్రైస్ లేదా Expiry symbol దొరకలేదు. Expiry పేరు మరియు Token చెక్ చేయండి.")
        st.stop()

    chain_resp = fetch_option_chain(user_id.strip(), active_token, opt_exch, sample_tsym, atm_strike, strike_count)
    if chain_resp.get("stat") != "Ok" or not chain_resp.get("values"):
        st.error(f"Option Chain లోడ్ కాలేదు: {chain_resp.get('emsg', chain_resp)}")
        st.stop()

    df = build_chain_dataframe(chain_resp["values"], user_id.strip(), active_token, opt_exch, spot_price, step)
    df_candles = get_candles_live(user_id.strip(), active_token, spot_exch, spot_token, candle_tf)

# --- KPI మెట్రిక్స్ ---
total_ce_oi = int(df["CE_OI"].sum())
total_pe_oi = int(df["PE_OI"].sum())
pcr = round(total_pe_oi / total_ce_oi, 2) if total_ce_oi > 0 else 0.0
max_ce_strike = df.loc[df["CE_OI"].idxmax(), "Strike"] if total_ce_oi > 0 else 0
max_pe_strike = df.loc[df["PE_OI"].idxmax(), "Strike"] if total_pe_oi > 0 else 0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric(f"{index_choice}", f"{spot_price:,.2f}")
c2.metric("ATM", f"{int(atm_strike):,}")
c3.metric("PCR", f"{pcr:.2f}", delta="Bullish" if pcr > 1.05 else ("Bearish" if pcr < 0.85 else "Neutral"))
c4.metric("Res (Max CE)", f"{int(max_ce_strike):,}")
c5.metric("Sup (Max PE)", f"{int(max_pe_strike):,}")

# --- ట్రేడ్ రికమండేషన్ బాక్స్ ---
action, rec_strike, rec_sl, rec_tgt, sig_color, reason, trend = build_trade_signal(
    index_choice, spot_price, int(atm_strike), step, pcr, int(max_ce_strike), int(max_pe_strike), df_candles
)

st.subheader("ట్రేడ్ రికమండేషన్ (PCR + OI + EMA 9/21)")
if sig_color == "success":
    st.success(f"*{action}* | సూచించిన ITM స్ట్రైక్: *{index_choice} {rec_strike} CE* | Spot SL: *{rec_sl:,.1f}* | Spot Target: *{rec_tgt:,.1f}*\n\n{reason}")
elif sig_color == "error":
    st.error(f"*{action}* | సూచించిన ITM స్ట్రైక్: *{index_choice} {rec_strike} PE* | Spot SL: *{rec_sl:,.1f}* | Spot Target: *{rec_tgt:,.1f}*\n\n{reason}")
else:
    st.warning(f"*{action}* | ATM: *{index_choice} {rec_strike}*\n\n{reason}")
st.caption("గమనిక: ఇది PCR, Max OI మరియు EMA 9/21 ఆధారంగా చూపే సాంకేతిక సూచన మాత్రమే (రెఫరెన్స్ కోసం). ట్రేడ్ తీసుకునే ముందు రిస్క్‌ను స్వయంగా పరిశీలించండి.")

# --- ట్యాబ్స్ (Live Chart + Change in OI ఒకే స్క్రీన్‌లో, Option Chain, Total OI) ---
tab_chart, tab_chain, tab_oi = st.tabs(["Live Chart & Chg OI", f"Option Chain ({len(df)} స్ట్రైక్స్)", "Total OI Chart"])

with tab_chart:
    if not df_candles.empty:
        fig_c = go.Figure()
        fig_c.add_trace(go.Candlestick(
            x=df_candles["Time"],
            open=df_candles["Open"],
            high=df_candles["High"],
            low=df_candles["Low"],
            close=df_candles["Close"],
            name=index_choice,
        ))
        fig_c.add_trace(go.Scatter(x=df_candles["Time"], y=df_candles["EMA9"], mode="lines", name="EMA 9", line=dict(color="#3b82f6", width=1.8)))
        fig_c.add_trace(go.Scatter(x=df_candles["Time"], y=df_candles["EMA21"], mode="lines", name="EMA 21", line=dict(color="#f59e0b", width=1.8)))
        fig_c.update_layout(
            height=380,
            xaxis_rangeslider_visible=False,
            margin=dict(l=5, r=5, t=30, b=5),
            title=f"{index_choice} ({candle_tf} నిమి.) — ట్రెండ్: {trend}",
        )
        st.plotly_chart(fig_c, use_container_width=True)
    else:
        st.info("లైవ్ క్యాండిల్ డేటా ప్రస్తుతానికి రాలేదు (మార్కెట్ తెరిచినప్పుడు కనిపిస్తుంది).")

    # Candlestick చార్ట్ కిందే Change in OI బార్ చార్ట్
    fig_chg = go.Figure()
    fig_chg.add_trace(go.Bar(x=df["Strike"], y=df["CE_ChgOI"], name="Call Chg OI", marker_color="#f97316"))
    fig_chg.add_trace(go.Bar(x=df["Strike"], y=df["PE_ChgOI"], name="Put Chg OI", marker_color="#10b981"))
    fig_chg.update_layout(
        barmode="group",
        height=280,
        margin=dict(l=5, r=5, t=30, b=5),
        title="Strike-wise Change in OI (Call vs Put)",
    )
    st.plotly_chart(fig_chg, use_container_width=True)

with tab_chain:
    display_cols = ["CE_OI", "CE_ChgOI", "CE_Vol", "CE_LTP", "Strike", "PE_LTP", "PE_Vol", "PE_ChgOI", "PE_OI", "Zone"]
    def highlight_zone(row):
        if row["Zone"] == "ATM":
            return ["background-color: rgba(250, 204, 21, 0.32); font-weight: bold"] * len(row)
        elif row["Zone"] == "ITM CE":
            return ["background-color: rgba(34, 197, 94, 0.08)"] * len(row)
        elif row["Zone"] == "ITM PE":
            return ["background-color: rgba(239, 68, 68, 0.08)"] * len(row)
        return [""] * len(row)
    st.dataframe(df[display_cols].style.apply(highlight_zone, axis=1), use_container_width=True, height=560)

with tab_oi:
    fig_oi = go.Figure()
    fig_oi.add_trace(go.Bar(x=df["Strike"], y=df["CE_OI"], name="Call OI", marker_color="#ef4444"))
    fig_oi.add_trace(go.Bar(x=df["Strike"], y=df["PE_OI"], name="Put OI", marker_color="#22c55e"))
    fig_oi.update_layout(
        barmode="group",
        height=380,
        margin=dict(l=5, r=5, t=30, b=5),
        title="Total Open Interest (Call vs Put)",
    )
    st.plotly_chart(fig_oi, use_container_width=True)

st.caption(f"చివరి అప్‌డేట్: {time.strftime('%H:%M:%S')} | {sample_tsym}")

if auto_refresh and data_mode == "Flattrade Live API":
    time.sleep(refresh_sec)
    st.rerun()
