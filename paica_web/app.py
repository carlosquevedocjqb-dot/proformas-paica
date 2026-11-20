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


BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "logo.png"
ESTILOS = ["Blonde Ale", "Amber Ale", "Stout"]
TARIFA_ICE = 1.56
ABV = 0.06
ZONA_ECUADOR = ZoneInfo("America/Guayaquil")
SERVICIOS_EVENTO = ["Enfriamiento", "Barra", "Vasos", "Servicio", "Dispensación"]


def ahora_ecuador() -> datetime:
    return datetime.now(ZONA_ECUADOR)


def numero_proforma() -> str:
    """Número único apto para varios celulares y servidores web."""
    ahora = ahora_ecuador()
    return f"PAICA-{ahora.year}-{ahora.strftime('%m%d%H%M%S')}"


def dinero(valor: float) -> str:
    return f"${valor:,.2f}"


def calcular_proforma(
    precios,
    cantidades,
    descuentos_300,
    descuentos_500,
    litros_cortesia,
    incluir_ice,
    incluir_iva,
    descuento_general,
    transporte,
):
    filas = []
    subtotal_productos = 0.0
    total_descuento_lineas = 0.0
    total_ice = 0.0

    for fila in range(2):
        nombre = "Botella 300ml" if fila == 0 else "Botella 500ml"
        volumen = 0.30 if fila == 0 else 0.50
        ice_unitario = volumen * ABV * TARIFA_ICE if incluir_ice else 0.0
        descuentos = descuentos_300 if fila == 0 else descuentos_500
        precio = float(precios[fila])

        for indice, estilo in enumerate(ESTILOS):
            cantidad = int(cantidades[fila][indice])
            descuento_unidades = int(descuentos[indice])
            if cantidad <= 0 and descuento_unidades == 0:
                continue

            bruto = cantidad * precio
            descuento_fila = descuento_unidades * precio
            ice_fila = cantidad * ice_unitario
            subtotal_fila = bruto - descuento_fila + ice_fila

            subtotal_productos += bruto
            total_descuento_lineas += descuento_fila
            total_ice += ice_fila

            filas.append(
                [
                    f"{nombre} - {estilo}",
                    str(cantidad),
                    dinero(precio),
                    f"-{descuento_unidades} u. (-{dinero(descuento_fila)})",
                    dinero(ice_fila),
                    dinero(subtotal_fila),
                ]
            )

    precio_litro = float(precios[2])
    ice_litro = ABV * TARIFA_ICE if incluir_ice else 0.0
    cortesia_disponible = float(litros_cortesia)

    for indice, estilo in enumerate(ESTILOS):
        litros = float(cantidades[2][indice])
        if litros <= 0:
            continue

        litros_gratis = min(cortesia_disponible, litros)
        cortesia_disponible -= litros_gratis
        bruto = litros * precio_litro
        descuento_fila = litros_gratis * precio_litro
        ice_fila = litros * ice_litro
        subtotal_fila = bruto - descuento_fila + ice_fila

        subtotal_productos += bruto
        total_descuento_lineas += descuento_fila
        total_ice += ice_fila

        filas.append(
            [
                f"Barril - {estilo}",
                f"{litros:.2f} L",
                f"{dinero(precio_litro)}/L",
                f"-{litros_gratis:.2f} L (-{dinero(descuento_fila)})",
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
        "subtotal_neto": subtotal_neto,
        "descuento_general_pct": float(descuento_general),
        "descuento_general": descuento_general_valor,
        "base_imponible": base_imponible,
        "iva": iva,
        "transporte": float(transporte),
        "total": total,
    }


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
        fontSize=14,
        fontName="Helvetica-Bold",
        spaceAfter=8,
    )
    elementos = []

    if LOGO_PATH.exists():
        logo = Image(str(LOGO_PATH))
        ancho_logo = 3.8 * inch
        logo.drawHeight = ancho_logo * logo.imageHeight / logo.imageWidth
        logo.drawWidth = ancho_logo
        logo.hAlign = "LEFT"
        elementos.append(logo)
        elementos.append(Spacer(1, 4))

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

    elementos.append(Paragraph("CERVECERÍA ARTESANAL PAICA", estilo_titulo))
    elementos.append(Paragraph("Guano - Ecuador", estilo_izquierda))
    elementos.append(
        Paragraph("Email: paicabeer2022@gmail.com", estilo_izquierda)
    )
    elementos.append(Spacer(1, 10))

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
        ["Producto", "Cantidad/L", "P. Unit/L", "Descuento", "ICE", "Subtotal"]
    ] + calculo["filas"]
    tabla_productos = Table(
        datos_productos,
        repeatRows=1,
        colWidths=[
            1.65 * inch,
            0.72 * inch,
            0.75 * inch,
            1.55 * inch,
            0.78 * inch,
            0.9 * inch,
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
    elementos.extend([tabla_productos, Spacer(1, 10)])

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
    st.image(str(LOGO_PATH), width=500)

st.title("Generador de proformas")
st.markdown(
    '<div class="paica-card">Complete los datos y descargue la proforma en PDF '
    "desde su celular o computadora.</div>",
    unsafe_allow_html=True,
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

    st.subheader("2. Productos")
    st.caption("Ingrese el precio y la cantidad de cada estilo.")

    nombres_productos = ["Botella 300 ml", "Botella 500 ml", "Barriles"]
    precios = []
    cantidades = []

    for indice, producto in enumerate(nombres_productos):
        with st.expander(producto, expanded=indice == 0):
            etiqueta_precio = (
                "Precio unitario ($)" if indice < 2 else "Precio por litro ($)"
            )
            precio = st.number_input(
                etiqueta_precio,
                min_value=0.0,
                value=0.0,
                step=0.05,
                format="%.2f",
                key=f"precio_{indice}",
            )
            precios.append(precio)
            columnas = st.columns(3)
            fila_cantidades = []
            for estilo_indice, estilo in enumerate(ESTILOS):
                with columnas[estilo_indice]:
                    if indice < 2:
                        cantidad = st.number_input(
                            estilo,
                            min_value=0,
                            value=0,
                            step=1,
                            key=f"cantidad_{indice}_{estilo_indice}",
                        )
                    else:
                        cantidad = st.number_input(
                            f"{estilo} (L)",
                            min_value=0.0,
                            value=0.0,
                            step=1.0,
                            format="%.2f",
                            key=f"cantidad_{indice}_{estilo_indice}",
                        )
                    fila_cantidades.append(cantidad)
            cantidades.append(fila_cantidades)

    st.subheader("3. Descuentos e impuestos")
    col_opciones_1, col_opciones_2 = st.columns(2)
    with col_opciones_1:
        incluir_iva = st.checkbox("Incluir IVA (15%)", value=True)
        incluir_ice = st.checkbox("Sumar ICE al costo", value=True)
    with col_opciones_2:
        descuento_general = st.number_input(
            "Descuento general (%)",
            min_value=0.0,
            max_value=100.0,
            value=0.0,
            step=0.5,
            format="%.2f",
        )
        litros_cortesia = st.number_input(
            "Cortesía en barriles (litros gratis)",
            min_value=0.0,
            value=0.0,
            step=1.0,
            format="%.2f",
        )

    with st.expander("Descuentos en botellas por estilo"):
        st.caption("Cantidad de unidades que se descuentan en cada estilo.")
        st.markdown("**Botellas de 300 ml**")
        columnas_300 = st.columns(3)
        descuentos_300 = []
        for indice, estilo in enumerate(ESTILOS):
            with columnas_300[indice]:
                descuentos_300.append(
                    st.number_input(
                        estilo,
                        min_value=0,
                        value=0,
                        step=1,
                        key=f"desc_300_{indice}",
                    )
                )

        st.markdown("**Botellas de 500 ml**")
        columnas_500 = st.columns(3)
        descuentos_500 = []
        for indice, estilo in enumerate(ESTILOS):
            with columnas_500[indice]:
                descuentos_500.append(
                    st.number_input(
                        estilo,
                        min_value=0,
                        value=0,
                        step=1,
                        key=f"desc_500_{indice}",
                    )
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
            descuentos_300=descuentos_300,
            descuentos_500=descuentos_500,
            litros_cortesia=litros_cortesia,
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
    st.success(f"Proforma {proforma['numero']} generada correctamente.")
    col_total, col_base, col_iva = st.columns(3)
    col_total.metric("Total a pagar", dinero(proforma["resultado"]["total"]))
    col_base.metric(
        "Base imponible", dinero(proforma["resultado"]["base_imponible"])
    )
    col_iva.metric("IVA", dinero(proforma["resultado"]["iva"]))
    st.download_button(
        "DESCARGAR PROFORMA PDF",
        data=proforma["pdf"],
        file_name=f"Proforma_{proforma['numero']}.pdf",
        mime="application/pdf",
        type="primary",
        use_container_width=True,
    )
