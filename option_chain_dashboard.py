import hashlib
import json
import time
import random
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
        time_val = max(8.0, (step * 2.2) - dist * (step * 0.18))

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

# --- మొబైల్ ఫ్రెండ్లీ టాప్ సెట్టింగ్స్ ---
st.title("Option Chain Pro")

with st.expander("సెట్టింగ్స్ & Flattrade API లాగిన్ (ఇక్కడ నొక్కండి)", expanded=True):
    col_m1, col_m2, col_m3 = st.columns(3)
    with col_m1:
        data_mode = st.selectbox("మోడ్", ["Demo Mode", "Flattrade Live API"])
    with col_m2:
        index_choice = st.selectbox("ఇండెక్స్", ["NIFTY", "SENSEX"])
    with col_m3:
        strike_count = st.slider("స్ట్రైక్స్ (+/-)", 5, 12, 7)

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

# --- చార్ట్స్ (OI & Change in OI) ---
tab1, tab2, tab3 = st.tabs(["Option Chain", "Total OI Chart", "Change in OI"])

with tab1:
    display_cols = ["CE_OI", "CE_ChgOI", "CE_Vol", "CE_LTP", "Strike", "PE_LTP", "PE_Vol", "PE_ChgOI", "PE_OI", "Zone"]
    def highlight_zone(row):
        if row["Zone"] == "ATM":
            return ["background-color: rgba(250, 204, 21, 0.30); font-weight: bold"] * len(row)
        return [""] * len(row)
    st.dataframe(df[display_cols].style.apply(highlight_zone, axis=1), use_container_width=True, height=460)

with tab2:
    fig_oi = go.Figure()
    fig_oi.add_trace(go.Bar(x=df["Strike"], y=df["CE_OI"], name="Call OI", marker_color="#ef4444"))
    fig_oi.add_trace(go.Bar(x=df["Strike"], y=df["PE_OI"], name="Put OI", marker_color="#22c55e"))
    fig_oi.update_layout(barmode="group", height=340, margin=dict(l=5, r=5, t=25, b=5))
    st.plotly_chart(fig_oi, use_container_width=True)

with tab3:
    fig_chg = go.Figure()
    fig_chg.add_trace(go.Bar(x=df["Strike"], y=df["CE_ChgOI"], name="Call Chg OI", marker_color="#f97316"))
    fig_chg.add_trace(go.Bar(x=df["Strike"], y=df["PE_ChgOI"], name="Put Chg OI", marker_color="#10b981"))
    fig_chg.update_layout(barmode="group", height=340, margin=dict(l=5, r=5, t=25, b=5))
    st.plotly_chart(fig_chg, use_container_width=True)

st.caption(f"చివరి అప్‌డేట్: {time.strftime('%H:%M:%S')} | {sample_tsym}")

if auto_refresh and data_mode == "Flattrade Live API":
    time.sleep(refresh_sec)
    st.rerun()import hashlib
import json
import time
import random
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
        time_val = max(8.0, (step * 2.2) - dist * (step * 0.18))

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

# --- మొబైల్ ఫ్రెండ్లీ టాప్ సెట్టింగ్స్ ---
st.title("Option Chain Pro")

with st.expander("సెట్టింగ్స్ & Flattrade API లాగిన్ (ఇక్కడ నొక్కండి)", expanded=True):
    col_m1, col_m2, col_m3 = st.columns(3)
    with col_m1:
        data_mode = st.selectbox("మోడ్", ["Demo Mode", "Flattrade Live API"])
    with col_m2:
        index_choice = st.selectbox("ఇండెక్స్", ["NIFTY", "SENSEX"])
    with col_m3:
        strike_count = st.slider("స్ట్రైక్స్ (+/-)", 5, 12, 7)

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

# --- చార్ట్స్ (OI & Change in OI) ---
tab1, tab2, tab3 = st.tabs(["Option Chain", "Total OI Chart", "Change in OI"])

with tab1:
    display_cols = ["CE_OI", "CE_ChgOI", "CE_Vol", "CE_LTP", "Strike", "PE_LTP", "PE_Vol", "PE_ChgOI", "PE_OI", "Zone"]
    def highlight_zone(row):
        if row["Zone"] == "ATM":
            return ["background-color: rgba(250, 204, 21, 0.30); font-weight: bold"] * len(row)
        return [""] * len(row)
    st.dataframe(df[display_cols].style.apply(highlight_zone, axis=1), use_container_width=True, height=460)

with tab2:
    fig_oi = go.Figure()
    fig_oi.add_trace(go.Bar(x=df["Strike"], y=df["CE_OI"], name="Call OI", marker_color="#ef4444"))
    fig_oi.add_trace(go.Bar(x=df["Strike"], y=df["PE_OI"], name="Put OI", marker_color="#22c55e"))
    fig_oi.update_layout(barmode="group", height=340, margin=dict(l=5, r=5, t=25, b=5))
    st.plotly_chart(fig_oi, use_container_width=True)

with tab3:
    fig_chg = go.Figure()
    fig_chg.add_trace(go.Bar(x=df["Strike"], y=df["CE_ChgOI"], name="Call Chg OI", marker_color="#f97316"))
    fig_chg.add_trace(go.Bar(x=df["Strike"], y=df["PE_ChgOI"], name="Put Chg OI", marker_color="#10b981"))
    fig_chg.update_layout(barmode="group", height=340, margin=dict(l=5, r=5, t=25, b=5))
    st.plotly_chart(fig_chg, use_container_width=True)

st.caption(f"చివరి అప్‌డేట్: {time.strftime('%H:%M:%S')} | {sample_tsym}")

if auto_refresh and data_mode == "Flattrade Live API":
    time.sleep(refresh_sec)
    st.rerun()