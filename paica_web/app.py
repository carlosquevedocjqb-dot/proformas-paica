from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


# ---------------------------------------------------------------
# DATOS GENERALES (aquí se cambian los valores fijos)
# ---------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "logo.png"
ESTILOS = ["Blonde Ale", "Amber Ale", "Stout"]
ABV = 0.06  # grado alcohólico de la cerveza (6 %)
ZONA_ECUADOR = ZoneInfo("America/Guayaquil")
SERVICIOS_EVENTO = ["Enfriamiento", "Barra", "Vasos", "Servicio", "Dispensación"]

# Tarifa específica del ICE para cerveza artesanal ($ por litro de alcohol puro).
# Cada diciembre el SRI publica la tarifa del año siguiente: solo hay que
# agregar una línea nueva aquí con el año y el valor.
TARIFAS_ICE = {
    2026: 1.56,
    2027: 1.59,  # Resolución SRI NAC-DGERCGC26-00000043
}

# Presentaciones: (nombre, litros por unidad, unidad)
PRESENTACIONES = [
    ("Botella 300 ml", 0.30, "bot."),
    ("Botella 500 ml", 0.50, "bot."),
    ("Barril", 1.00, "L"),
]

# Tipos de descuento por producto
SIN_DESCUENTO = "Sin descuento"
DESC_UNIDADES = "Unidades gratis"  # botellas gratis o litros gratis
DESC_PORCENTAJE = "Porcentaje (%)"
TIPOS_DESCUENTO = [SIN_DESCUENTO, DESC_UNIDADES, DESC_PORCENTAJE]


def ahora_ecuador() -> datetime:
    return datetime.now(ZONA_ECUADOR)


def tarifa_ice_vigente() -> float:
    """Devuelve la tarifa del ICE del año actual (o la última conocida)."""
    anio = ahora_ecuador().year
    anios_conocidos = [a for a in TARIFAS_ICE if a <= anio]
    if anios_conocidos:
        return TARIFAS_ICE[max(anios_conocidos)]
    return TARIFAS_ICE[min(TARIFAS_ICE)]


def numero_proforma() -> str:
    """Número único apto para varios celulares y servidores web."""
    ahora = ahora_ecuador()
    return f"PAICA-{ahora.year}-{ahora.strftime('%m%d%H%M%S')}"


def dinero(valor: float) -> str:
    return f"${valor:,.2f}"


def numero_bonito(valor: float) -> str:
    """Muestra 36 en vez de 36.00, y 10.5 si tiene decimales."""
    if float(valor).is_integer():
        return str(int(valor))
    return f"{valor:.2f}"


