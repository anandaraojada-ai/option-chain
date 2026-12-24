import hashlib
import json
import time
import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import quote
import requests
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

IST = ZoneInfo("Asia/Kolkata")

st.set_page_config(
    page_title="Option Chain Pro",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Streamlit Secrets నుండి సురక్షితంగా API వివరాలు తీసుకోవడం ---
SECRET_FYERS_APP_ID = st.secrets.get("FYERS_APP_ID", "")
SECRET_FYERS_SECRET = st.secrets.get("FYERS_SECRET_KEY", "")

# --- Flattrade URLs ---
FT_BASE_URL = "https://piconnect.flattrade.in/PiConnectAPI"
FT_TOKEN_URL = "https://authapi.flattrade.in/trade/apitoken"
FT_AUTH_URL = "https://auth.flattrade.in/?app_key={api_key}"

# --- FYERS API v3 URLs ---
FYERS_AUTH_URL = "https://api-t1.fyers.in/api/v3/generate-authcode"
FYERS_TOKEN_URL = "https://api-t1.fyers.in/api/v3/validate-authcode"
FYERS_CHAIN_URL = "https://api-t1.fyers.in/data/options-chain-v3"
FYERS_HISTORY_URL = "https://api-t1.fyers.in/data/history"

# --- Flattrade API ఫంక్షన్లు ---
def ft_generate_access_token(api_key: str, api_secret: str, request_code: str):
    raw = (api_key + request_code + api_secret).encode()
    hashed_secret = hashlib.sha256(raw).hexdigest()
    payload = {
        "api_key": api_key,
        "request_code": request_code,
        "api_secret": hashed_secret,
    }
    resp = requests.post(FT_TOKEN_URL, json=payload, timeout=15)
    data = resp.json()
    if data.get("stat") == "Ok" and data.get("token"):
        return data["token"], None
    return None, data.get("emsg", str(data))

def ft_post_api(endpoint: str, jdata: dict, access_token: str):
    url = f"{FT_BASE_URL}/{endpoint}"
    payload = f"jData={json.dumps(jdata)}&jKey={access_token}"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(url, data=payload, headers=headers, timeout=15)
    return resp.json()

def ft_get_spot_price(uid: str, token: str, exch: str, symbol_token: str):
    data = ft_post_api("GetQuotes", {"uid": uid, "exch": exch, "token": symbol_token}, token)
    if data.get("stat") == "Ok":
        return float(data.get("lp", 0))
    return 0.0

def ft_get_candles(uid: str, token: str, exch: str, symbol_token: str, interval: str = "5"):
    end_ts = int(time.time())
    start_ts = end_ts - (6 * 60 * 60)
    jdata = {
        "uid": uid,
        "exch": exch,
        "token": symbol_token,
        "st": str(start_ts),
        "et": str(end_ts),
        "intrv": str(interval),
    }
    res = ft_post_api("TPSeries", jdata, token)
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

def ft_find_sample_symbol(uid: str, token: str, opt_exch: str, search_text: str):
    res = ft_post_api("SearchScrip", {"uid": uid, "exch": opt_exch, "stext": search_text}, token)
    if res.get("stat") == "Ok" and res.get("values"):
        return res["values"][0].get("tsym")
    return None

def ft_fetch_option_chain(uid: str, token: str, opt_exch: str, tsym: str, center_strike: float, count: int):
    jdata = {
        "uid": uid,
        "exch": opt_exch,
        "tsym": tsym,
        "strprc": str(int(center_strike)),
        "cnt": str(count),
    }
    return ft_post_api("GetOptionChain", jdata, token)

def ft_build_chain_df(values: list, uid: str, token: str, opt_exch: str, spot: float, step: int):
    rows_by_strike = {}
    for item in values:
        strike = float(item.get("strprc", 0))
        opt_type = item.get
import json
import time
import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import quote
import requests
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

IST = ZoneInfo("Asia/Kolkata")

st.set_page_config(
    page_title="Option Chain Pro",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Flattrade URLs ---
FT_BASE_URL = "https://piconnect.flattrade.in/PiConnectAPI"
FT_TOKEN_URL = "https://authapi.flattrade.in/trade/apitoken"
FT_AUTH_URL = "https://auth.flattrade.in/?app_key={api_key}"

# --- FYERS API v3 URLs ---
FYERS_AUTH_URL = "https://api-t1.fyers.in/api/v3/generate-authcode"
FYERS_TOKEN_URL = "https://api-t1.fyers.in/api/v3/validate-authcode"
FYERS_CHAIN_URL = "https://api-t1.fyers.in/data/options-chain-v3"
FYERS_HISTORY_URL = "https://api-t1.fyers.in/data/history"

# --- Flattrade API ఫంక్షన్లు ---
def ft_generate_access_token(api_key: str, api_secret: str, request_code: str):
    raw = (api_key + request_code + api_secret).encode()
    hashed_secret = hashlib.sha256(raw).hexdigest()
    payload = {
        "api_key": api_key,
        "request_code": request_code,
        "api_secret": hashed_secret,
    }
    resp = requests.post(FT_TOKEN_URL, json=payload, timeout=15)
    data = resp.json()
    if data.get("stat") == "Ok" and data.get("token"):
        return data["token"], None
    return None, data.get("emsg", str(data))

def ft_post_api(endpoint: str, jdata: dict, access_token: str):
    url = f"{FT_BASE_URL}/{endpoint}"
    payload = f"jData={json.dumps(jdata)}&jKey={access_token}"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(url, data=payload, headers=headers, timeout=15)
    return resp.json()

def ft_get_spot_price(uid: str, token: str, exch: str, symbol_token: str):
    data = ft_post_api("GetQuotes", {"uid": uid, "exch": exch, "token": symbol_token}, token)
    if data.get("stat") == "Ok":
        return float(data.get("lp", 0))
    return 0.0

def ft_get_candles(uid: str, token: str, exch: str, symbol_token: str, interval: str = "5"):
    end_ts = int(time.time())
    start_ts = end_ts - (6 * 60 * 60)
    jdata = {
        "uid": uid,
        "exch": exch,
        "token": symbol_token,
        "st": str(start_ts),
        "et": str(end_ts),
        "intrv": str(interval),
    }
    res = ft_post_api("TPSeries", jdata, token)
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

def ft_find_sample_symbol(uid: str, token: str, opt_exch: str, search_text: str):
    res = ft_post_api("SearchScrip", {"uid": uid, "exch": opt_exch, "stext": search_text}, token)
    if res.get("stat") == "Ok" and res.get("values"):
        return res["values"][0].get("tsym")
    return None

def ft_fetch_option_chain(uid: str, token: str, opt_exch: str, tsym: str, center_strike: float, count: int):
    jdata = {
        "uid": uid,
        "exch": opt_exch,
        "tsym": tsym,
        "strprc": str(int(center_strike)),
        "cnt": str(count),
    }
    return ft_post_api("GetOptionChain", jdata, token)

def ft_build_chain_df(values: list, uid: str, token: str, opt_exch: str, spot: float, step: int):
    rows_by_strike = {}
    for item in values:
        strike = float(item.get("strprc", 0))
        opt_type = item.get("optt", "")
        tsym = item.get("tsym", "")
        item_token = item.get("token", "")

        quote = ft_post_api("GetQuotes", {"uid": uid, "exch": opt_exch, "token": item_token}, token)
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
        rows_by_strike[strike][f"{prefix}_IV"] = 0.0
        rows_by_strike[strike][f"{prefix}_Delta"] = 0.0

    df = pd.DataFrame(sorted(rows_by_strike.values(), key=lambda x: x["Strike"]))
    for col in ["CE_OI", "CE_ChgOI", "CE_Vol", "CE_LTP", "CE_IV", "CE_Delta", "PE_Delta", "PE_IV", "PE_OI", "PE_ChgOI", "PE_Vol", "PE_LTP"]:
        if col not in df.columns:
            df[col] = 0

    df["Zone"] = df["Strike"].apply(
        lambda s: "ATM" if abs(s - spot) <= (step * 0.5) else ("ITM CE" if s < spot else "ITM PE")
    )
    return df

# --- FYERS API v3 ఫంక్షన్లు ---
def fyers_generate_access_token(app_id: str, secret_key: str, auth_code: str):
    app_hash = hashlib.sha256(f"{app_id}:{secret_key}".encode()).hexdigest()
    payload = {
        "grant_type": "authorization_code",
        "appIdHash": app_hash,
        "code": auth_code,
    }
    resp = requests.post(FYERS_TOKEN_URL, json=payload, timeout=15)
    data = resp.json()
    if data.get("s") == "ok" and data.get("access_token"):
        return data["access_token"], None
    return None, data.get("message", str(data))

def fyers_fetch_option_chain(app_id: str, access_token: str, symbol: str, strike_count: int):
    headers = {"Authorization": f"{app_id}:{access_token}"}
    params = {
        "symbol": symbol,
        "strikecount": strike_count,
        "greeks": 1,
    }
    resp = requests.get(FYERS_CHAIN_URL, headers=headers, params=params, timeout=15)
    return resp.json()

def fyers_build_chain_df(resp_json: dict, step: int):
    data = resp_json.get("data", {})
    chain = data.get("optionsChain", [])
    spot = 0.0
    vix_data = data.get("indiavixData", {})
    vix_val = float(vix_data.get("ltp", 0)) if isinstance(vix_data, dict) else 0.0

    rows_by_strike = {}
    for item in chain:
        strike_raw = item.get("strike_price", -1)
        if strike_raw == -1:
            spot = float(item.get("ltp", 0))
            continue

        strike = int(round(float(strike_raw)))
        opt_type = item.get("option_type", "")
        if opt_type not in ("CE", "PE"):
            continue

        greeks = item.get("greeks", {}) or {}
        if strike not in rows_by_strike:
            rows_by_strike[strike] = {"Strike": strike}

        rows_by_strike[strike][f"{opt_type}_OI"] = int(item.get("oi", 0) or 0)
        rows_by_strike[strike][f"{opt_type}_ChgOI"] = int(item.get("oich", 0) or 0)
        rows_by_strike[strike][f"{opt_type}_Vol"] = int(item.get("volume", 0) or 0)
        rows_by_strike[strike][f"{opt_type}_LTP"] = round(float(item.get("ltp", 0) or 0), 2)
        rows_by_strike[strike][f"{opt_type}_IV"] = round(float(greeks.get("iv", item.get("iv", 0)) or 0), 2)
        rows_by_strike[strike][f"{opt_type}_Delta"] = round(float(greeks.get("delta", 0) or 0), 2)

    df = pd.DataFrame(sorted(rows_by_strike.values(), key=lambda x: x["Strike"]))
    for col in ["CE_Delta", "CE_IV", "CE_OI", "CE_ChgOI", "CE_Vol", "CE_LTP", "PE_LTP", "PE_Vol", "PE_ChgOI", "PE_OI", "PE_IV", "PE_Delta"]:
        if col not in df.columns:
            df[col] = 0

    df["Zone"] = df["Strike"].apply(
        lambda s: "ATM" if abs(s - spot) <= (step * 0.5) else ("ITM CE" if s < spot else "ITM PE")
    )
    expiry_list = data.get("expiryData", [])
    nearest_exp = expiry_list[0].get("date", "") if expiry_list else ""
    return spot, vix_val, nearest_exp, df

def fyers_get_candles(app_id: str, access_token: str, symbol: str, resolution: str = "5"):
    headers = {"Authorization": f"{app_id}:{access_token}"}
    now_ts = int(time.time())
    from_ts = now_ts - (3 * 24 * 60 * 60)
    params = {
        "symbol": symbol,
        "resolution": str(resolution),
        "date_format": "0",
        "range_from": str(from_ts),
        "range_to": str(now_ts),
        "cont_flag": "1",
    }
    resp = requests.get(FYERS_HISTORY_URL, headers=headers, params=params, timeout=15)
    data = resp.json()
    candles = data.get("candles", [])
    if candles:
        rows = []
        for c in candles[-60:]:
            ts_str = datetime.fromtimestamp(c[0], tz=IST).strftime("%d/%m %H:%M")
            rows.append({
                "Time": ts_str,
                "Open": float(c[1]),
                "High": float(c[2]),
                "Low": float(c[3]),
                "Close": float(c[4]),
            })
        df_c = pd.DataFrame(rows)
        df_c["EMA9"] = df_c["Close"].ewm(span=9, adjust=False).mean()
        df_c["EMA21"] = df_c["Close"].ewm(span=21, adjust=False).mean()
        return df_c
    return pd.DataFrame()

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
        ce_chg = -245000 if i in (0, 1) else int(ce_oi * random.uniform(-0.10, 0.30))
        pe_chg = 380000 if i in (0, -1) else int(pe_oi * random.uniform(-0.10, 0.35))
        ce_delta = round(max(0.05, min(0.95, 0.50 - i * 0.06)), 2)
        pe_delta = round(ce_delta - 1.0, 2)
        iv = round(13.5 + dist * 0.45, 2)

        rows.append({
            "CE_Delta": ce_delta,
            "CE_IV": iv,
            "CE_OI": ce_oi,
            "CE_ChgOI": ce_chg,
            "CE_Vol": int(ce_oi * random.uniform(0.2, 0.9)),
            "CE_LTP": ce_ltp,
            "Strike": int(strike),
            "PE_LTP": pe_ltp,
            "PE_Vol": int(pe_oi * random.uniform(0.2, 0.9)),
            "PE_ChgOI": pe_chg,
            "PE_OI": pe_oi,
            "PE_IV": round(iv + 0.3, 2),
            "PE_Delta": pe_delta,
            "Zone": "ATM" if i == 0 else ("ITM CE" if i < 0 else "ITM PE"),
        })

    return spot, atm, 13.8, pd.DataFrame(rows)

def generate_demo_candles(spot: float, interval_min: int = 5):
    random.seed(101 + interval_min)
    bars = 40
    start_dt = datetime.now(tz=IST) - timedelta(minutes=interval_min * bars)
    price = spot - (18 if spot < 40000 else 65)
    step_move = 14 if spot < 40000 else 45
    rows = []

    for i in range(bars):
        t = (start_dt + timedelta(minutes=interval_min * i)).strftime("%H:%M")
        open_p = round(price, 2)
        drift = step_move * 0.22 if i > 20 else -step_move * 0.05
        close_p = round(open_p + random.uniform(-step_move * 0.8, step_move) + drift, 2)
        high_p = round(max(open_p, close_p) + random.uniform(2, step_move * 0.5), 2)
        low_p = round(min(open_p, close_p) - random.uniform(2, step_move * 0.5), 2)
        rows.append({"Time": t, "Open": open_p, "High": high_p, "Low": low_p, "Close": close_p})
        price = close_p

    df_c = pd.DataFrame(rows)
    df_c["EMA9"] = df_c["Close"].ewm(span=9, adjust=False).mean()
    df_c["EMA21"] = df_c["Close"].ewm(span=21, adjust=False).mean()
    return df_c

# --- రూల్-బేస్డ్ ట్రేడ్ రికమండేషన్ & GAMMA BLAST ALERT ---
def build_trade_signal(index_choice: str, spot: float, atm: int, step: int, pcr: float, max_ce: int, max_pe: int, df_c: pd.DataFrame, df_chain: pd.DataFrame):
    trend = "Sideways"
    ema9 = ema21 = spot
    breakout_up = False
    breakout_dn = False

    if not df_c.empty and len(df_c) >= 8:
        ema9 = float(df_c["EMA9"].iloc[-1])
        ema21 = float(df_c["EMA21"].iloc[-1])
        last_close = float(df_c["Close"].iloc[-1])
        prev_high = float(df_c["High"].iloc[-7:-1].max())
        prev_low = float(df_c["Low"].iloc[-7:-1].min())
        if ema9 > ema21:
            trend = "Bullish"
        elif ema9 < ema21:
            trend = "Bearish"
        breakout_up = last_close > prev_high
        breakout_dn = last_close < prev_low

    near_df = df_chain[df_chain["Strike"].isin([atm - step, atm, atm + step])]
    near_ce_chg = int(near_df["CE_ChgOI"].sum()) if not near_df.empty else 0
    near_pe_chg = int(near_df["PE_ChgOI"].sum()) if not near_df.empty else 0

    gamma_alert = "NONE"
    gamma_msg = "ప్రస్తుతం ప్రత్యేక Gamma Blast కన్ఫర్మేషన్ లేదు."

    if trend == "Bullish" and breakout_up and near_ce_chg < 0 and near_pe_chg > 0:
        gamma_alert = "CALL_GAMMA"
        gamma_msg = f"GAMMA BLAST ALERT (BUY CE): ATM దగ్గర Call Unwinding ({near_ce_chg:,}) + Put Writing ({near_pe_chg:,}) + రేంజ్ బ్రేకౌట్ జరిగింది!"
    elif trend == "Bearish" and breakout_dn and near_pe_chg < 0 and near_ce_chg > 0:
        gamma_alert = "PUT_GAMMA"
        gamma_msg = f"GAMMA BLAST ALERT (BUY PE): ATM దగ్గర Put Unwinding ({near_pe_chg:,}) + Call Writing ({near_ce_chg:,}) + రేంజ్ బ్రేకౌట్ జరిగింది!"

    if trend == "Bullish" and pcr >= 1.05:
        action = "BUY CE (బుల్లిష్ సెటప్)"
        strike = atm - step
        sl = round(spot - (step * 0.6), 1)
        tgt = round(spot + (step * 1.5), 1)
        color = "success"
        reason = f"EMA 9 ({ema9:,.1f}) > EMA 21 ({ema21:,.1f}) మరియు PCR ({pcr:.2f}) బలంగా ఉంది. Support: {int(max_pe):,}."
    elif trend == "Bearish" and pcr <= 0.90:
        action = "BUY PE (బేరిష్ సెటప్)"
        strike = atm + step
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

    return action, strike, sl, tgt, color, reason, trend, gamma_alert, gamma_msg

# --- బార్ చార్ట్ లేఅవుట్ హెల్పర్ (అన్ని Strike Prices స్పష్టంగా కనిపించడానికి) ---
def style_strike_bar_chart(fig: go.Figure, title: str, height: int = 330, barmode: str = "relative"):
    fig.update_layout(
        title=title,
        barmode=barmode,
        height=height,
        template="plotly_dark",
        xaxis=dict(
            title="Strike Price",
            type="category",
            tickangle=-45,
            tickfont=dict(size=10),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="rgba(128,128,128,0.2)",
        ),
        bargap=0.18,
        hovermode="x unified",
        margin=dict(l=10, r=15, t=40, b=55),
    )
    return fig

# --- మొబైల్ ఫ్రెండ్లీ టాప్ సెట్టింగ్స్ ---
st.title("Option Chain Pro")

with st.expander("సెట్టింగ్స్ & API లాగిన్ (ఇక్కడ నొక్కండి)", expanded=True):
    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    with col_m1:
        data_mode = st.selectbox("మోడ్", ["Demo Mode", "FYERS Live API", "Flattrade Live API"])
    with col_m2:
        index_choice = st.selectbox("ఇండెక్స్", ["NIFTY", "SENSEX"])
    with col_m3:
        strike_count = st.slider("స్ట్రైక్స్ (+/-)", 5, 20, 10)
    with col_m4:
        candle_tf = st.selectbox("చార్ట్ టైమ్‌ఫ్రేమ్", ["1", "5", "15"], index=1, format_func=lambda x: f"{x} నిమి.")

    active_token = ""
    user_id = ""
    fyers_app_id = ""
    expiry_filter = f"{index_choice} "
    auto_refresh = False
    refresh_sec = 30

    if data_mode == "FYERS Live API":
        f1, f2 = st.columns(2)
        with f1:
            fyers_app_id = st.text_input("FYERS App ID / Client ID (ఉదా: SPXXXXE7-100)")
            fyers_redirect = st.text_input("Redirect URI", value="https://trade.fyers.in/api-login/redirect-uri/index.html")
        with f2:
            fyers_secret = st.text_input("FYERS Secret Key", type="password")
            st.caption("FYERS access token ప్రతిరోజూ ఉదయం 6:30 AM కు రీసెట్ అవుతుంది.")

        if fyers_app_id:
            auth_link = f"{FYERS_AUTH_URL}?client_id={fyers_app_id.strip()}&redirect_uri={quote(fyers_redirect.strip(), safe='')}&response_type=code&state=sample"
            st.markdown(f" [1. ఇక్కడ నొక్కి FYERS auth_code పొందండి]({auth_link})")

        fyers_auth_code = st.text_input("2. Redirect URL లోని auth_code పేస్ట్ చేయండి")

        if "fyers_token" not in st.session_state:
            st.session_state.fyers_token = ""

        if st.button("Generate FYERS Access Token", use_container_width=True):
            if fyers_app_id and fyers_secret and fyers_auth_code:
                tok, err = fyers_generate_access_token(fyers_app_id.strip(), fyers_secret.strip(), fyers_auth_code.strip())
                if tok:
                    st.session_state.fyers_token = tok
                    st.success("FYERS Access Token రెడీ అయింది!")
                else:
                    st.error(f"ఎర్రర్: {err}")
            else:
                st.warning("App ID, Secret Key మరియు auth_code అన్నీ ఇవ్వండి.")

        manual_fyers = st.text_input("Access Token (ఆటోమేటిక్‌గా వస్తుంది లేదా పేస్ట్ చేయండి)", value=st.session_state.fyers_token, type="password")
        active_token = manual_fyers.strip()

        r1, r2 = st.columns(2)
        with r1:
            auto_refresh = st.checkbox("Auto Refresh ఆన్")
        with r2:
            refresh_sec = st.selectbox("సమయం (సెకన్లు)", [15, 30, 60], index=1)

    elif data_mode == "Flattrade Live API":
        a1, a2 = st.columns(2)
        with a1:
            user_id = st.text_input("User ID (ఉదా: FT046536)")
            api_key = st.text_input("API Key")
        with a2:
            api_secret = st.text_input("API Secret", type="password")
            expiry_filter = st.text_input("Expiry (ఉదా: NIFTY 24DEC26)", value=f"{index_choice} ")

        if api_key:
            st.markdown(f" [1. ఇక్కడ నొక్కి request_code పొందండి]({FT_AUTH_URL.format(api_key=api_key)})")

        request_code = st.text_input("2. Redirect URL లోని request_code పేస్ట్ చేయండి")

        if "access_token" not in st.session_state:
            st.session_state.access_token = ""

        if st.button("Generate Access Token", use_container_width=True):
            if api_key and api_secret and request_code:
                tok, err = ft_generate_access_token(api_key.strip(), api_secret.strip(), request_code.strip())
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
vix_val = 0.0
nearest_exp = ""

if data_mode == "Demo Mode":
    st.caption("Demo Mode: నమూనా డేటా కనిపిస్తోంది. లైవ్ డేటా కోసం FYERS లేదా Flattrade Live API ఎంచుకోండి.")
    spot_price, atm_strike, vix_val, df = generate_demo_chain(index_choice, strike_count)
    df_candles = generate_demo_candles(spot_price, int(candle_tf))
    sample_tsym = f"{index_choice} DEMO"

elif data_mode == "FYERS Live API":
    if not (fyers_app_id and active_token):
        st.info("పై బాక్స్‌లో మీ FYERS App ID, Secret Key మరియు auth_code ఇచ్చి Access Token జనరేట్ చేయండి.")
        st.stop()

    fyers_symbol = "NSE:NIFTY50-INDEX" if index_choice == "NIFTY" else "BSE:SENSEX-INDEX"
    chain_resp = fyers_fetch_option_chain(fyers_app_id.strip(), active_token, fyers_symbol, strike_count)
    if chain_resp.get("s") != "ok":
        st.error(f"FYERS Option Chain లోడ్ కాలేదు: {chain_resp.get('message', chain_resp)}")
        st.stop()

    spot_price, vix_val, nearest_exp, df = fyers_build_chain_df(chain_resp, step)
    atm_strike = round(spot_price / step) * step if spot_price else 0
    df_candles = fyers_get_candles(fyers_app_id.strip(), active_token, fyers_symbol, candle_tf)
    sample_tsym = f"{fyers_symbol} | Exp: {nearest_exp}"

else:
    if not (user_id and active_token):
        st.info("పై బాక్స్‌లో మీ Flattrade User ID, API Key, Secret ఇచ్చి Access Token జనరేట్ చేయండి.")
        st.stop()

    spot_exch = "NSE" if index_choice == "NIFTY" else "BSE"
    spot_token = "26000" if index_choice == "NIFTY" else "1"
    opt_exch = "NFO" if index_choice == "NIFTY" else "BFO"

    spot_price = ft_get_spot_price(user_id.strip(), active_token, spot_exch, spot_token)
    atm_strike = round(spot_price / step) * step if spot_price else 0
    sample_tsym = ft_find_sample_symbol(user_id.strip(), active_token, opt_exch, expiry_filter.strip() or index_choice)

    if not sample_tsym or spot_price == 0:
        st.warning("Spot ప్రైస్ లేదా Expiry symbol దొరకలేదు. Expiry పేరు మరియు Token చెక్ చేయండి.")
        st.stop()

    chain_resp = ft_fetch_option_chain(user_id.strip(), active_token, opt_exch, sample_tsym, atm_strike, strike_count)
    if chain_resp.get("stat") != "Ok" or not chain_resp.get("values"):
        st.error(f"Option Chain లోడ్ కాలేదు: {chain_resp.get('emsg', chain_resp)}")
        st.stop()

    df = ft_build_chain_df(chain_resp["values"], user_id.strip(), active_token, opt_exch, spot_price, step)
    df_candles = ft_get_candles(user_id.strip(), active_token, spot_exch, spot_token, candle_tf)

# --- KPI మెట్రిక్స్ ---
total_ce_oi = int(df["CE_OI"].sum())
total_pe_oi = int(df["PE_OI"].sum())
pcr = round(total_pe_oi / total_ce_oi, 2) if total_ce_oi > 0 else 0.0
max_ce_strike = df.loc[df["CE_OI"].idxmax(), "Strike"] if total_ce_oi > 0 else 0
max_pe_strike = df.loc[df["PE_OI"].idxmax(), "Strike"] if total_pe_oi > 0 else 0

cols = st.columns(6 if vix_val > 0 else 5)
cols[0].metric(f"{index_choice}", f"{spot_price:,.2f}")
cols[1].metric("ATM", f"{int(atm_strike):,}")
cols[2].metric("PCR", f"{pcr:.2f}", delta="Bullish" if pcr > 1.05 else ("Bearish" if pcr < 0.85 else "Neutral"))
cols[3].metric("Res (Max CE)", f"{int(max_ce_strike):,}")
cols[4].metric("Sup (Max PE)", f"{int(max_pe_strike):,}")
if vix_val > 0:
    cols[5].metric("India VIX", f"{vix_val:.2f}")

# --- ట్రేడ్ రికమండేషన్ & GAMMA ALERT బాక్స్ ---
action, rec_strike, rec_sl, rec_tgt, sig_color, reason, trend, gamma_alert, gamma_msg = build_trade_signal(
    index_choice, spot_price, int(atm_strike), step, pcr, int(max_ce_strike), int(max_pe_strike), df_candles, df
)

if gamma_alert == "CALL_GAMMA":
    st.success(f" *{gamma_msg}* | ITM స్ట్రైక్: *{index_choice} {int(atm_strike) - step} CE*")
elif gamma_alert == "PUT_GAMMA":
    st.error(f" *{gamma_msg}* | ITM స్ట్రైక్: *{index_choice} {int(atm_strike) + step} PE*")
else:
    st.info(f" *Gamma Blast Status:* {gamma_msg}")

st.subheader("ట్రేడ్ రికమండేషన్ (PCR + OI + EMA 9/21)")
if sig_color == "success":
    st.success(f"*{action}* | సూచించిన ITM స్ట్రైక్: *{index_choice} {rec_strike} CE* | Spot SL: *{rec_sl:,.1f}* | Spot Target: *{rec_tgt:,.1f}*\n\n{reason}")
elif sig_color == "error":
    st.error(f"*{action}* | సూచించిన ITM స్ట్రైక్: *{index_choice} {rec_strike} PE* | Spot SL: *{rec_sl:,.1f}* | Spot Target: *{rec_tgt:,.1f}*\n\n{reason}")
else:
    st.warning(f"*{action}* | ATM: *{index_choice} {rec_strike}*\n\n{reason}")
st.caption("గమనిక: ఇది PCR, Max OI, Unwinding మరియు EMA 9/21 ఆధారంగా చూపే సాంకేతిక సూచన మాత్రమే (రెఫరెన్స్ కోసం). ట్రేడ్ తీసుకునే ముందు రిస్క్‌ను స్వయంగా పరిశీలించండి.")

# --- ట్యాబ్స్ ---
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
            increasing_line_color="#089981",
            decreasing_line_color="#F23645",
            increasing_fillcolor="#089981",
            decreasing_fillcolor="#F23645",
            name=index_choice,
        ))
        fig_c.add_trace(go.Scatter(x=df_candles["Time"], y=df_candles["EMA9"], mode="lines", name="EMA 9", line=dict(color="#3b82f6", width=1.8)))
        fig_c.add_trace(go.Scatter(x=df_candles["Time"], y=df_candles["EMA21"], mode="lines", name="EMA 21", line=dict(color="#f59e0b", width=1.8)))
        fig_c.update_layout(
            template="plotly_dark",
            height=450,
            xaxis_rangeslider_visible=False,
            xaxis=dict(
                nticks=10,
                tickangle=0,
                showgrid=True,
                gridcolor="rgba(128,128,128,0.2)",
            ),
            yaxis=dict(
                side="right",
                showgrid=True,
                gridcolor="rgba(128,128,128,0.2)",
            ),
            hovermode="x unified",
            margin=dict(l=10, r=55, t=40, b=30),
            title=f"{index_choice} ({candle_tf} నిమి.) — ట్రెండ్: {trend}",
        )
        st.plotly_chart(fig_c, use_container_width=True)
    else:
        st.info("లైవ్ క్యాండిల్ డేటా ప్రస్తుతానికి రాలేదు (మార్కెట్ తెరిచినప్పుడు కనిపిస్తుంది).")

    fig_chg = go.Figure()
    fig_chg.add_trace(go.Bar(x=df["Strike"].astype(str), y=df["CE_ChgOI"], name="Call Chg OI", marker_color="#f97316"))
    fig_chg.add_trace(go.Bar(x=df["Strike"].astype(str), y=df["PE_ChgOI"], name="Put Chg OI", marker_color="#10b981"))
    style_strike_bar_chart(fig_chg, "Strike-wise Change in OI (Call vs Put)", height=310, barmode="group")
    st.plotly_chart(fig_chg, use_container_width=True)

