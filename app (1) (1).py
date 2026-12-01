"""
Evaluación financiera interactiva del proyecto:
Planta productora de cold brew embotellado con café peruano en Lima Metropolitana
Grupo 5 · Formulación y Evaluación de Proyectos (UPN)

Reproduce el modelo del informe T2 (versión 24): soles constantes de 2026, sin IGV,
horizonte 2027–2031. Ejecutar con:  streamlit run app.py
"""
import copy
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Cold Brew · Evaluación financiera", page_icon="☕", layout="wide")

CAFE = "#8B7BFF"
HIELO = "#1d74c4"
VERDE = "#1a7f4b"
ROJO = "#c0302b"
AMBAR = "#a15c00"
YRS = ["2027", "2028", "2029", "2030", "2031"]
Y6 = ["Año 0"] + YRS

# ---------------------------------------------------------------- datos base
BASE = dict(
    mkt1=6239961.0, mktGrowth=4.2825, share0=1.75, share1=2.25, share2=2.75, share3=3.25, share4=3.75,
    demFactor=100.0, pvp=14.90, mCanal=30.0, canal=84.0, reject=1.0, capacity=425500.0,
    mdBase=2.576537, cafe=50.0, mod=57213.0, moi=52929.0, rent=119301.0, otrosCif=51945.0,
    gav=216825.0, distU=0.45, maq=281460.0, depRate=10.0, adec=33653.0, intang=25000.0, gar=22093.0,
    ktDays=60.0, cok=22.0, uit=5500.0, t1=10.0, t2=29.5,
    loanP=200000.0, loanTea=19.2, loanN=60.0, loanGrace=2.0, loanFees=1081.0,
)
FIJOS = dict(cafeBase=50.0, cafeKg=0.02937, miU=0.033472, enFix=12641.0, enU=0.007559, intangIgvShare=94.8)

SCEN = {
    "Base": ({}, [850104, 0.620, 895801, 0.787, 2.91]),
    "Pesimista: demanda 50 %": ({"demFactor": 50.0}, [-335940, 0.041, -306747, 0.015, -2.86]),
    "Optimista: mercado crece 6,9 %": ({"mktGrowth": 6.9}, [1081192, 0.700, 1126890, 0.889, 3.34]),
    "Precio −10 %": ({"pvp": 13.41}, [512415, 0.467, 552528, 0.571, 1.38]),
    "Café +20 %": ({"cafe": 60.0}, [740784, 0.568, 785358, 0.711, 2.49]),
    "TEA 30 %": ({"loanTea": 30.0}, [850104, 0.620, 872064, 0.770, 2.45]),
}

CAMPOS = [
    ("Mercado y ventas", [
        ("mkt1", "Mercado año 1 (botellas)", 1000.0), ("mktGrowth", "Crecimiento del mercado (% anual)", 0.01),
        ("demFactor", "Factor de demanda (% de lo proyectado)", 5.0),
        ("share0", "Participación 2027 (%)", 0.05), ("share1", "Participación 2028 (%)", 0.05),
        ("share2", "Participación 2029 (%)", 0.05), ("share3", "Participación 2030 (%)", 0.05),
        ("share4", "Participación 2031 (%)", 0.05)]),
    ("Precio y canales", [
        ("pvp", "Precio al público con IGV (S/)", 0.1), ("mCanal", "Margen del canal minorista (%)", 1.0),
        ("canal", "Ventas por canal minorista (%)", 1.0)]),
    ("Costos", [
        ("cafe", "Precio del café tostado (S/ por kg)", 1.0), ("mdBase", "Materiales por botella con café a S/ 50 (S/)", 0.01),
        ("reject", "Rechazo en control final (%)", 0.5), ("mod", "Mano de obra directa (S/ al año)", 1000.0),
        ("moi", "Mano de obra indirecta (S/ al año)", 1000.0), ("rent", "Alquiler de planta en CIF (S/ al año)", 1000.0),
        ("otrosCif", "Otros CIF (S/ al año)", 1000.0), ("gav", "Gastos adm. y de ventas (S/ al año)", 1000.0),
        ("distU", "Distribución refrigerada (S/ por botella)", 0.01), ("capacity", "Capacidad instalada (botellas al año)", 1000.0)]),
    ("Inversión y capital de trabajo", [
        ("maq", "Maquinaria y equipos (S/)", 1000.0), ("depRate", "Depreciación de maquinaria (% anual)", 1.0),
        ("adec", "Adecuación del local (S/)", 500.0), ("intang", "Intangibles y preoperativos (S/)", 500.0),
        ("gar", "Garantía de alquiler (S/)", 500.0), ("ktDays", "Capital de trabajo (días de desfase)", 5.0)]),
    ("Impuestos y tasa de descuento", [
        ("cok", "COK (%)", 0.5), ("uit", "UIT (S/)", 100.0), ("t1", "IR primer tramo hasta 15 UIT (%)", 0.5),
        ("t2", "IR sobre el exceso (%)", 0.5)]),
    ("Préstamo (evaluación final)", [
        ("loanP", "Monto del préstamo (S/)", 5000.0), ("loanTea", "TEA (%)", 0.5), ("loanN", "Plazo (meses)", 6.0),
        ("loanGrace", "Gracia con solo intereses (meses)", 1.0), ("loanFees", "Gastos iniciales del crédito (S/)", 100.0)]),
]


# ---------------------------------------------------------------- formato
def nf(x, d=0):
    if x is None or not math.isfinite(x):
        return "—"
    return f"{x:,.{d}f}"


def pc(x, d=1):
    return "—" if x is None or not math.isfinite(x) else f"{x * 100:,.{d}f} %"


def sol(x):
    if x is None or not math.isfinite(x):
        return "—"
    return ("−S/ " if x < 0 else "S/ ") + f"{abs(x):,.0f}"


def anios(x):
    return f"{x:,.2f} años" if x is not None and math.isfinite(x) else "> 5 años"