# ---------------------------------------------------------------
# CÁLCULO DE LA PROFORMA
# ---------------------------------------------------------------
def calcular_proforma(
    precios,
    cantidades,
    tipos_descuento,
    valores_descuento,
    incluir_ice,
    incluir_iva,
    descuento_general,
    transporte,
):
    tarifa_ice = tarifa_ice_vigente() if incluir_ice else 0.0

    filas = []
    subtotal_productos = 0.0
    total_descuento_lineas = 0.0
    total_ice = 0.0
    totales_cantidad = [0.0, 0.0, 0.0]  # 300 ml, 500 ml, litros de barril
    litros_totales = 0.0

    for p, (nombre, litros_unidad, unidad) in enumerate(PRESENTACIONES):
        precio = float(precios[p])

        for e, estilo in enumerate(ESTILOS):
            cantidad = float(cantidades[p][e])
            if cantidad <= 0:
                continue

            # Precio sin descuento
            bruto = cantidad * precio

            # Descuento de esta línea
            tipo = tipos_descuento[p][e]
            valor = float(valores_descuento[p][e])
            if tipo == DESC_UNIDADES and valor > 0:
                gratis = min(valor, cantidad)  # no puede regalar más de lo vendido
                descuento_fila = gratis * precio
                texto_descuento = (
                    f"-{numero_bonito(gratis)} {unidad} (-{dinero(descuento_fila)})"
                )
            elif tipo == DESC_PORCENTAJE and valor > 0:
                porcentaje = min(valor, 100)
                descuento_fila = bruto * porcentaje / 100
                texto_descuento = (
                    f"-{numero_bonito(porcentaje)}% (-{dinero(descuento_fila)})"
                )
            else:
                descuento_fila = 0.0
                texto_descuento = "-"

            # ICE = litros de cerveza x grado alcohólico x tarifa
            litros_cerveza = cantidad * litros_unidad
            ice_fila = litros_cerveza * ABV * tarifa_ice

            subtotal_fila = bruto - descuento_fila + ice_fila

            subtotal_productos += bruto
            total_descuento_lineas += descuento_fila
            total_ice += ice_fila
            totales_cantidad[p] += cantidad
            litros_totales += litros_cerveza

            if unidad == "L":
                texto_cantidad = f"{litros_cerveza:.2f} L"
                texto_precio = f"{dinero(precio)}/L"
            else:
                texto_cantidad = numero_bonito(cantidad)
                texto_precio = dinero(precio)

            filas.append(
                [
                    f"{nombre} - {estilo}",
                    texto_cantidad,
                    texto_precio,
                    texto_descuento,
                    dinero(ice_fila),
                    dinero(subtotal_fila),
                ]
            )

    subtotal_neto = subtotal_productos - total_descuento_lineas + total_ice
    descuento_general_valor = subtotal_neto * (float(descuento_general) / 100)
    base_imponible = subtotal_neto - descuento_general_valor
    iva = base_imponible * 0.15 if incluir_iva else 0.0
    total = base_imponible + iva + float(transporte)

    return {
        "filas": filas,
        "subtotal_productos": subtotal_productos,
        "descuento_lineas": total_descuento_lineas,
        "total_ice": total_ice,
        "tarifa_ice": tarifa_ice,
        "subtotal_neto": subtotal_neto,
        "descuento_general_pct": float(descuento_general),
        "descuento_general": descuento_general_valor,
        "base_imponible": base_imponible,
        "iva": iva,
        "transporte": float(transporte),
        "total": total,
        "botellas_300": totales_cantidad[0],
        "botellas_500": totales_cantidad[1],
        "litros_barril": totales_cantidad[2],
        "litros_totales": litros_totales,
    }


