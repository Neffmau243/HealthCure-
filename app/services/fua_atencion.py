"""
FUA final por visita, disponible con o sin evaluación cardiovascular.

Página 1 = formulario FUA OFICIAL del SIS llenado (ver fua_oficial.py).
Página 2 = HOJA CLÍNICA compacta con TODO lo que el formulario oficial no
           tiene espacio para mostrar: resultado del modelo (banda, índice,
           semáforo), alertas de urgencia, signos y síntomas, diagnóstico
           con su CIE-10, tratamiento, indicaciones, factores y recomendaciones.

La hoja clínica está maquetada para caber en UNA página. Solo un texto
excepcionalmente largo (miles de caracteres en el acto médico) la desborda,
y en ese caso continúa sin perder ni recortar datos.
"""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
)

from app.core.clinica import TIPOS_ATENCION, LUGARES_ATENCION, GRUPOS_ETARIOS, CONDICIONES_MATERNAS
from app.mappers.evaluacion_mapper import EvaluacionMapper
from app.services.alerta_clinica_service import SIGNOS, SINTOMAS
from app.services.fua_oficial import construir_datos, pagina_fua_oficial, resumir, unir_pdfs

# Semáforo del triaje: fondo y borde de la banda de resultado.
COLOR_SEMAFORO = {"verde": "#e8f5e9", "amarillo": "#fff8e1", "rojo": "#ffebee"}
BORDE_SEMAFORO = {"verde": "#2e7d32", "amarillo": "#b26a00", "rojo": "#c62828"}

UNIDADES = {
    "presion_sistolica": "mmHg", "presion_diastolica": "mmHg",
    "frecuencia_cardiaca": "lpm", "frecuencia_respiratoria": "rpm",
    "saturacion_o2": "%", "temperatura_c": "°C",
    "peso_kg": "kg", "talla_cm": "cm",
}


def datos_fua_desde_atencion(atencion):
    """Datos que se escriben sobre el formulario FUA oficial (página 1)."""
    # Cada línea del diagnóstico del médico va en una fila de la casilla DIAGNÓSTICOS (máx. 5).
    lineas = [l.strip() for l in (atencion.diagnostico or "").replace(";", "\n").splitlines() if l.strip()]
    diagnosticos = [(resumir(l), "") for l in lineas[:5]]
    # El código CIE-10 elegido acompaña a la primera fila del diagnóstico.
    # Sin código, la casilla del formulario queda en blanco para llenarse a mano.
    if atencion.cie10:
        if diagnosticos:
            diagnosticos[0] = (diagnosticos[0][0], atencion.cie10)
        else:
            diagnosticos = [("", atencion.cie10)]
    if len(lineas) > 5 or any(len(" ".join(l.split())) > 78 for l in lineas[:5]):
        diagnosticos[-1] = (diagnosticos[-1][0].rstrip("…") + "… (ver anexo)", "")
    return construir_datos(
        paciente=atencion.paciente,
        usuario=atencion.usuario,
        observaciones=atencion.observaciones_clinicas,
        fecha=atencion.created_at,
        correlativo=atencion.id,
        emergencia=atencion.tipo_atencion == "emergencia",
        referencia=atencion.tipo_atencion == "referencia",
        lugar_atencion=atencion.lugar_atencion or "",
        condicion_materna=atencion.condicion_materna,
        diagnosticos=diagnosticos,
    )


def generar_fua_atencion_pdf(atencion, incluir_anexo: bool = True) -> bytes:
    """
    Formulario FUA oficial (página 1) + hoja clínica con todo el detalle.

    Con incluir_anexo=False devuelve solo el formulario, para quien lo
    presente al SIS sin el resumen clínico.
    """
    paginas = [pagina_fua_oficial(datos_fua_desde_atencion(atencion))]
    if incluir_anexo:
        paginas.append(_anexo_atencion_pdf(atencion))
    return unir_pdfs(
        *paginas,
        titulo=f"FUA-AT-{atencion.id:06d} - {atencion.paciente.nombre_completo}",
        autor=atencion.usuario.nombre,
    )


def _estilos():
    """Estilos compactos: la hoja clínica debe caber en una página."""
    estilos = getSampleStyleSheet()
    estilos.add(ParagraphStyle(
        name="FuaDato", fontName="Helvetica", fontSize=8.5, leading=10.5,
    ))
    estilos.add(ParagraphStyle(
        name="FuaNota", fontName="Helvetica", fontSize=7.5, leading=9,
        textColor=colors.HexColor("#475569"),
    ))
    estilos.add(ParagraphStyle(
        name="FuaSeccion", fontName="Helvetica-Bold", fontSize=9, leading=11,
        textColor=colors.HexColor("#17324c"), spaceBefore=5, spaceAfter=2,
    ))
    estilos.add(ParagraphStyle(
        name="FuaTitulo", fontName="Helvetica-Bold", fontSize=13, leading=15,
        textColor=colors.HexColor("#17324c"),
    ))
    return estilos