# ---------------------------------------------------------------- modelo
def npv(f, r):
    return sum(v / (1 + r) ** t for t, v in enumerate(f))


def irr(f):
    if not f[0] < 0:
        return float("nan")
    lo, hi = -0.99, 20.0
    if npv(f, lo) * npv(f, hi) > 0:
        return float("nan")
    for _ in range(200):
        m = (lo + hi) / 2
        if npv(f, m) > 0:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def payback(f):
    acc = f[0]
    for t in range(1, len(f)):
        prev = acc
        acc += f[t]
        if acc >= 0:
            return t - 1 + (-prev) / f[t]
    return float("nan")


def indicadores(f, r):
    disc = [v / (1 + r) ** t for t, v in enumerate(f)]
    acc, s = [], 0.0
    for v in f:
        s += v
        acc.append(s)
    return dict(van=npv(f, r), tir=irr(f), pri=payback(f), prid=payback(disc),
                bc=sum(disc[1:]) / (-f[0]) if f[0] else float("nan"), acc=acc)


def prestamo(S):
    z = [0.0] * 5
    intr, am, cuota, bal = z[:], z[:], z[:], z[:]
    P = S["loanP"]
    if P <= 0:
        return dict(int=intr, am=am, cuota=cuota, bal=bal, tem=0.0, pay=0.0, tcea=float("nan"))
    tem = (1 + S["loanTea"] / 100) ** (1 / 12) - 1
    n = max(1, round(S["loanN"]))
    gr = min(round(S["loanGrace"]), n - 1)
    pay = P * tem / (1 - (1 + tem) ** (-(n - gr)))
    b, pagos = P, []
    for m in range(1, n + 1):
        i = b * tem
        c = i if m <= gr else pay
        a = c - i
        b -= a
        y = math.ceil(m / 12) - 1
        if y < 5:
            intr[y] += i
            am[y] += a
            cuota[y] += c
            bal[y] = max(b, 0.0)
        pagos.append(c)
    tm = irr([-(P - S["loanFees"])] + pagos)
    return dict(int=intr, am=am, cuota=cuota, bal=bal, tem=tem, pay=pay, tcea=(1 + tm) ** 12 - 1)


def modelo(S, carry=False):
    S = {**FIJOS, **S}
    R = range(5)
    share = [S[f"share{i}"] for i in R]
    g = S["mktGrowth"] / 100
    mkt = [S["mkt1"] * (1 + g) ** i for i in R]
    units = [mkt[i] * share[i] / 100 * S["demFactor"] / 100 for i in R]
    p_sin = S["pvp"] / 1.18
    p_canal = p_sin * (1 - S["mCanal"] / 100)
    price = S["canal"] / 100 * p_canal + (1 - S["canal"] / 100) * p_sin
    sales = [u * price for u in units]
    prod = [math.ceil(u * (1 + S["reject"] / 100) / 100 - 1e-9) * 100 for u in units]
    md_u = S["mdBase"] + S["cafeKg"] * (S["cafe"] - S["cafeBase"])
    md = [p * md_u for p in prod]
    mi = [p * S["miU"] for p in prod]
    en = [S["enFix"] + p * S["enU"] for p in prod]
    dep_m = S["maq"] * S["depRate"] / 100
    cif = [S["moi"] + mi[i] + en[i] + S["rent"] + dep_m + S["otrosCif"] for i in R]
    cprod = [md[i] + S["mod"] + cif[i] for i in R]
    cu = [cprod[i] / prod[i] if prod[i] else 0 for i in R]
    ub = [sales[i] - cprod[i] for i in R]
    dist = [u * S["distU"] for u in units]
    dep_o = S["adec"] / 5 + S["intang"] / 5
    da = dep_m + dep_o
    ebit = [ub[i] - S["gav"] - dist[i] - dep_o for i in R]
    ebitda = [e + da for e in ebit]
    tramo = 15 * S["uit"]

    def tax_of(b):
        if b <= 0:
            return 0.0
        if b <= tramo:
            return b * S["t1"] / 100
        return tramo * S["t1"] / 100 + (b - tramo) * S["t2"] / 100

    def taxes(bases):
        loss, out = 0.0, []
        for b in bases:
            x = b
            if x < 0:
                if carry:
                    loss += -x
                x = 0.0
            elif loss > 0:
                u = min(loss, x)
                x -= u
                loss -= u
            out.append(tax_of(x))
        return out

    ir = taxes(ebit)
    ni = [ebit[i] - ir[i] for i in R]
    desemb = [cprod[i] - dep_m + S["gav"] + dist[i] for i in R]
    kt = [d * S["ktDays"] / 360 for d in desemb]
    kt_inv = [kt[0]] + [kt[i] - kt[i - 1] for i in range(1, 5)]
    igv_inv = 0.18 * (S["maq"] + S["adec"] + S["intang"] * S["intangIgvShare"] / 100)
    fixed_inv = S["maq"] + S["adec"] + S["intang"] + S["gar"]
    I0 = fixed_inv + igv_inv + kt[0]
    vr = S["maq"] - dep_m * 5
    fce = [-I0]
    for i in R:
        f = ni[i] + da
        if i == 0:
            f += igv_inv
        if i < 4:
            f -= kt_inv[i + 1]
        else:
            f += kt[4] + vr + S["gar"]
        fce.append(f)
    ind = indicadores(fce, S["cok"] / 100)
    ind["roi"] = sum(ni) / I0
    L = prestamo(S)
    ebit_l = [ebit[i] - L["int"][i] - (S["loanFees"] if i == 0 and S["loanP"] > 0 else 0) for i in R]
    ir_l = taxes(ebit_l)
    ni_l = [ebit_l[i] - ir_l[i] for i in R]
    shield = [ir[i] - ir_l[i] for i in R]
    ffn = [S["loanP"] - S["loanFees"] if S["loanP"] > 0 else 0.0] + [-L["am"][i] - L["int"][i] + shield[i] for i in R]
    fcf = [fce[i] + ffn[i] for i in range(6)]
    ind_f = indicadores(fcf, S["cok"] / 100)
    ind_f["roi"] = sum(ni_l) / (-fcf[0]) if fcf[0] else float("nan")
    covs = [(ebitda[i] - ir_l[i]) / L["cuota"][i] for i in R if L["cuota"][i] > 0]
    cover = min(covs) if covs else float("inf")
    cvu = (md_u + S["miU"] + S["enU"]) * (1 + S["reject"] / 100) + S["distU"]
    CF = S["mod"] + S["moi"] + S["enFix"] + S["rent"] + dep_m + S["otrosCif"] + S["gav"] + dep_o
    pe = CF / (price - cvu) if price > cvu else float("nan")
    return dict(mkt=mkt, share=share, units=units, price=price, p_sin=p_sin, p_canal=p_canal, sales=sales, prod=prod,
                md_u=md_u, md=md, mi=mi, en=en, dep_m=dep_m, cif=cif, cprod=cprod, cu=cu, ub=ub, dist=dist,
                dep_o=dep_o, da=da, ebit=ebit, ebitda=ebitda, ir=ir, ni=ni, kt=kt, kt_inv=kt_inv, igv_inv=igv_inv,
                fixed_inv=fixed_inv, I0=I0, vr=vr, fce=fce, ind=ind, L=L, ni_l=ni_l, shield=shield, ffn=ffn,
                fcf=fcf, ind_f=ind_f, cover=cover, cvu=cvu, CF=CF, pe=pe,
                cap=[p / S["capacity"] for p in prod], S=S)