# ---------------------------------------------------------------
# PDF
# ---------------------------------------------------------------
def crear_pdf(
    numero,
    cliente,
    ruc,
    celular,
    correo,
    ciudad,
    calculo,
    generado_por="",
    servicios=None,
    observaciones="",
) -> bytes:
    ahora = ahora_ecuador()
    fecha = ahora.strftime("%d/%m/%Y")
    hora = ahora.strftime("%H:%M")
    valida = (ahora + timedelta(days=3)).strftime("%d/%m/%Y")

    memoria = BytesIO()
    documento = SimpleDocTemplate(
        memoria,
        pagesize=LETTER,
        leftMargin=32,
        rightMargin=32,
        topMargin=28,
        bottomMargin=28,
    )
    estilos = getSampleStyleSheet()
    estilo_izquierda = ParagraphStyle(
        "Izquierda", parent=estilos["Normal"], alignment=0, fontSize=9, leading=12
    )
    estilo_titulo = ParagraphStyle(
        "Titulo",
        parent=estilos["Normal"],
        fontSize=15,
        leading=19,
        fontName="Helvetica-Bold",
        spaceAfter=4,
    )
    elementos = []

    # Encabezado: logo a la izquierda y datos de la cervecería a la derecha
    datos_empresa = [
        Paragraph("CERVECERÍA ARTESANAL PAICA", estilo_titulo),
        Paragraph("Guano - Ecuador", estilo_izquierda),
        Paragraph("Email: paicabeer2022@gmail.com", estilo_izquierda),
    ]
    if LOGO_PATH.exists():
        logo = Image(str(LOGO_PATH))
        ancho_logo = 1.45 * inch
        logo.drawHeight = ancho_logo * logo.imageHeight / logo.imageWidth
        logo.drawWidth = ancho_logo
        encabezado = Table(
            [[logo, datos_empresa]], colWidths=[1.65 * inch, 5.8 * inch]
        )
    else:
        encabezado = Table([[datos_empresa]], colWidths=[7.45 * inch])
    encabezado.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
            ]
        )
    )
    elementos.extend([encabezado, Spacer(1, 10)])

    cabecera = Table(
        [
            [f"PROFORMA N.° {numero}  |  Fecha: {fecha}  |  Hora: {hora}"],
            [
                f"Vigencia: 3 días (hasta {valida})  |  "
                "Pago: Transferencia  |  Entrega: 24 a 48 horas"
            ],
            [f"Elaborado por: {generado_por or '-'}"],
        ],
        colWidths=[7.45 * inch],
    )
    cabecera.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1, colors.black),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elementos.extend([cabecera, Spacer(1, 12)])

    datos_cliente = [
        ["Cliente:", cliente],
        ["RUC/Cédula:", ruc or "-"],
        ["Celular:", celular or "-"],
        ["Correo:", correo or "-"],
        ["Ciudad:", ciudad or "-"],
    ]
    tabla_cliente = Table(datos_cliente, colWidths=[0.95 * inch, 6.5 * inch])
    tabla_cliente.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    elementos.extend([tabla_cliente, Spacer(1, 12)])

    datos_productos = [
        ["Producto", "Cantidad", "P. Unit", "Descuento", "ICE", "Subtotal"]
    ] + calculo["filas"]
    tabla_productos = Table(
        datos_productos,
        repeatRows=1,
        colWidths=[
            1.85 * inch,
            0.75 * inch,
            0.8 * inch,
            1.75 * inch,
            0.95 * inch,
            1.35 * inch,
        ],
    )
    tabla_productos.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.black),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elementos.extend([tabla_productos, Spacer(1, 6)])

    # Resumen de cantidades vendidas
    resumen = (
        f"Botellas 300 ml: {numero_bonito(calculo['botellas_300'])}   |   "
        f"Botellas 500 ml: {numero_bonito(calculo['botellas_500'])}   |   "
        f"Barriles: {calculo['litros_barril']:.2f} L   |   "
        f"Volumen total: {calculo['litros_totales']:.2f} L"
    )
    tabla_resumen = Table([[resumen]], colWidths=[7.45 * inch])
    tabla_resumen.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF4DB")),
                ("BOX", (0, 0), (-1, -1), 0.4, colors.grey),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elementos.extend([tabla_resumen, Spacer(1, 10)])

    totales = [
        ["Subtotal productos:", dinero(calculo["subtotal_productos"])],
        ["(-) Descuento en líneas:", f"-{dinero(calculo['descuento_lineas'])}"],
        ["(+) TOTAL ICE SUMADO:", dinero(calculo["total_ice"])],
        ["Subtotal NETO:", dinero(calculo["subtotal_neto"])],
        [
            f"(-) Descuento general ({calculo['descuento_general_pct']:.2f}%):",
            f"-{dinero(calculo['descuento_general'])}",
        ],
        ["BASE IMPONIBLE:", dinero(calculo["base_imponible"])],
        ["IVA (15%):", dinero(calculo["iva"])],
        ["Transporte:", dinero(calculo["transporte"])],
        ["TOTAL A PAGAR:", dinero(calculo["total"])],
    ]
    tabla_totales = Table(totales, colWidths=[2.8 * inch, 1.25 * inch])
    tabla_totales.hAlign = "RIGHT"
    tabla_totales.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1, colors.black),
                ("GRID", (0, 0), (-1, -1), 0.2, colors.lightgrey),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, -1), (1, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, -1), (1, -1), colors.HexColor("#F2D27C")),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elementos.append(tabla_totales)

    servicios = servicios or []
    if servicios or observaciones:
        estilo_obs = ParagraphStyle(
            "Observaciones", parent=estilos["Normal"], fontSize=9, leading=13
        )
        contenido = []
        if servicios:
            contenido.append(
                Paragraph(
                    "El precio incluye el servicio completo para su evento:",
                    estilo_obs,
                )
            )
            for servicio in servicios:
                contenido.append(
                    Paragraph(
                        f'<font color="#E8A317">&bull;</font>&nbsp;&nbsp;{servicio}',
                        estilo_obs,
                    )
                )
        if observaciones:
            if contenido:
                contenido.append(Spacer(1, 4))
            texto = (
                observaciones.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\n", "<br/>")
            )
            contenido.append(Paragraph(texto, estilo_obs))

        tabla_obs = Table(
            [["OBSERVACIONES"], [contenido]], colWidths=[7.45 * inch]
        )
        tabla_obs.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.black),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("BOX", (0, 0), (-1, -1), 0.6, colors.grey),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elementos.extend([Spacer(1, 16), tabla_obs])

    documento.build(elementos)
    memoria.seek(0)
    return memoria.getvalue()


