import calendar, hmac
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

GREEN, RED, BLUE, MUTED, GRID = "#26A69A", "#EF5350", "#2962FF", "#787B86", "#2A2E39"
BASE_ASSETS = ["XAUUSD", "NAS100", "US500", "US30", "EURUSD", "GBPUSD", "USDJPY", "EURJPY", "GBPJPY"]
ACCOUNTS = ["Real", "Fondeo", "Demo", "Backtest"]
ERRORS = ["Ninguno", "FOMO", "Venganza", "Moví el SL", "Entrada anticipada", "Sobreoperar", "Exceso de riesgo", "Salida anticipada"]
DAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

st.set_page_config(page_title="Diario de trading", page_icon="📈", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&display=swap');
html, body, p, input, button, label, h1, h2, h3 {font-family:'IBM Plex Sans',sans-serif !important;}
.block-container {max-width:1180px; padding-top:3rem;}
.strip {display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:1px; background:#2A2E39; border:1px solid #2A2E39; border-radius:6px; overflow:hidden; margin:8px 0 20px;}
.kpi {background:#1E222D; padding:12px 16px;} .kpi small {color:#787B86;}
.kpi b {display:block; font-size:1.45rem; font-weight:600; font-variant-numeric:tabular-nums;}
.cal {display:grid; grid-template-columns:repeat(7,1fr); gap:3px; font-variant-numeric:tabular-nums;}
.cal div {min-height:54px; padding:4px 6px; border-radius:3px; background:#1E222D; font-size:.75rem; color:#787B86;}
.cal .h {min-height:0; background:none;} .cal .w {background:#26A69A33;} .cal .l {background:#EF535033;}
.cal b {display:block; color:#D1D4DC; font-size:.85rem; overflow:hidden;}
</style>""", unsafe_allow_html=True)

def secret(key):
    try:
        return st.secrets.get(key)
    except FileNotFoundError:
        return None

# Contraseña opcional: solo se pide si existe APP_PASSWORD en los secrets
password = secret("APP_PASSWORD")
if password and not st.session_state.get("auth"):
    typed = st.text_input("Contraseña", type="password")
    if typed and hmac.compare_digest(typed.encode(), str(password).encode()):
        st.session_state.auth = True
        st.rerun()
    elif typed:
        st.error("Contraseña incorrecta")
    st.stop()

# ---------- Datos: Supabase, o memoria temporal (modo demo) ----------
@st.cache_resource
def client():
    if not secret("SUPABASE_URL"):
        return None
    from supabase import create_client
    return create_client(secret("SUPABASE_URL"), secret("SUPABASE_KEY"))

db = client()
st.session_state.setdefault("trades", [])
st.session_state.setdefault("assets", BASE_ASSETS.copy())

def load_trades():
    if not db:
        return st.session_state.trades
    rows = []
    while True:
        page = db.table("trades").select("*").order("id").range(len(rows), len(rows) + 999).execute().data
        rows += page
        if len(page) < 1000:
            return rows

def add_trade(row):
    if db:
        db.table("trades").insert(row).execute()
    else:
        row["id"] = max([t["id"] for t in st.session_state.trades], default=0) + 1
        st.session_state.trades.append(row)

def update_trade(i, changes):
    if db:
        db.table("trades").update(changes).eq("id", i).execute()
    else:
        next(t for t in st.session_state.trades if t["id"] == i).update(changes)

def delete_trade(i):
    if db:
        db.table("trades").delete().eq("id", i).execute()
    else:
        st.session_state.trades = [t for t in st.session_state.trades if t["id"] != i]

def load_assets():
    if not db:
        return st.session_state.assets
    return [a["simbolo"] for a in db.table("activos").select("*").execute().data]

def set_asset(symbol, add):
    if db:
        q = db.table("activos")
        (q.upsert({"simbolo": symbol}) if add else q.delete().eq("simbolo", symbol)).execute()
    elif add and symbol not in st.session_state.assets:
        st.session_state.assets.append(symbol)
    elif not add:
        st.session_state.assets.remove(symbol)

def session_of(hour):  # hora de Perú; puede variar 1 h por el horario de verano de EE. UU. y Europa
    if hour >= 19 or hour < 2: return "Asia"
    if hour < 8: return "Londres"
    if hour < 16: return "Nueva York"
    return "Fuera de sesión"

def chart(fig, title, height=260):
    fig.update_layout(title=title, height=height, margin=dict(l=8, r=8, t=40, b=8), template="plotly_dark",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_yaxes(gridcolor=GRID)
    st.plotly_chart(fig, config={"displayModeBar": False})

def bars(data, column, title):
    g = data.groupby(column)["r"].agg(["sum", "count"])
    if column == "dia":
        g = g.reindex([d for d in DAYS if d in g.index])
    chart(go.Figure(go.Bar(x=g.index, y=g["sum"], marker_color=[GREEN if v >= 0 else RED for v in g["sum"]],
                           text=[f"{int(n)} ops" for n in g["count"]])), title)

# ---------- Interfaz ----------
now = datetime.now(ZoneInfo("America/Lima"))
left, right = st.columns([3, 1])
left.title("Diario de trading")
account = right.selectbox("Cuenta", ACCOUNTS)
if not db:
    st.warning("Modo demo: los datos se borran al recargar. Conecta Supabase para guardarlos.")

df = pd.DataFrame(load_trades())
if not df.empty:
    df = df[df.cuenta == account].sort_values(["fecha", "hora"]).reset_index(drop=True)
assets = sorted(load_assets())
panel, new, history, settings = st.tabs(["Panel", "Nuevo trade", "Historial", "Activos"])

with new:
    side = st.radio("Dirección", ["Compra", "Venta"], horizontal=True)
    with st.form("trade", clear_on_submit=True):
        a, b, c = st.columns(3)
        asset = a.selectbox("Activo", assets)
        day = b.date_input("Fecha", now.date())
        hour = c.time_input("Hora de entrada (Perú)", now.time().replace(second=0, microsecond=0), step=60)
        a, b, c = st.columns(3)
        risk = a.number_input("Riesgo ($)", min_value=0.0, value=None)
        pnl = b.number_input("Resultado neto ($)", value=None, help="Con comisiones y swap. Negativo si perdiste.")
        setup = c.text_input("Setup")
        a, b = st.columns(2)
        error = a.selectbox("Error", ERRORS)
        plan = b.toggle("Seguí mi plan", value=True)
        with st.expander("Precios, lote y gráfico (opcional)"):
            cols = st.columns(4)
            entry, sl, tp, lot = [col.number_input(n, value=None, format="%.5f") for col, n in zip(cols, ["Entrada", "SL", "TP", "Lote"])]
            link = st.text_input("Enlace del gráfico (TradingView)")
        note = st.text_area("Nota: ¿qué aprendiste?")
        if st.form_submit_button("Guardar trade", type="primary"):
            if not asset or not risk or pnl is None:
                st.error("Completa activo, riesgo (mayor que 0) y resultado.")
            else:
                add_trade(dict(fecha=str(day), hora=hour.strftime("%H:%M"), cuenta=account, activo=asset, direccion=side,
                               sesion=session_of(hour.hour), riesgo=risk, pnl=pnl, setup=setup.strip(), plan=plan,
                               error=error, entrada=entry, sl=sl, tp=tp, lote=lot, grafico=link, nota=note))
                st.toast("Trade guardado")
                st.rerun()

with panel:
    if df.empty:
        st.info(f"Aún no hay trades en la cuenta {account}. Registra el primero en «Nuevo trade».")
    else:
        d = df.copy()
        d["r"] = d.pnl.astype(float) / d.riesgo.astype(float)
        d["date"] = pd.to_datetime(d.fecha)
        d["dia"] = d.date.dt.weekday.map(lambda i: DAYS[i])
        d["setup"] = d.setup.replace("", "Sin setup").fillna("Sin setup")
        equity = d.pnl.astype(float).cumsum()
        drawdown = (equity - equity.cummax().clip(lower=0)).min()
        wins, losses = d[d.pnl > 0], d[d.pnl < 0]
        pf = f"{wins.pnl.sum() / -losses.pnl.sum():.2f}" if len(losses) else "sin pérdidas"
        rr = f"{wins.r.mean() / -losses.r.mean():.2f}" if len(wins) and len(losses) else "n/d"
        total = equity.iloc[-1]
        kpis = [("Resultado neto", f"{total:+,.2f} $", GREEN if total >= 0 else RED),
                ("Win rate", f"{len(wins) / len(d):.0%}", ""), ("Ganancia / pérdida media", rr, ""),
                ("Expectativa", f"{d.r.mean():+.2f} R", GREEN if d.r.mean() >= 0 else RED),
                ("Profit factor", pf, ""), ("Drawdown máximo", f"{drawdown:,.2f} $", RED if drawdown < 0 else "")]
        st.markdown('<div class="strip">' + "".join(
            f'<div class="kpi"><small>{k}</small><b style="color:{c or "#D1D4DC"}">{v}</b></div>' for k, v, c in kpis) + "</div>",
            unsafe_allow_html=True)
        if len(d) < 30:
            st.caption(f"Llevas {len(d)} trades: aún es poca muestra para sacar conclusiones.")
        a, b = st.columns([3, 2])
        with a:
            chart(go.Figure(go.Scatter(x=list(range(1, len(d) + 1)), y=equity, line=dict(color=BLUE, width=2), fill="tozeroy")),
                  "Resultado acumulado ($) por trade", 340)
        with b:
            months = sorted(d.date.dt.strftime("%Y-%m").unique(), reverse=True)
            month = st.selectbox("Mes", months)
            daily = d.groupby("fecha").pnl.sum().to_dict()
            html = "".join(f'<div class="h">{x}</div>' for x in DAYS)
            for week in calendar.monthcalendar(*map(int, month.split("-"))):
                for n in week:
                    v = daily.get(f"{month}-{n:02d}")
                    cls = "h" if n == 0 or v is None else "w" if v > 0 else "l" if v < 0 else ""
                    if n and v is None: cls = ""
                    html += f'<div class="{cls}">{n or ""}{"" if v is None else f"<b>{v:+,.0f}</b>"}</div>'
            st.markdown(f'<div class="cal">{html}</div>', unsafe_allow_html=True)
        a, b = st.columns(2)
        with a:
            bars(d, "activo", "R por activo"); bars(d, "dia", "R por día"); bars(d, "setup", "R por setup")
        with b:
            bars(d, "sesion", "R por sesión"); bars(d.assign(p=d.plan.map({True: "Con plan", False: "Sin plan"})), "p", "Plan vs. impulso (R)")
            bars(d, "error", "Costo de cada error (R)")

with history:
    if df.empty:
        st.info("Sin operaciones todavía.")
    else:
        pick = st.multiselect("Filtrar por activo", sorted(df.activo.unique()))
        view = df[df.activo.isin(pick)] if pick else df
        view = view[["id", "fecha", "hora", "activo", "direccion", "sesion", "setup", "riesgo", "pnl", "plan", "error", "nota", "grafico"]].iloc[::-1].reset_index(drop=True)
        view["Eliminar"] = False
        editable = ["riesgo", "pnl", "plan", "error", "nota", "Eliminar"]
        edited = st.data_editor(view, hide_index=True, key=f"ed-{account}-{pick}",
                                disabled=[c for c in view.columns if c not in editable],
                                column_config={"id": None, "grafico": st.column_config.LinkColumn("gráfico"),
                                               "riesgo": st.column_config.NumberColumn(min_value=0.01, required=True),
                                               "pnl": st.column_config.NumberColumn(required=True),
                                               "error": st.column_config.SelectboxColumn(options=ERRORS, required=True)})
        a, b = st.columns(2)
        if a.button("Guardar cambios"):
            for old, row in zip(view.to_dict("records"), edited.to_dict("records")):
                if row["Eliminar"]:
                    delete_trade(int(old["id"]))
                    continue
                changes = {k: row[k] for k in editable[:-1] if row[k] != old[k] and not pd.isna(row[k])}
                if changes:
                    update_trade(int(old["id"]), changes)
            st.rerun()
        b.download_button("Descargar copia CSV", df.to_csv(index=False), "trades.csv", "text/csv")

with settings:
    with st.form("add", clear_on_submit=True):
        symbol = st.text_input("Nuevo activo (ej. BTCUSD)").strip().upper()
        if st.form_submit_button("Agregar activo") and symbol:
            set_asset(symbol, True)
            st.rerun()
    gone = st.selectbox("Quitar activo", assets, index=None)
    if st.button("Quitar", disabled=not gone):
        set_asset(gone, False)
        st.rerun()