# ---------------------------------------------------------------- estado y barra lateral
def aplicar(valores):
    for k, v in valores.items():
        st.session_state[k] = float(v)


def al_cambiar_escenario():
    aplicar({**BASE, **SCEN[st.session_state["escenario"]][0]})


def restablecer():
    st.session_state["escenario"] = "Base"
    aplicar(BASE)


if "init" not in st.session_state:
    aplicar(BASE)
    st.session_state["init"] = True

with st.sidebar:
    st.header("Supuestos")
    st.selectbox("Escenario", list(SCEN), key="escenario", on_change=al_cambiar_escenario)
    st.button("Volver a los valores del informe", on_click=restablecer, width="stretch")
    carry = st.checkbox("Compensar pérdidas tributarias de años anteriores", value=False,
                        help="Ley del Impuesto a la Renta, art. 50. El informe no las compensa.")
    for titulo, campos in CAMPOS:
        with st.expander(titulo, expanded=titulo == "Mercado y ventas"):
            for k, lab, paso in campos:
                st.number_input(lab, key=k, step=paso, format="%.4f" if paso < 0.1 else "%.2f" if paso < 1 else "%.0f")
    cambiados = [lab for _, cs in CAMPOS for k, lab, _ in cs if abs(st.session_state[k] - BASE[k]) > 1e-9]
    if cambiados:
        st.caption("Cambiado respecto al informe: " + "; ".join(cambiados))

S = {k: float(st.session_state[k]) for k in BASE}
m = modelo(S, carry)
I, IF = m["ind"], m["ind_f"]


def run(**cambios):
    return modelo({**S, **cambios}, carry)


# ---------------------------------------------------------------- utilidades de tablas y gráficos
def tabla(filas, cols, total=()):
    """filas: lista de (etiqueta, valores, formato)."""
    datos = []
    for lab, vals, fmt in filas:
        datos.append([lab] + [("" if v is None else fmt(v)) for v in vals])
    df = pd.DataFrame(datos, columns=["Concepto"] + cols)
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={c: st.column_config.TextColumn(c) for c in cols})


def lay(fig, h=340, **kw):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="rgba(0,0,0,0)",
                      paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.15), **kw)
    fig.update_xaxes(type="category")
    fig.update_yaxes(gridcolor="rgba(128,128,128,.2)", zerolinecolor="rgba(128,128,128,.6)", separatethousands=True)
    return fig


def recs(lista):
    st.markdown("\n".join(f"- {x}" for x in lista))


neg = lambda a: [-v for v in a]
f0 = lambda v: nf(v)
f2 = lambda v: nf(v, 2)

# ---------------------------------------------------------------- cabecera
st.caption("Planta de cold brew embotellado con café peruano · Lima Metropolitana · Grupo 5 · "
           "Formulación y Evaluación de Proyectos")
if I["van"] > 0:
    st.title(f"Con {sol(m['I0'])} de inversión, el proyecto deja un VANE de {sol(I['van'])} "
             f"y se recupera en {nf(I['pri'], 1)} años")
else:
    st.title(f"Con estos supuestos el proyecto no es viable: el VANE es {sol(I['van'])}")

KPIS = [
    ("VANE", sol(I["van"]), f"al COK de {nf(S['cok'], 1)} %"),
    ("TIRE", pc(I["tir"]), f"frente a un COK de {nf(S['cok'], 1)} %"),
    ("B/C", nf(I["bc"], 2), "por sol invertido"),
    ("PRI", anios(I["pri"]), "descontado: " + anios(I["prid"])),
    ("VANF con préstamo", sol(IF["van"]), "TIRF " + pc(IF["tir"])),
    ("Utilidad neta 2031", sol(m["ni"][4]), "margen " + pc(m["ni"][4] / m["sales"][4])),
]
for fila in (KPIS[:3], KPIS[3:]):
    for col, (lab, val, sub) in zip(st.columns(3), fila):
        col.metric(lab, val)
        col.caption(sub)

fig = go.Figure()
fig.add_scatter(x=Y6, y=I["acc"], name="Flujo económico acumulado (sin préstamo)", mode="lines+markers",
                line=dict(color=CAFE, width=3))