# ---------------------------------------------------------------
# PANTALLA DE LA APP
# ---------------------------------------------------------------
st.set_page_config(
    page_title="Proformas PAICA",
    page_icon="🍺",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container {max-width: 1050px; padding-top: 1rem; padding-bottom: 3rem;}
    h1, h2, h3 {color: #151515;}
    .paica-card {
        background: #fff8e7; border: 1px solid #e7c56b; border-radius: 12px;
        padding: 14px 18px; margin: 4px 0 18px;
    }
    div[data-testid="stNumberInput"] input, div[data-testid="stTextInput"] input {
        min-height: 44px;
    }
    div[data-testid="stFormSubmitButton"] button, div[data-testid="stDownloadButton"] button {
        min-height: 52px; font-weight: 700; width: 100%;
    }
    @media (max-width: 640px) {
        .block-container {padding-left: 0.8rem; padding-right: 0.8rem;}
        h1 {font-size: 1.7rem;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if LOGO_PATH.exists():
    st.image(str(LOGO_PATH), width=220)

st.title("Generador de proformas")
st.markdown(
    '<div class="paica-card">Complete los datos y descargue la proforma en PDF '
    "desde su celular o computadora.</div>",
    unsafe_allow_html=True,
)

# Explicación del ICE (siempre visible arriba del formulario)
tarifa_actual = tarifa_ice_vigente()
with st.expander(f"¿Cómo se calcula el ICE? (tarifa vigente: ${tarifa_actual:.2f})"):
    st.markdown(
        f"""
**ICE = Litros de cerveza × Grado alcohólico × Tarifa específica**

- **Litros de cerveza:** botellas × 0.30 L, botellas × 0.50 L o litros de barril.
- **Grado alcohólico:** {ABV * 100:.0f} % → se usa {ABV}
- **Tarifa específica (cerveza artesanal, {ahora_ecuador().year}):**
  ${tarifa_actual:.2f} por litro de alcohol puro (SRI).

**Ejemplos con la tarifa actual:**
- 1 botella de 300 ml: 0.30 × {ABV} × {tarifa_actual:.2f} = **${0.30 * ABV * tarifa_actual:.4f}**
- 1 botella de 500 ml: 0.50 × {ABV} × {tarifa_actual:.2f} = **${0.50 * ABV * tarifa_actual:.4f}**
- 1 litro de barril: 1 × {ABV} × {tarifa_actual:.2f} = **${ABV * tarifa_actual:.4f}**
- Barril de 36 L: 36 × {ABV} × {tarifa_actual:.2f} = **${36 * ABV * tarifa_actual:.2f}**

El ICE se calcula sobre todo el volumen entregado, incluidas las unidades gratis.
"""
    )

with st.form("formulario_proforma"):
    generado_por = st.text_input("Elaborado por *", placeholder="Su nombre")

    st.subheader("1. Datos del cliente")
    columna_1, columna_2 = st.columns(2)
    with columna_1:
        cliente = st.text_input("Nombre del cliente *")
        ruc = st.text_input("RUC/Cédula")
        celular = st.text_input("Celular")
    with columna_2:
        correo = st.text_input("Correo")
        ciudad = st.text_input("Ciudad de envío")
        transporte = st.number_input(
            "Transporte ($)", min_value=0.0, value=0.0, step=0.50, format="%.2f"
        )

    st.subheader("2. Productos y descuentos")
    st.caption(
        "Ingrese el precio, la cantidad de cada estilo y, si aplica, su descuento: "
        "unidades gratis (botellas o litros) o porcentaje."
    )

    precios = []
    cantidades = []
    tipos_descuento = []
    valores_descuento = []

    for p, (producto, litros_unidad, unidad) in enumerate(PRESENTACIONES):
        es_barril = unidad == "L"
        with st.expander(producto, expanded=p == 0):
            precio = st.number_input(
                "Precio por litro ($)" if es_barril else "Precio unitario ($)",
                min_value=0.0,
                value=0.0,
                step=0.05,
                format="%.2f",
                key=f"precio_{p}",
            )
            precios.append(precio)

            columnas = st.columns(3)
            fila_cantidades = []
            fila_tipos = []
            fila_valores = []
            for e, estilo in enumerate(ESTILOS):
                with columnas[e]:
                    st.markdown(f"**{estilo}**")
                    cantidad = st.number_input(
                        "Litros" if es_barril else "Botellas",
                        min_value=0.0,
                        value=0.0,
                        step=1.0,
                        format="%.2f" if es_barril else "%.0f",
                        key=f"cantidad_{p}_{e}",
                    )
                    tipo = st.selectbox(
                        "Descuento",
                        TIPOS_DESCUENTO,
                        format_func=lambda t, barril=es_barril: (
                            ("Litros gratis" if barril else "Botellas gratis")
                            if t == DESC_UNIDADES
                            else t
                        ),
                        key=f"tipo_desc_{p}_{e}",
                    )
                    valor = st.number_input(
                        "Valor del descuento",
                        min_value=0.0,
                        value=0.0,
                        step=1.0,
                        format="%.2f",
                        key=f"valor_desc_{p}_{e}",
                        help="Litros o botellas gratis, o el % de descuento.",
                    )
                    fila_cantidades.append(cantidad)
                    fila_tipos.append(tipo)
                    fila_valores.append(valor)
            cantidades.append(fila_cantidades)
            tipos_descuento.append(fila_tipos)
            valores_descuento.append(fila_valores)

    st.subheader("3. Descuento general e impuestos")
    col_opciones_1, col_opciones_2 = st.columns(2)
    with col_opciones_1:
        incluir_iva = st.checkbox("Incluir IVA (15%)", value=True)
        incluir_ice = st.checkbox("Sumar ICE al costo", value=True)
    with col_opciones_2:
        descuento_general = st.number_input(
            "Descuento general sobre toda la proforma (%)",
            min_value=0.0,
            max_value=100.0,
            value=0.0,
            step=0.5,
            format="%.2f",
        )

    st.subheader("4. Observaciones")
    st.caption("Marque lo que incluye el servicio para el evento.")
    columnas_servicios = st.columns(len(SERVICIOS_EVENTO))
    servicios = []
    for indice, servicio in enumerate(SERVICIOS_EVENTO):
        with columnas_servicios[indice]:
            if st.checkbox(servicio, key=f"servicio_{indice}"):
                servicios.append(servicio)
    observaciones = st.text_area(
        "Otras observaciones (opcional)",
        placeholder="Ej.: Servicio de 4 horas, incluye 200 vasos.",
    )

    generar = st.form_submit_button(
        "GENERAR PROFORMA PDF", type="primary", use_container_width=True
    )

if generar:
    if not generado_por.strip():
        st.error("Ingrese quién elabora la proforma.")
    elif not cliente.strip():
        st.error("Ingrese el nombre del cliente.")
    else:
        resultado = calcular_proforma(
            precios=precios,
            cantidades=cantidades,
            tipos_descuento=tipos_descuento,
            valores_descuento=valores_descuento,
            incluir_ice=incluir_ice,
            incluir_iva=incluir_iva,
            descuento_general=descuento_general,
            transporte=transporte,
        )

        if not resultado["filas"]:
            st.error("Ingrese al menos una cantidad de producto.")
        else:
            numero = numero_proforma()
            pdf = crear_pdf(
                numero=numero,
                cliente=cliente.strip(),
                ruc=ruc.strip(),
                celular=celular.strip(),
                correo=correo.strip(),
                ciudad=ciudad.strip(),
                calculo=resultado,
                generado_por=generado_por.strip(),
                servicios=servicios,
                observaciones=observaciones.strip(),
            )
            st.session_state["ultima_proforma"] = {
                "numero": numero,
                "pdf": pdf,
                "resultado": resultado,
            }

if "ultima_proforma" in st.session_state:
    proforma = st.session_state["ultima_proforma"]
    r = proforma["resultado"]
    st.success(f"Proforma {proforma['numero']} generada correctamente.")

    col_total, col_base, col_iva, col_ice = st.columns(4)
    col_total.metric("Total a pagar", dinero(r["total"]))
    col_base.metric("Base imponible", dinero(r["base_imponible"]))
    col_iva.metric("IVA", dinero(r["iva"]))
    col_ice.metric("ICE", dinero(r["total_ice"]))

    col_300, col_500, col_barril, col_litros = st.columns(4)
    col_300.metric("Botellas 300 ml", numero_bonito(r["botellas_300"]))
    col_500.metric("Botellas 500 ml", numero_bonito(r["botellas_500"]))
    col_barril.metric("Barriles (L)", f"{r['litros_barril']:.2f}")
    col_litros.metric("Volumen total (L)", f"{r['litros_totales']:.2f}")

    st.download_button(
        "DESCARGAR PROFORMA PDF",
        data=proforma["pdf"],
        file_name=f"Proforma_{proforma['numero']}.pdf",
        mime="application/pdf",
        type="primary",
        use_container_width=True,
    )