with tab_chain:
    if data_mode in ("Demo Mode", "FYERS Live API"):
        display_cols = ["CE_Delta", "CE_IV", "CE_OI", "CE_ChgOI", "CE_Vol", "CE_LTP", "Strike", "PE_LTP", "PE_Vol", "PE_ChgOI", "PE_OI", "PE_IV", "PE_Delta", "Zone"]
    else:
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
    fig_oi.add_trace(go.Bar(x=df["Strike"].astype(str), y=df["CE_OI"], name="Call OI", marker_color="#ef4444"))
    fig_oi.add_trace(go.Bar(x=df["Strike"].astype(str), y=df["PE_OI"], name="Put OI", marker_color="#22c55e"))
    style_strike_bar_chart(fig_oi, "Total Open Interest (Call vs Put)", height=380, barmode="group")
    st.plotly_chart(fig_oi, use_container_width=True)

    # --- GEX & DEX Bar Charts ---
    if "CE_GEX" in df.columns and "PE_GEX" in df.columns:
        gex_vals = df["CE_GEX"] - df["PE_GEX"]
        gex_title = "Net Gamma Exposure (GEX)"
    elif "CE_Gamma" in df.columns and "PE_Gamma" in df.columns:
        gex_vals = (df["CE_OI"] * df["CE_Gamma"]) - (df["PE_OI"] * df["PE_Gamma"])
        gex_title = "Net Gamma Exposure (GEX)"
    else:
        gex_vals = df["PE_OI"] - df["CE_OI"]
        gex_title = "Estimated GEX Proxy (Put OI - Call OI)"

    fig_gex = go.Figure()
    fig_gex.add_trace(go.Bar(
        x=df["Strike"].astype(str),
        y=gex_vals,
        name="Net GEX",
        marker_color=["#22c55e" if v >= 0 else "#ef4444" for v in gex_vals],
    ))
    style_strike_bar_chart(fig_gex, gex_title, height=340)
    st.plotly_chart(fig_gex, use_container_width=True)

    if "CE_DEX" in df.columns and "PE_DEX" in df.columns:
        dex_vals = df["CE_DEX"] + df["PE_DEX"]
        dex_title = "Net Delta Exposure (DEX)"
    elif "CE_Delta" in df.columns and "PE_Delta" in df.columns:
        dex_vals = (df["CE_OI"] * df["CE_Delta"]) + (df["PE_OI"] * df["PE_Delta"])
        dex_title = "Net Delta Exposure (DEX)"
    else:
        dex_vals = (df["CE_OI"] * 0.5) - (df["PE_OI"] * 0.5)
        dex_title = "Estimated DEX Proxy (Delta-Weighted OI)"

    fig_dex = go.Figure()
    fig_dex.add_trace(go.Bar(
        x=df["Strike"].astype(str),
        y=dex_vals,
        name="Net DEX",
        marker_color=["#3b82f6" if v >= 0 else "#f97316" for v in dex_vals],
    ))
    style_strike_bar_chart(fig_dex, dex_title, height=340)
    st.plotly_chart(fig_dex, use_container_width=True)

    # --- AOC-Style Support / Resistance & WTB / WTT Analysis ---
    st.subheader("AOC Style: Support & Resistance Status")

    def aoc_status(df_in, oi_col):
        top2 = df_in.nlargest(2, oi_col)
        if len(top2) < 2:
            return "—", "—", "Strong"
        first_strike = top2.iloc[0]["Strike"]
        first_oi = top2.iloc[0][oi_col]
        second_strike = top2.iloc[1]["Strike"]
        second_oi = top2.iloc[1][oi_col]
        if first_oi <= 0:
            return first_strike, "—", "Strong"
        pct = (second_oi / first_oi) * 100
        if pct >= 75:
            direction = "WTT (Weak Towards Top)" if second_strike > first_strike else "WTB (Weak Towards Bottom)"
            return first_strike, f"{second_strike} ({pct:.1f}%)", direction
        return first_strike, f"{second_strike} ({pct:.1f}%)", "Strong"

    res_strike, res_2nd, res_state = aoc_status(df, "CE_OI")
    sup_strike, sup_2nd, sup_state = aoc_status(df, "PE_OI")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"*Resistance (Max CE OI):* {res_strike}")
        st.markdown(f"*స్థితి:* {res_state}")
        st.caption(f"రెండవ అధిక CE OI: {res_2nd}")
    with c2:
        st.markdown(f"*Support (Max PE OI):* {sup_strike}")
        st.markdown(f"*స్థితి:* {sup_state}")
        st.caption(f"రెండవ అధిక PE OI: {sup_2nd}")

    if "WTB" in res_state and "Strong" in sup_state:
        aoc_mood = "Bearish Pressure (Resistance WTB)"
    elif "WTT" in sup_state and "Strong" in res_state:
        aoc_mood = "Bullish Pressure (Support WTT)"
    elif "WTT" in res_state and "WTT" in sup_state:
        aoc_mood = "Strong Bullish Shift (Both WTT)"
    elif "WTB" in res_state and "WTB" in sup_state:
        aoc_mood = "Strong Bearish Shift (Both WTB)"
    elif "Strong" in res_state and "Strong" in sup_state:
        aoc_mood = "Rangebound / Sideways (Both Strong)"
    else:
        aoc_mood = "Mixed / Wait for Confirmation"

    st.info(f"*AOC Market Bias:* {aoc_mood}")

st.caption(f"చివరి అప్‌డేట్: {datetime.now(tz=IST).strftime('%H:%M:%S')} | {sample_tsym}")

if auto_refresh and data_mode in ("FYERS Live API", "Flattrade Live API"):
    time.sleep(refresh_sec)
    st.rerun()