fig.add_scatter(x=Y6, y=IF["acc"], name="Flujo del inversionista acumulado (con préstamo)", mode="lines+markers",
                line=dict(color=HIELO, width=3, dash="dash"))
fig.add_hline(y=0, line_color="gray")
st.plotly_chart(lay(fig, 360, yaxis_title="S/"), width="stretch")

tabs = st.tabs(["Ventas y producción", "Costos y resultados", "Flujo de caja", "Préstamo", "Sensibilidad", "Riesgos"])

# ---------------------------------------------------------------- ventas
with tabs[0]:
    st.subheader("Ingresos y producción proyectados")
    st.caption("Unidades = mercado × participación × factor de demanda. Producción = ventas + rechazo, redondeada a centenas.")
    tabla([
        ("Mercado total (botellas)", m["mkt"], f0),
        ("Participación", m["share"], lambda v: nf(v, 2) + " %"),
        ("Unidades vendidas", m["units"], f0),
        ("Precio promedio sin IGV (S/)", [m["price"]] * 5, lambda v: nf(v, 4)),
        ("Ventas netas (S/)", m["sales"], f0),
        ("IGV de las ventas (S/)", [v * 0.18 for v in m["sales"]], f0),
        ("Producción (botellas)", m["prod"], f0),
        ("Utilización de la capacidad", m["cap"], pc),
    ], YRS)
    fac = [1.175, 1.175, 1.175, .95, .92, .85, .85, .85, .92, .95, 1.01, 1.175]
    meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Set", "Oct", "Nov", "Dic"]
    a, b = st.columns(2)
    with a:
        st.markdown("**Ventas mensuales del año 1** · verano +17,5 %, invierno −15 %")
        cols = [HIELO if f > 1 else CAFE if f < .9 else "#B9B4F0" for f in fac]
        fig = go.Figure(go.Bar(x=meses, y=[m["units"][0] * f / 12 for f in fac], marker_color=cols,
                               text=[nf(m["units"][0] * f / 12) for f in fac], textposition="outside"))
        st.plotly_chart(lay(fig, 320, yaxis_title="Botellas"), width="stretch")
    with b:
        pico = [x * 1.175 for x in m["cap"]]
        st.markdown(f"**Uso de la capacidad** · {nf(S['capacity'])} botellas al año")
        fig = go.Figure()
        fig.add_bar(x=YRS, y=[x * 100 for x in m["cap"]], name="Promedio anual", marker_color=CAFE)
        fig.add_bar(x=YRS, y=[x * 100 for x in pico], name="Mes pico de verano", marker_color=HIELO)
        st.plotly_chart(lay(fig, 320, yaxis_title="%", barmode="group"), width="stretch")
    st.subheader("Recomendaciones")
    r = [f"**Demanda:** las ventas crecen de {nf(m['units'][0])} a {nf(m['units'][4])} botellas "
         f"({pc((m['units'][4] / m['units'][0]) ** .25 - 1)} anual). Casi todo el crecimiento viene de la participación "
         f"({nf(S['share0'], 2)} % → {nf(S['share4'], 2)} %); conviene sustentarla con la venta piloto y no solo con el Delphi documental."]
    if pico[4] > .9:
        r.append(f"**Capacidad:** en 2031 el mes pico usa {pc(pico[4])}. Programar un segundo turno en verano o un tanque adicional antes de 2031.")
    else:
        r.append(f"**Capacidad:** la planta usa como máximo {pc(pico[4])} en el pico de 2031, así que hay holgura para crecer sin invertir más. "
                 f"En 2027 queda {pc(1 - m['cap'][0])} de capacidad ociosa: se puede producir por días alternos.")
    r.append(f"**Precio:** la empresa recibe S/ {nf(m['price'], 2)} de los S/ {nf(S['pvp'], 2)} que paga el cliente. Cada punto que pase "
             f"del canal minorista a la venta directa sube el precio promedio en S/ {nf((m['p_sin'] - m['p_canal']) / 100, 3)}.")
    recs(r)