def _anexo_atencion_pdf(atencion) -> bytes:
    """
    Hoja clínica de la visita: todo lo que el formulario oficial no puede mostrar.

    Los campos de contexto provienen de la visita, nunca del estado actual del
    paciente: corregir la ficha administrativa no reescribe lo ya atendido.
    """
    paciente, usuario = atencion.paciente, atencion.usuario
    ev = EvaluacionMapper.to_response(atencion.evaluacion) if atencion.evaluacion is not None else None
    s = _estilos()

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=(215 * mm, 330 * mm),
        rightMargin=12 * mm, leftMargin=12 * mm,
        topMargin=11 * mm, bottomMargin=13 * mm,
        title=f"FUA-AT-{atencion.id:06d}", author=usuario.nombre,
    )

    def texto(valor, estilo="FuaDato"):
        valor = "No registrado" if valor in (None, "") else str(valor)
        return Paragraph(escape(valor).replace("\n", "<br/>"), s[estilo])

    def tabla_pares(pares):
        """Tabla de etiqueta/valor en dos columnas por fila."""
        filas = []
        for i in range(0, len(pares), 2):
            fila = []
            for etiqueta, valor in pares[i:i + 2]:
                fila += [Paragraph(f"<b>{escape(etiqueta)}</b>", s["FuaNota"]), texto(valor)]
            while len(fila) < 4:
                fila += [Paragraph("", s["FuaNota"]), Paragraph("", s["FuaDato"])]
            filas.append(fila)
        tabla = Table(filas, colWidths=[26 * mm, 61 * mm, 26 * mm, 61 * mm], hAlign="LEFT")
        tabla.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
            ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f1f5f9")),
            ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 1.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ]))
        return tabla

    story = [
        Paragraph("ANEXO AL FORMATO ÚNICO DE ATENCIÓN", s["FuaTitulo"]),
        Paragraph(
            f"Hoja clínica de la atención · HealthCure CardioPredict · "
            f"FUA-AT-{atencion.id:06d} · {atencion.created_at:%d/%m/%Y %H:%M}",
            s["FuaNota"],
        ),
        Spacer(1, 2 * mm),
        tabla_pares([
            ("Paciente", paciente.nombre_completo),
            ("Documento", f"{paciente.tipo_documento} {paciente.documento_identidad}"),
            ("Historia clínica", paciente.numero_historia_clinica),
            ("Seguro", paciente.tipo_seguro),
            ("Sexo registrado", "Femenino" if paciente.sexo == "F" else "Masculino"),
            ("Edad al atender", f"{atencion.edad_al_atender} años" if atencion.edad_al_atender is not None else None),
            ("Tipo de atención", TIPOS_ATENCION.get(atencion.tipo_atencion)),
            ("Lugar de atención", LUGARES_ATENCION.get(atencion.lugar_atencion)),
            ("Grupo etario al atender", GRUPOS_ETARIOS.get(atencion.grupo_etario)),
            ("Condición materna", CONDICIONES_MATERNAS.get(atencion.condicion_materna)),
            ("Profesional responsable", usuario.nombre),
            ("Registrado", f"{atencion.created_at:%d/%m/%Y %H:%M}"),
        ]),
    ]

    if atencion.grupo_etario is None:
        story.append(texto(
            "Atención antigua: el contexto no se capturó; no se deduce del estado actual del paciente.",
            "FuaNota",
        ))

    # ── Resultado del modelo y triaje ────────────────────────────────
    story.append(Paragraph("Resultado del modelo y triaje", s["FuaSeccion"]))
    if ev is not None:
        banda = ev.clasificacion.value if hasattr(ev.clasificacion, "value") else str(ev.clasificacion)
        color = ev.triaje_clinico.codigo_color if ev.triaje_clinico else "amarillo"
        barra = Table(
            [[
                Paragraph(
                    f"<b>BANDA DEL MODELO: {banda.upper()}</b> · "
                    f"Índice de riesgo: {ev.probabilidad * 100:.2f} / 100",
                    s["FuaDato"],
                ),
                Paragraph(f"Modelo {escape(str(ev.modelo_version or 'N/D'))}", s["FuaNota"]),
            ]],
            colWidths=[130 * mm, 48 * mm],
        )
        barra.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(COLOR_SEMAFORO.get(color, "#f1f5f9"))),
            ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor(BORDE_SEMAFORO.get(color, "#94a3b8"))),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(barra)
        story.append(texto(
            f"Evaluación cardiovascular asociada: #{ev.id} · "
            f"{ev.created_at:%d/%m/%Y %H:%M}. El índice es un apoyo al profesional: "
            "no es una probabilidad clínica ni determina si la atención es de emergencia.",
            "FuaNota",
        ))
    else:
        story.append(texto(
            "Sin evaluación ML asociada. No se ha calculado ni asignado un nivel de "
            "riesgo cardiovascular para esta atención."
        ))

    # ── Alertas de urgencia ──────────────────────────────────────────
    alerta = atencion.alerta_clinica
    if alerta:
        fondo = "#ffe4e6" if alerta.get("nivel") == "inmediata" else "#fef3c7" if alerta.get("nivel") == "prioritaria" else "#f1f5f9"
        aviso = Table([[
            texto(alerta.get("titulo")),
            texto(alerta.get("accion")),
        ]], colWidths=[62 * mm, 116 * mm])
        aviso.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(fondo)),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(Spacer(1, 1.5 * mm))
        story.append(aviso)
        for motivo in alerta.get("motivos") or []:
            story.append(texto(f"· {motivo}"))
        if alerta.get("datos_faltantes"):
            story.append(texto("Sin registrar: " + ", ".join(alerta["datos_faltantes"]), "FuaNota"))
        story.append(texto(
            f"Reglas: {alerta.get('version_reglas')}. Aviso de apoyo: no diagnostica "
            "ni sustituye el protocolo local.",
            "FuaNota",
        ))
        if alerta.get("origen_evaluacion_id"):
            story.append(texto(
                f"Mediciones verificadas de la evaluación #{alerta['origen_evaluacion_id']} para esta visita.",
                "FuaNota",
            ))
    elif not atencion.observaciones_clinicas:
        story.append(texto(
            "Sin revisión de urgencia registrada. No puede deducirse estabilidad de este registro.",
            "FuaNota",
        ))

    # ── Signos, síntomas y mediciones ────────────────────────────────
    observaciones = atencion.observaciones_clinicas or {}
    if observaciones:
        story.append(Paragraph("Signos y mediciones de esta visita", s["FuaSeccion"]))
        registrados = [
            f"{label} {observaciones[campo]:g} {UNIDADES[campo]}"
            for campo, label in {**SIGNOS, "peso_kg": "Peso", "talla_cm": "Talla"}.items()
            if observaciones.get(campo) is not None
        ]
        story.append(texto(" · ".join(registrados) if registrados else "Sin mediciones registradas."))
        sintomas = observaciones.get("sintomas")
        resumen_sintomas = (
            "No revisados" if sintomas is None
            else "; ".join(SINTOMAS[s] for s in sintomas) if sintomas
            else "Ausencia de los síntomas listados confirmada"
        )
        story.append(texto("Síntomas: " + resumen_sintomas))
        datos_maternos = observaciones.get("datos_maternos") or {}
        if atencion.condicion_materna in ("gestante", "puerpera"):
            campos = {
                "gestante": [("fecha_probable_parto", "Fecha probable de parto"),
                             ("edad_gestacional_semanas", "Edad gestacional (semanas)"),
                             ("numero_control_prenatal", "Número de control prenatal"),
                             ("altura_uterina_cm", "Altura uterina (cm)")],
                "puerpera": [("fecha_parto", "Fecha de parto"),
                             ("numero_control_puerperal", "Número de control puerperal")],
            }[atencion.condicion_materna]
            partes = []
            for campo, etiqueta in campos:
                valor = datos_maternos.get(campo)
                if valor in (None, ""):
                    continue
                if campo.startswith("fecha_"):
                    valor = "/".join(str(valor).split("-")[::-1])
                partes.append(f"{etiqueta}: {valor}")
            if partes:
                story.append(texto(" · ".join(partes)))

    # ── Acto médico ──────────────────────────────────────────────────
    titulo_dx = "Diagnóstico · CIE-10: " + atencion.cie10 if atencion.cie10 else "Diagnóstico"
    for titulo, contenido in [
        (titulo_dx, atencion.diagnostico),
        ("Tratamiento", atencion.tratamiento),
        ("Indicaciones", atencion.indicaciones),
    ]:
        story.append(Paragraph(escape(titulo), s["FuaSeccion"]))
        story.append(texto(contenido))

    # ── Factores y recomendaciones del tamizaje ──────────────────────
    if ev is not None and ev.triaje_clinico is not None:
        triaje = ev.triaje_clinico
        story.append(Paragraph("Factores y recomendaciones", s["FuaSeccion"]))
        story.append(texto(
            "Riesgo detectado: " + (", ".join(triaje.factores_riesgo_detectados) or "Ninguno registrado")
        ))
        story.append(texto(
            "Protectores: " + (", ".join(triaje.factores_protectores) or "Ninguno registrado")
        ))
        for recomendacion in triaje.recomendaciones_medicas or []:
            story.append(texto(f"· {recomendacion}"))

    def pie(c, document):
        c.saveState()
        c.setFont("Helvetica", 7.5)
        c.setFillColor(colors.HexColor("#475569"))
        c.drawString(12 * mm, 8 * mm, f"HealthCure · FUA-AT-{atencion.id:06d}")
        c.drawRightString(203 * mm, 8 * mm, f"Página {document.page}")
        c.restoreState()

    doc.build(story, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()