# ---------------------------------------------------------------- costos
with tabs[1]:
    st.subheader("Estado de costos de producción (S/)")
    tabla([
        ("Materiales directos", m["md"], f0), ("Mano de obra directa", [S["mod"]] * 5, f0),
        ("Costo primo", [v + S["mod"] for v in m["md"]], f0), ("Mano de obra indirecta", [S["moi"]] * 5, f0),
        ("Materiales indirectos", m["mi"], f0), ("Energía eléctrica", m["en"], f0),
        ("Alquiler de planta", [S["rent"]] * 5, f0), ("Depreciación de maquinaria", [m["dep_m"]] * 5, f0),
        ("Otros CIF", [S["otrosCif"]] * 5, f0), ("Total CIF", m["cif"], f0),
        ("Costo de producción", m["cprod"], f0), ("Costo unitario (S/ por botella)", m["cu"], f2),
    ], YRS)
    st.subheader("Estado de resultados (S/)")
    tabla([
        ("Ventas netas", m["sales"], f0), ("(−) Costo de ventas", neg(m["cprod"]), f0),
        ("Utilidad bruta", m["ub"], f0), ("(−) Gastos adm. y de ventas", [-S["gav"]] * 5, f0),
        ("(−) Distribución refrigerada", neg(m["dist"]), f0),
        ("(−) Dep. adecuación y amort. intangibles", [-m["dep_o"]] * 5, f0),
        ("Utilidad operativa (EBIT)", m["ebit"], f0), ("(−) Impuesto a la renta", neg(m["ir"]), f0),
        ("Utilidad neta", m["ni"], f0), ("Margen neto", [m["ni"][i] / m["sales"][i] for i in range(5)], pc),
    ], YRS)
    a, b = st.columns(2)
    with a:
        st.markdown("**Costo unitario frente al precio** · la brecha es el margen bruto por botella")
        fig = go.Figure(go.Bar(x=YRS, y=m["cu"], marker_color=CAFE, name="Costo unitario",
                               text=[nf(v, 2) for v in m["cu"]], textposition="outside"))
        fig.add_hline(y=m["price"], line_color=HIELO, line_width=3,
                      annotation_text=f"Precio S/ {nf(m['price'], 2)}", annotation_position="top right")
        st.plotly_chart(lay(fig, 320, yaxis_title="S/ por botella"), width="stretch")
    with b:
        pe = m["pe"]
        st.markdown(f"**Punto de equilibrio:** {nf(pe)} botellas al año · costo variable S/ {nf(m['cvu'], 2)} "
                    f"por botella · costos fijos {sol(m['CF'])}")
        fig = go.Figure()
        fig.add_bar(x=YRS, y=[min(u, pe) for u in m["units"]], name="Ventas hasta el equilibrio", marker_color=CAFE)
        fig.add_bar(x=YRS, y=[max(0, u - pe) for u in m["units"]], name="Ventas que generan utilidad", marker_color=VERDE)
        st.plotly_chart(lay(fig, 320, yaxis_title="Botellas", barmode="stack"), width="stretch")
    st.subheader("Recomendaciones")
    fixed_share = (S["rent"] + S["mod"] + S["moi"]) / m["cprod"][0]
    r = [f"**Costo unitario:** baja de S/ {nf(m['cu'][0], 2)} a S/ {nf(m['cu'][4], 2)} porque el alquiler y la planilla "
         f"({pc(fixed_share, 0)} del costo de 2027) se reparten entre más botellas.",
         f"**Café:** el café tostado es {pc(FIJOS['cafeKg'] * S['cafe'] / m['md_u'], 0)} de los materiales por botella. Cada S/ 1 más por kg "
         f"sube el costo en S/ {nf(FIJOS['cafeKg'], 3)} por botella; conviene cerrar contratos anuales con cooperativas."]
    if m["units"][0] < pe:
        r.append(f"**Equilibrio:** en 2027 las ventas no llegan al punto de equilibrio ({nf(pe)} botellas).")
    else:
        r.append(f"**Equilibrio:** desde 2027 se vende por encima del equilibrio ({nf(pe)} botellas). El margen de seguridad "
                 f"del primer año es {pc(1 - pe / m['units'][0], 0)}.")
    recs(r)

# ---------------------------------------------------------------- flujo
with tabs[2]:
    st.subheader("Flujo de caja económico (S/)")
    st.caption("Financiado solo por los socios. El IGV de la inversión se recupera en el año 1; el capital de trabajo, "
               "el valor residual y la garantía, en el año 5.")
    e = [None] * 5
    tabla([
        ("Utilidad operativa después de impuestos", [None] + m["ni"], f0),
        ("(+) Depreciación y amortización", [None] + [m["da"]] * 5, f0),
        ("(−) Inversión en activos y garantía", [-m["fixed_inv"]] + e, f0),
        ("(−) IGV de la inversión", [-m["igv_inv"]] + e, f0),
        ("(+) Recuperación del IGV", [None, m["igv_inv"], None, None, None, None], f0),
        ("(−/+) Capital de trabajo", [-m["kt"][0]] + [-m["kt_inv"][i] for i in range(1, 5)] + [m["kt"][4]], f0),
        ("(+) Valor residual de activos", e + [m["vr"]], f0),
        ("(+) Recuperación de la garantía", e + [S["gar"]], f0),
        ("Flujo de caja económico (FCE)", m["fce"], f0),
        ("FCE acumulado", I["acc"], f0),
    ], Y6)
    a, b = st.columns(2)
    with a:
        st.markdown("**Indicadores de rentabilidad**")
        ok = lambda x: "✅" if x else "❌"
        st.dataframe(pd.DataFrame([
            ["VANE", sol(I["van"]), "VAN > 0", ok(I["van"] > 0)],
            ["TIRE", pc(I["tir"]), "TIR > COK", ok(I["tir"] > S["cok"] / 100)],
            ["PRI", anios(I["pri"]), "< 5 años", ok(I["pri"] <= 5)],
            ["PRI descontado", anios(I["prid"]), "< 5 años", ok(I["prid"] <= 5)],
            ["ROI", pc(I["roi"]), "> 0", ok(I["roi"] > 0)],
            ["B/C", nf(I["bc"], 2), "> 1", ok(I["bc"] > 1)],
        ], columns=["Indicador", "Resultado", "Criterio", "Cumple"]), hide_index=True, width="stretch")
        with st.expander("Fórmulas"):
            st.markdown("VAN = −I₀ + Σ FCₜ/(1+COK)ᵗ · TIR: tasa con VAN = 0 · PRI = año anterior + saldo por recuperar / "
                        "flujo del año siguiente · B/C = Σ FCₜ/(1+COK)ᵗ ÷ I₀ · ROI = Σ utilidad neta / inversión")
    with b:
        fig = go.Figure(go.Bar(x=Y6, y=m["fce"], marker_color=[ROJO if v < 0 else VERDE for v in m["fce"]],
                               text=[nf(v) for v in m["fce"]], textposition="outside"))
        st.plotly_chart(lay(fig, 330, yaxis_title="S/", title="Flujo económico por año"), width="stretch")
    st.markdown("**Cuadre con el informe** (tablas 7.2.4, 7.2.5 y 7.2.9, escenario base, sin compensar pérdidas)")
    B = modelo(dict(BASE))
    cu = [("FCE año 1", B["fce"][1], 198433, 0), ("FCE año 5", B["fce"][5], 1297473, 0), ("Inversión total", B["I0"], 564644, 0),
          ("VANE", B["ind"]["van"], 850104, 0), ("TIRE (%)", B["ind"]["tir"] * 100, 62.0, 2), ("B/C", B["ind"]["bc"], 2.51, 2),
          ("VANF", B["ind_f"]["van"], 895801, 0), ("TIRF (%)", B["ind_f"]["tir"] * 100, 78.7, 2), ("Cobertura mínima", B["cover"], 2.91, 2)]
    st.dataframe(pd.DataFrame([[n, nf(d, k), nf(v, k), nf(0 if abs(v - d) < 10 ** -k / 2 else v - d, k)] for n, v, d, k in cu],
                              columns=["Concepto", "Informe", "Modelo", "Diferencia"]), hide_index=True, width="stretch")
    st.subheader("Recomendaciones")
    term = (m["vr"] + S["gar"] + m["kt"][4]) / (1 + S["cok"] / 100) ** 5
    r = []
    if I["van"] > 0:
        r.append(f"**El proyecto es viable sin deuda:** después de pagar a los socios el {nf(S['cok'], 1)} % que exigen, quedan "
                 f"{sol(I['van'])} de valor adicional, y cada sol invertido vuelve como S/ {nf(I['bc'], 2)} en valor presente.")
    else:
        r.append(f"**No viable:** el VANE es {sol(I['van'])}. Revisa los límites de viabilidad en la pestaña Sensibilidad.")
    r.append(f"**Peso del año 5:** el valor residual, la garantía y el capital de trabajo que se recuperan en 2031 aportan "
             f"{sol(term)} al VANE ({pc(term / (I['van'] + m['I0']), 0)} del valor presente de los flujos). Conviene mencionarlo al exponer.")
    r.append(f"**Liquidez inicial:** la inversión de {sol(m['I0'])} incluye {sol(m['igv_inv'])} de IGV que se recupera recién en 2027.")
    recs(r)

# ---------------------------------------------------------------- préstamo
with tabs[3]:
    L = m["L"]
    a, b = st.columns(2)
    with a:
        st.subheader("Resumen anual del préstamo (S/)")
        if S["loanP"] > 0:
            st.caption(f"{sol(S['loanP'])} a {nf(S['loanN'])} meses, {nf(S['loanGrace'])} de gracia, TEA {nf(S['loanTea'], 2)} % "
                       f"(TEM {nf(L['tem'] * 100, 4)} %). Cuota fija S/ {nf(L['pay'], 2)}. TCEA estimada con gastos: {pc(L['tcea'], 2)}.")
        tabla([("Intereses", L["int"], f0), ("Amortización", L["am"], f0), ("Servicio de deuda (cuotas)", L["cuota"], f0),
               ("Saldo al cierre", L["bal"], f0), ("Escudo fiscal", m["shield"], f0),
               ("Utilidad neta con préstamo", m["ni_l"], f0)], YRS)
    with b:
        st.subheader("Con préstamo frente a sin préstamo")
        comp = pd.DataFrame([["VAN", sol(I["van"]), sol(IF["van"])], ["TIR", pc(I["tir"]), pc(IF["tir"])],
                             ["Aporte de los socios", sol(m["I0"]), sol(-m["fcf"][0])],
                             ["Recuperación", anios(I["pri"]), anios(IF["pri"])], ["ROI", pc(I["roi"]), pc(IF["roi"])]],
                            columns=["Indicador", "Sin préstamo", "Con préstamo"])
        st.dataframe(comp, hide_index=True, width="stretch")
        fig = go.Figure(go.Bar(x=["Sin préstamo", "Con préstamo"], y=[I["van"], IF["van"]], marker_color=[CAFE, HIELO],
                               text=[sol(I["van"]), sol(IF["van"])], textposition="outside"))
        st.plotly_chart(lay(fig, 240, yaxis_title="VAN (S/)"), width="stretch")
        st.markdown(f"Cobertura mínima de la deuda: **{nf(m['cover'], 2) + ' veces' if math.isfinite(m['cover']) else 'sin deuda'}** (meta > 1,25)")
    st.subheader("Flujo de financiamiento y flujo del inversionista (S/)")
    tabla([("Flujo de caja económico (FCE)", m["fce"], f0),
           ("(+) Desembolso del préstamo", [S["loanP"]] + e, f0),
           ("(−) Gastos iniciales del crédito", [-S["loanFees"] if S["loanP"] > 0 else 0] + e, f0),
           ("(−) Amortización", [None] + neg(L["am"]), f0), ("(−) Intereses", [None] + neg(L["int"]), f0),
           ("(+) Escudo fiscal", [None] + m["shield"], f0), ("Flujo de financiamiento neto", m["ffn"], f0),
           ("Flujo del inversionista (FCF)", m["fcf"], f0), ("FCF acumulado", IF["acc"], f0)], Y6)
    st.subheader("Recomendaciones")
    kd = S["loanTea"] / 100 * (1 - S["t2"] / 100)
    if S["loanP"] > 0:
        r = [(f"**El préstamo conviene a los socios:** el VAN sube {sol(IF['van'] - I['van'])} y la TIR pasa de {pc(I['tir'])} a "
              f"{pc(IF['tir'])}, porque el proyecto rinde más que el costo de la deuda después de impuestos ({pc(kd)}).")
             if IF["van"] > I["van"] else
             f"**El préstamo no conviene:** baja el VAN en {sol(I['van'] - IF['van'])}.",
             (f"**Capacidad de pago:** en el peor año la caja cubre la cuota {nf(m['cover'], 2)} veces, por encima del 1,25 que suelen pedir los bancos."
              if m["cover"] >= 1.25 else
              f"**Capacidad de pago:** la cobertura mínima es {nf(m['cover'], 2)} veces, bajo el 1,25 que suelen pedir los bancos."),
             "**Antigüedad:** Scotiabank pide un año de operación; lo realista es empezar con aporte propio y pedir el crédito "
             "o un leasing a los 6–12 meses, como dice el informe."]
    else:
        r = ["Escribe un monto de préstamo en la barra lateral para evaluar el financiamiento."]
    recs(r)

# ---------------------------------------------------------------- sensibilidad
with tabs[4]:
    st.subheader("Qué variable mueve más el VANE")
    pct = st.radio("Variación", [10, 20, 30], horizontal=True, format_func=lambda v: f"±{v} %")
    vars_ = [("Demanda", "demFactor"), ("Precio al público", "pvp"), ("Precio del café", "cafe"),
             ("Margen del canal", "mCanal"), ("Gastos adm. y de ventas", "gav"), ("Alquiler de planta", "rent"),
             ("Inversión en maquinaria", "maq"), ("COK", "cok")]
    res = []
    for n, k in vars_:
        lo = run(**{k: S[k] * (1 - pct / 100)})["ind"]["van"] - I["van"]
        hi = run(**{k: S[k] * (1 + pct / 100)})["ind"]["van"] - I["van"]
        res.append((n, min(lo, hi), max(lo, hi)))
    res.sort(key=lambda x: x[2] - x[1])
    fig = go.Figure()
    fig.add_bar(y=[x[0] for x in res], x=[x[1] for x in res], orientation="h", name="Empeora", marker_color=ROJO,
                text=[nf(x[1]) for x in res], textposition="auto")
    fig.add_bar(y=[x[0] for x in res], x=[x[2] for x in res], orientation="h", name="Mejora", marker_color=VERDE,
                text=[nf(x[2]) for x in res], textposition="auto")
    lay(fig, 380, barmode="relative", xaxis_title=f"Cambio del VANE (S/) · VANE del escenario {sol(I['van'])}")
    fig.update_xaxes(type="linear", separatethousands=True)
    fig.update_yaxes(type="category")
    st.plotly_chart(fig, width="stretch")

    def resolver(k, a, b):
        f = lambda v: run(**{k: v})["ind"]["van"]
        fa, fb = f(a), f(b)
        if fa * fb > 0:
            return float("nan")
        for _ in range(60):
            c_ = (a + b) / 2
            fc = f(c_)
            if fa * fc <= 0:
                b, fb = c_, fc
            else:
                a, fa = c_, fc
        return (a + b) / 2

    a, b = st.columns(2)
    with a:
        st.markdown("**Límites de viabilidad** · valor con el que el VANE llega a cero")
        lim = [("Demanda (% de lo proyectado)", "demFactor", 1, 300, lambda v: nf(v, 1) + " %"),
               ("Precio al público con IGV", "pvp", 5, 40, lambda v: "S/ " + nf(v, 2)),
               ("Precio del café (S/ por kg)", "cafe", 0, 1000, lambda v: "S/ " + nf(v, 2)),
               ("Margen del canal", "mCanal", 0, 95, lambda v: nf(v, 1) + " %"),
               ("Gastos adm. y de ventas", "gav", 0, 5e6, sol), ("COK", "cok", 0, 500, lambda v: nf(v, 1) + " %")]
        filas = []
        for n, k, lo_, hi_, fm in lim:
            v = resolver(k, lo_, hi_)
            h = (v - S[k]) / S[k] if math.isfinite(v) and S[k] else float("nan")
            filas.append([n, fm(S[k]), fm(v) if math.isfinite(v) else "fuera de rango",
                          ("+" if h > 0 else "") + pc(h, 0) if math.isfinite(h) else "—"])
        st.dataframe(pd.DataFrame(filas, columns=["Variable", "Actual", "VANE = 0", "Holgura"]), hide_index=True,
                     width="stretch")
    with b:
        st.markdown("**Escenarios del informe** · recalculados y comparados con la Tabla 7.3.4")
        filas = []
        for n, (o, doc) in SCEN.items():
            x = modelo({**BASE, **o})
            filas.append([n, sol(x["ind"]["van"]), sol(doc[0]), "⚠️" if abs(x["ind"]["van"] - doc[0]) > 1000 else "✅",
                          sol(x["ind_f"]["van"]), nf(x["cover"], 2)])
        st.dataframe(pd.DataFrame(filas, columns=["Escenario", "VANE modelo", "VANE informe", "Cuadra", "VANF", "Cobertura"]),
                     hide_index=True, width="stretch")
    st.subheader("Recomendaciones")
    dem = resolver("demFactor", 1, 300)
    extra = modelo({**BASE, "demFactor": 50.0}, True)["ind"]["van"] - modelo({**BASE, "demFactor": 50.0})["ind"]["van"]
    recs([f"**La demanda es la variable crítica:** el VANE llega a cero si se vende {nf(dem, 0)} % de lo proyectado "
          f"(las ventas pueden caer {pc(1 - dem / S['demFactor'], 0)}). Por eso R01 es el riesgo alto del informe; la venta piloto debería medir justo esto.",
          "**Revisar en el Excel:** el pesimista y el optimista recalculados no coinciden del todo con la Tabla 7.3.4 (⚠️). "
          "Lo más probable es que el Excel cambie más variables de las que describe el texto; conviene escribir exactamente qué cambia en cada escenario.",
          f"**Pérdidas tributarias:** en el pesimista hay pérdidas en 2027–2028. Por las cifras de la Tabla 7.3.4, el Excel no parece "
          f"compensarlas, y la Ley del IR (art. 50) sí lo permite. Activa la casilla de la barra lateral para ver el efecto ({sol(extra)} más de VANE)."])

# ---------------------------------------------------------------- riesgos
RIESGOS = [
    ("R01", "Demanda menor a la proyectada", "Comercial", 4, 5, "Venta piloto antes de invertir; lanzamiento por etapas; producir por días alternos", "Ventas mensuales vs. proyección (alerta si < 85 % dos meses seguidos)"),
    ("R02", "Guerra de precios o rechazo del precio de S/ 14.90", "Comercial", 3, 4, "Diferenciación por café de origen y L-teanina; packs y suscripciones", "Precio promedio realizado (alerta si < S/ 9.00)"),
    ("R03", "Canales exigen más margen o más días de crédito", "Comercial", 3, 3, "Contratos con bodegas y cafeterías; descuentos por pronto pago; más venta directa", "Días de cobranza (alerta si > 30)"),
    ("R04", "Alza del precio del café tostado", "Financiero", 4, 3, "Contratos anuales con cooperativas; dos proveedores homologados", "Precio por kg (alerta si > S/ 55)"),
    ("R05", "Falla del pasteurizador o del control de temperatura", "Técnico", 2, 5, "Mantenimiento preventivo; registrador de temperatura; repuestos críticos", "Paradas no programadas (meta 0)"),
    ("R06", "Contaminación o vida útil menor", "Técnico / sanitario", 2, 5, "Plan HACCP validado; análisis INACAL; cadena de frío 2–4 °C", "% de rechazo (alerta si > 2 %)"),
    ("R07", "Rotación o ausencia de operarios", "Operativo", 3, 2, "Capacitación cruzada; manual de procedimientos", "Rotación anual (alerta si > 30 %)"),
    ("R08", "Ruptura de la cadena de frío", "Logístico", 3, 4, "Proveedor con registro de temperatura; penalidades", "Reclamos por producto caliente"),
    ("R09", "Retraso en la entrega de equipos", "Logístico", 3, 3, "Órdenes de compra con fecha y penalidad; proveedores nacionales", "Avance del cronograma"),
    ("R10", "Rechazo del crédito por falta de antigüedad", "Financiero", 5, 4, "Empezar con aporte propio; crédito o leasing a los 6–12 meses", "Estado de la solicitud"),
    ("R11", "TEA real mayor que 19.2 %", "Financiero", 4, 2, "Cotizar en 3 entidades y comparar TCEA", "TCEA ofrecida (alerta si > 30 %)"),
    ("R12", "Retraso en registro sanitario o licencia", "Legal", 3, 4, "Confirmar zonificación antes de firmar; DIGESA en paralelo", "Trámites aprobados vs. cronograma"),
    ("R13", "Cambios tributarios o laborales", "Legal", 3, 2, "Sueldo de operarios ya en S/ 1,300; revisión anual", "Normas publicadas en El Peruano"),
    ("R14", "Fenómeno El Niño 2026-2027", "Ambiental", 3, 3, "Inventario de seguridad de café; proveedores de varias regiones", "Alertas del ENFEN"),
    ("R15", "Manejo de residuos (borra, envases PLA)", "Ambiental", 2, 2, "Convenio de compostaje de la borra", "kg de borra valorizada al mes"),
]
with tabs[5]:
    st.subheader("Clasificación de riesgos")
    st.caption("Probabilidad e impacto de 1 a 5 (Tabla 7.3.2). Nivel = P × I: alto ≥ 15, medio 8–14, bajo ≤ 7. "
               "Puedes editar las columnas P e I.")
    base_df = pd.DataFrame(RIESGOS, columns=["ID", "Riesgo", "Tipo", "P", "I", "Mitigación", "Indicador"])
    ed = st.data_editor(base_df, hide_index=True, width="stretch", key="riesgos",
                        disabled=["ID", "Riesgo", "Tipo", "Mitigación", "Indicador"],
                        column_config={"P": st.column_config.NumberColumn("P", min_value=1, max_value=5, step=1),
                                       "I": st.column_config.NumberColumn("I", min_value=1, max_value=5, step=1)})
    ed = ed.copy()
    ed["Nivel"] = ed["P"] * ed["I"]
    ed["Clase"] = ed["Nivel"].apply(lambda s: "Alto" if s >= 15 else "Medio" if s >= 8 else "Bajo")
    a, b = st.columns([3, 2])
    with a:
        st.markdown("**Matriz de riesgo**")
        z, txt = [], []
        for p in range(1, 6):
            z.append([p * i for i in range(1, 6)])
            txt.append([", ".join(ed[(ed["P"] == p) & (ed["I"] == i)]["ID"]) for i in range(1, 6)])
        fig = go.Figure(go.Heatmap(z=z, x=[1, 2, 3, 4, 5], y=[1, 2, 3, 4, 5], text=txt, texttemplate="%{text}",
                                   colorscale=[[0, "#cfe8d8"], [0.28, "#cfe8d8"], [0.29, "#f3dfb8"], [0.56, "#f3dfb8"],
                                               [0.57, "#f2c2bd"], [1, "#f2c2bd"]], zmin=1, zmax=25, showscale=False,
                                   hovertemplate="P %{y} · I %{x} · nivel %{z}<br>%{text}<extra></extra>"))
        st.plotly_chart(lay(fig, 380, xaxis_title="Impacto", yaxis_title="Probabilidad"), width="stretch")
    with b:
        st.markdown("**Ordenados por nivel**")
        st.dataframe(ed.sort_values("Nivel", ascending=False)[["ID", "Riesgo", "Nivel", "Clase"]], hide_index=True,
                     width="stretch", height=380)
    st.subheader("Recomendaciones")
    altos = ed[ed["Nivel"] >= 15]
    medios = ed[(ed["Nivel"] >= 8) & (ed["Nivel"] < 15)]
    r = [f"**{len(altos)} riesgos altos**: " + ("; ".join(f"{x.ID} ({x.Riesgo.lower()})" for x in altos.itertuples())
                                                if len(altos) else "ninguno") + ". Necesitan responsable y fecha de revisión antes de invertir.",
         f"**{len(medios)} riesgos medios:** se controlan con los indicadores de seguimiento de la tabla; revisarlos cada mes."]
    if "R01" in set(altos["ID"]):
        r.append(f"**R01 y las finanzas:** con la mitad de la demanda el VANE sería {sol(run(demFactor=S['demFactor'] / 2)['ind']['van'])}. "
                 "Por eso la mitigación de R01 (venta piloto) va primero.")
    r.append("**R10 ya está resuelto en el plan:** el caso base no usa préstamo, así que el rechazo del crédito no afecta la viabilidad.")
    recs(r)

st.caption("Cifras del informe T2 del Grupo 5 (versión 24). Los cambios que hagas aquí no modifican el documento.")
