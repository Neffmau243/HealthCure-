"""
generar_datos_demo.py — GENERA UN ARCHIVO .SQL CON MUCHOS DATOS DE DEMOSTRACIÓN

Crea pacientes, evaluaciones, atenciones y controles de seguimiento ficticios
pero coherentes (edad ↔ factores de riesgo, el puntaje sale del modelo real,
el triaje sale del servicio real, fechas repartidas en el último año).

NO toca la base de datos: solo escribe un archivo .sql que tú ejecutas.

Uso (desde la raíz del proyecto):
    python scripts/generar_datos_demo.py                       # 400 pacientes
    python scripts/generar_datos_demo.py --pacientes 800 --semilla 7
    python scripts/generar_datos_demo.py --medicos dr.garcia@healthcure.com

Luego:
    mysql -u USUARIO -p NOMBRE_BD < datos_demo.sql

Todos los pacientes demo llevan historia clínica "DM-nnnnnn" (y los ids de
cada tabla parten de --base, por defecto 1000). El propio .sql incluye, al
inicio y comentado, el bloque para BORRARLOS cuando quieras.
Los datos son inventados: ningún DNI, nombre ni teléfono es real.
"""
import argparse
import json
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.clinica import calcular_edad, grupo_por_edad  # noqa: E402
from app.ml.predictor import predict  # noqa: E402
from app.services.evaluacion_triaje_service import generar_triaje_clinico  # noqa: E402

DISTRITOS = {
    "Alto Selva Alegre": ["Chilpinilla", "El Mirador", "La Tomilla", "Mariano Melgar"],
    "Cayma": ["Huachipa", "La Pampilla", "Trujamanes"],
    "Miraflores": ["Campina", "El Golf", "Lara"],
    "Yanahuara": ["La Perla", "Mirador de Yanahuara"],
    "Cerro Colorado": ["El Progreso", "La Mansión", "Tahuaycani"],
}

AP_PAT = ["Quispe", "Mamani", "Huamán", "Flores", "Rodríguez", "Gutiérrez", "Chávez", "Condori",
          "Pérez", "Ramos", "Vargas", "Torres", "Mendoza", "Castillo", "Cáceres", "Cruz",
          "Paredes", "Salazar", "Medina", "Ccama", "Apaza", "Choque", "Valdivia", "Zegarra",
          "Delgado", "Rojas", "Ríos", "Soto", "Aguilar", "Bellido", "Cornejo", "Málaga",
          "Gómez", "Díaz", "Sánchez", "Herrera", "Ortiz", "Núñez", "Calsín", "Yucra"]
NOM_M = ["Juan", "Carlos", "José", "Luis", "Pedro", "Miguel", "Jorge", "Víctor", "Raúl", "Héctor",
         "Marco", "Edwin", "Walter", "César", "Óscar", "Fredy", "Hugo", "Percy", "Elmer", "Alberto"]
NOM_F = ["María", "Rosa", "Carmen", "Ana", "Luz", "Elena", "Julia", "Gladys", "Sofía", "Nancy",
         "Patricia", "Teresa", "Marleni", "Norma", "Yessica", "Milagros", "Flor", "Sonia", "Doris", "Lidia"]
NOM_2_M = ["", "", "", "Antonio", "Alberto", "Fernando", "Ricardo", "Daniel", "Eduardo", "Manuel"]
NOM_2_F = ["", "", "", "del Pilar", "Isabel", "Elizabeth", "Esther", "Beatriz", "Milagros", "Jesús"]
CALLES = ["Av. Ejército", "Calle Mercaderes", "Av. Kennedy", "Av. Aviación", "Jr. Puno", "Calle Ayacucho",
          "Av. Parra", "Calle Misti", "Av. Venezuela", "Pasaje Los Andes", "Av. Metropolitana", "Calle Los Pinos"]
SEGUROS = ["SIS"] * 5 + ["EsSalud"] * 3 + ["Privado", "Otro"]

DIAG = {
    "alto": [("Riesgo cardiovascular alto con hipertensión arterial no controlada",
              "Control estricto de presión arterial; iniciar o ajustar antihipertensivo; estatina de intensidad moderada-alta. Derivar a Cardiología."),
             ("Síndrome metabólico con riesgo cardiovascular elevado",
              "Metformina y estatina según perfil; reforzar dieta hipocalórica y actividad física; ECG de control."),
             ("Dislipidemia mixta y diabetes mellitus tipo 2 con riesgo alto",
              "Optimizar tratamiento hipoglucemiante e hipolipemiante; solicitar HbA1c y perfil lipídico en 4 semanas.")],
    "moderado": [("Hipertensión arterial en estadio 1 con riesgo moderado",
                  "Medidas higiénico-dietéticas; vigilancia de presión arterial; reevaluar en 30 días."),
                 ("Dislipidemia leve con riesgo cardiovascular moderado",
                  "Dieta baja en grasas saturadas, actividad física 150 min/semana; repetir perfil lipídico en 3 meses."),
                 ("Sobrepeso con factores de riesgo cardiovascular",
                  "Plan nutricional, control de peso mensual; consejería para cese de tabaquismo si aplica.")],
    "bajo": [("Sin evidencia de enfermedad cardiovascular; riesgo bajo",
              "Mantener hábitos saludables; control preventivo anual."),
             ("Control preventivo, riesgo cardiovascular bajo",
              "Consejería en alimentación y actividad física; reevaluar en 12 meses.")],
}
INDIC = {
    "alto": "Acudir a emergencia ante dolor de pecho, falta de aire o desmayo. Tomar la medicación a diario. Dieta baja en sal. Traer sus exámenes al próximo control.",
    "moderado": "Reducir sal y grasas, caminar 30 minutos al día, medir su presión en casa y anotarla.",
    "bajo": "Mantener actividad física regular y alimentación balanceada. Volver en un año o antes si presenta síntomas.",
}
MOTIVO = {
    "alto": ["Control de presión arterial y ajuste de tratamiento", "Revisión de exámenes (perfil lipídico, glucosa, ECG)",
             "Seguimiento de riesgo cardiovascular alto"],
    "moderado": ["Reevaluación de factores de riesgo", "Control de presión arterial", "Seguimiento de medidas higiénico-dietéticas"],
    "bajo": ["Control preventivo anual", "Reevaluación de rutina"],
}
NOTAS = ["Paciente acude a su cita, refiere buena adherencia.", "Presión controlada; se mantiene tratamiento.",
         "Se ajusta dosis y se cita nuevamente.", "Se entregan resultados de laboratorio y se explican.",
         "Paciente refiere dificultad para cumplir la dieta; se refuerza consejería."]
NOTAS_CANCEL = ["Paciente viajó fuera de la ciudad.", "Paciente solicitó reprogramar y no volvió a agendar.",
                "Control cancelado por duplicidad con otra cita."]


def sq(v):
    """Literal SQL seguro para MySQL/MariaDB y SQLite."""
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, datetime):
        return "'" + v.strftime("%Y-%m-%d %H:%M:%S") + "'"
    if isinstance(v, date):
        return "'" + v.isoformat() + "'"
    if isinstance(v, (list, dict)):
        v = json.dumps(v, ensure_ascii=False)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


class Raw(str):
    """Fragmento SQL que se escribe tal cual (subconsultas)."""


def lit(v):
    return str(v) if isinstance(v, Raw) else sq(v)


def insertar(tabla, filas, lote=100, ignore_kw="INSERT"):
    if not filas:
        return ""
    cols = list(filas[0].keys())
    out = []
    for i in range(0, len(filas), lote):
        trozo = filas[i:i + lote]
        vals = ",\n".join("  (" + ", ".join(lit(f[c]) for c in cols) + ")" for f in trozo)
        out.append(f"{ignore_kw} INTO {tabla} ({', '.join(cols)}) VALUES\n{vals};\n")
    return "\n".join(out)


def fecha_laboral(rng, desde, hasta):
    """Fecha/hora de atención: lunes-sábado, 08:00-17:59, nunca en el futuro."""
    while True:
        d = desde + timedelta(seconds=rng.randint(0, int((hasta - desde).total_seconds())))
        d = d.replace(hour=rng.randint(8, 17), minute=rng.randint(0, 59), second=rng.randint(0, 59))
        if d.weekday() < 6 and d <= hasta:
            return d


def construir(n_pac, semilla, medicos, base, ahora):
    rng = random.Random(semilla)
    pacientes, evaluaciones, atenciones, controles = [], [], [], []
    dnis, id_eval, id_aten, id_ctrl = set(), base, base, base
    distritos = list(DISTRITOS)
    inicio = ahora - timedelta(days=365)

    for i in range(1, n_pac + 1):
        id_pac = base + i
        sexo = rng.choice(["M", "F"])
        # Más adultos y adultos mayores que jóvenes, como en consulta de cardiología
        edad0 = min(95, max(18, int(rng.gauss(54, 15))))
        nac = date(ahora.year - edad0, rng.randint(1, 12), rng.randint(1, 28))
        while True:
            dni = str(rng.randint(10_000_000, 79_999_999))
            if dni not in dnis:
                dnis.add(dni)
                break
        dist = rng.choice(distritos)
        loc = rng.choice(DISTRITOS[dist])
        nombres = rng.choice(NOM_M if sexo == "M" else NOM_F)
        seg = rng.choice(SEGUROS)
        n_eval = rng.choices([1, 2, 3, 4], weights=[40, 30, 20, 10])[0]
        medico = rng.choice(medicos)

        # Fechas de las evaluaciones (crecientes) y rasgos crónicos estables
        fechas = sorted(fecha_laboral(rng, inicio, ahora - timedelta(hours=2)) for _ in range(n_eval))
        a = min(1.0, max(0.0, (edad0 - 18) / 70))
        cron = {
            "presion_alta": rng.random() < 0.08 + 0.55 * a,
            "colesterol_alto": rng.random() < 0.10 + 0.45 * a,
            "diabetes": rng.random() < 0.03 + 0.30 * a,
            "antecedente_acv": rng.random() < 0.01 + 0.10 * a,
        }
        tabaq = rng.random() < 0.20
        activo = rng.random() < 0.55
        salud = min(5, max(1, round(rng.gauss(2.4 + 2.0 * a + 0.6 * sum(cron.values()) * 0.4, 0.9))))
        dificultad = rng.random() < 0.03 + 0.30 * a

        pacientes.append(dict(
            id=id_pac, tipo_documento="DNI", documento_identidad=dni,
            numero_historia_clinica=f"DM-{i:06d}",
            apellido_paterno=rng.choice(AP_PAT), apellido_materno=rng.choice(AP_PAT),
            nombres=(nombres + " " + rng.choice(NOM_2_M if sexo == "M" else NOM_2_F)).strip(),
            fecha_nacimiento=nac, sexo=sexo,
            telefono="9" + str(rng.randint(10_000_000, 99_999_999)),
            direccion=f"{rng.choice(CALLES)} {rng.randint(100, 999)}",
            distrito_id=Raw(f"(SELECT id FROM distritos WHERE nombre = {sq(dist)})"),
            localidad_id=Raw(f"(SELECT l.id FROM localidades l JOIN distritos d ON d.id = l.distrito_id "
                             f"WHERE l.nombre = {sq(loc)} AND d.nombre = {sq(dist)} LIMIT 1)"),
            tipo_seguro=seg,
            codigo_afiliacion_seguro=None if seg == "Otro" else f"{seg[:3].upper()}-{rng.randint(10_000_000, 99_999_999)}",
            usuario_creador_id=Raw(f"(SELECT id FROM usuarios WHERE email = {sq(medico)})"),
            activo=True if rng.random() > 0.02 else False,
            talla_cm=round(rng.gauss(165 if sexo == "M" else 153, 6), 1),
            peso_kg=round(rng.gauss(74 if sexo == "M" else 65, 10), 1),
            created_at=fechas[0] - timedelta(minutes=rng.randint(3, 20)),
            updated_at=fechas[0] - timedelta(minutes=rng.randint(1, 3)),
        ))
        pacientes[-1]["updated_at"] = pacientes[-1]["created_at"]

        for k, f in enumerate(fechas):
            id_eval += 1
            edad = calcular_edad(nac, f.date())
            datos = dict(
                edad=edad,
                presion_alta=cron["presion_alta"], colesterol_alto=cron["colesterol_alto"],
                diabetes=cron["diabetes"], antecedente_acv=cron["antecedente_acv"],
                tabaquismo=tabaq if rng.random() > 0.08 else not tabaq,
                actividad_fisica=activo if rng.random() > 0.12 else not activo,
                salud_general=min(5, max(1, salud + rng.choice([-1, 0, 0, 0, 1]))),
                dificultad_para_caminar=dificultad,
            )
            r = predict({k2: int(v) for k2, v in datos.items()})
            clasif = r.clasificacion.value
            triaje = generar_triaje_clinico(data=datos, probabilidad=r.probabilidad, clasificacion=clasif)
            evaluaciones.append(dict(
                id=id_eval, paciente_id=id_pac,
                usuario_id=Raw(f"(SELECT id FROM usuarios WHERE email = {sq(medico)})"),
                **{k2: bool(v) if isinstance(v, bool) else v for k2, v in datos.items()},
                probabilidad=r.probabilidad, clasificacion=clasif, modelo_version=r.modelo_version,
                nivel_alerta=triaje["nivel_alerta"], codigo_color=triaje["codigo_color"],
                accion_sugerida=triaje["accion_sugerida"],
                factores_riesgo_detectados=triaje["factores_riesgo_detectados"],
                factores_protectores=triaje["factores_protectores"],
                recomendaciones_medicas=triaje["recomendaciones_medicas"],
                created_at=f,
            ))

            # ¿Hubo atención médica? casi siempre si es riesgo alto
            p_aten = {"alto": 0.92, "moderado": 0.65, "bajo": 0.35}[clasif]
            id_a = None
            f_aten = f + timedelta(minutes=rng.randint(10, 50))
            if rng.random() < p_aten:
                id_aten += 1
                id_a = id_aten
                dg, tr = rng.choice(DIAG[clasif])
                atenciones.append(dict(
                    id=id_a, paciente_id=id_pac, evaluacion_id=id_eval,
                    usuario_id=Raw(f"(SELECT id FROM usuarios WHERE email = {sq(medico)})"),
                    diagnostico=dg, tratamiento=tr, indicaciones=INDIC[clasif],
                    tipo_atencion="emergencia" if (clasif == "alto" and rng.random() < 0.12) else "ambulatoria",
                    grupo_etario=grupo_por_edad(edad).value, condicion_materna="ninguna",
                    edad_al_atender=edad, created_at=f_aten, updated_at=f_aten,
                ))

            # Control de seguimiento
            if clasif == "bajo" and rng.random() > 0.3:
                continue
            dias = {"alto": rng.choice([7, 14]), "moderado": rng.choice([30, 45]), "bajo": 90}[clasif]
            prog = (f + timedelta(days=dias)).date()
            ultimo = k == len(fechas) - 1
            if prog >= ahora.date():
                estado = "pendiente"
            elif ultimo:
                estado = rng.choices(["realizado", "cancelado", "pendiente"], weights=[62, 10, 28])[0]
            else:
                estado = rng.choices(["realizado", "cancelado"], weights=[88, 12])[0]
            fr = nota = None
            if estado == "realizado":
                fr = min(ahora, datetime.combine(prog, datetime.min.time()).replace(hour=rng.randint(8, 17), minute=rng.randint(0, 59))
                         + timedelta(days=rng.choice([0, 0, 1, 2, 4])))
                nota = rng.choice(NOTAS)
            elif estado == "cancelado":
                nota = rng.choice(NOTAS_CANCEL)
            id_ctrl += 1
            ref = fr or datetime.combine(prog, datetime.min.time())
            controles.append(dict(
                id=id_ctrl, paciente_id=id_pac, evaluacion_id=id_eval, atencion_id=id_a,
                usuario_id=Raw(f"(SELECT id FROM usuarios WHERE email = {sq(medico)})"),
                responsable_id=Raw(f"(SELECT id FROM usuarios WHERE email = {sq(medico)})"),
                fecha_programada=prog, motivo=rng.choice(MOTIVO[clasif]), banda_origen=clasif,
                estado=estado, fecha_realizada=fr, nota_cierre=nota,
                created_at=f_aten, updated_at=min(ahora, ref) if estado != "pendiente" else f_aten,
            ))
    return pacientes, evaluaciones, atenciones, controles


def escribir(ruta, medicos, base, pacientes, evaluaciones, atenciones, controles, ahora, ignore_kw="INSERT IGNORE"):
    cab = [
        "-- ============================================================",
        "-- HealthCure - DATOS DE DEMOSTRACIÓN (generado por scripts/generar_datos_demo.py)",
        f"-- Generado: {ahora:%Y-%m-%d %H:%M}   Pacientes: {len(pacientes)}   Evaluaciones: {len(evaluaciones)}",
        f"-- Atenciones: {len(atenciones)}   Controles: {len(controles)}   Ids desde: {base + 1}",
        "-- Datos 100% ficticios. Requiere que existan los usuarios:",
        "--   " + ", ".join(medicos),
        "--",
        "-- PARA BORRAR SOLO ESTOS DATOS DEMO (quita los '-- ' y ejecuta):",
        "-- DELETE FROM controles    WHERE paciente_id IN (SELECT id FROM pacientes WHERE numero_historia_clinica LIKE 'DM-%');",
        "-- DELETE FROM atenciones   WHERE paciente_id IN (SELECT id FROM pacientes WHERE numero_historia_clinica LIKE 'DM-%');",
        "-- DELETE FROM evaluaciones WHERE paciente_id IN (SELECT id FROM pacientes WHERE numero_historia_clinica LIKE 'DM-%');",
        "-- DELETE FROM pacientes    WHERE numero_historia_clinica LIKE 'DM-%';",
        "-- ============================================================",
        "",
        "-- Catálogo de distritos y localidades (no duplica los que ya existen)",
    ]
    for d, locs in DISTRITOS.items():
        cab.append(f"{ignore_kw} INTO distritos (nombre, activo) VALUES ({sq(d)}, 1);")
        for l in locs:
            cab.append(f"INSERT INTO localidades (nombre, distrito_id, activo) SELECT {sq(l)}, d.id, 1 FROM distritos d "
                       f"WHERE d.nombre = {sq(d)} AND NOT EXISTS (SELECT 1 FROM localidades x WHERE x.nombre = {sq(l)} AND x.distrito_id = d.id);")
    cuerpo = ["", "-- PACIENTES", insertar("pacientes", pacientes),
              "-- EVALUACIONES", insertar("evaluaciones", evaluaciones),
              "-- ATENCIONES", insertar("atenciones", atenciones),
              "-- CONTROLES DE SEGUIMIENTO", insertar("controles", controles)]
    Path(ruta).write_text("\n".join(cab) + "\n" + "\n".join(cuerpo), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pacientes", type=int, default=400)
    ap.add_argument("--semilla", type=int, default=2026)
    ap.add_argument("--base", type=int, default=1000, help="los ids de cada tabla parten de base+1")
    ap.add_argument("--medicos", nargs="+", default=["dr.garcia@healthcure.com", "ana.martinez@healthcure.com"],
                    help="emails del personal de salud que 'registró' los datos")
    ap.add_argument("--salida", default="datos_demo.sql")
    a = ap.parse_args()
    ahora = datetime.now().replace(microsecond=0)
    datos = construir(a.pacientes, a.semilla, a.medicos, a.base, ahora)
    escribir(a.salida, a.medicos, a.base, *datos, ahora)
    print(f"{a.salida}: {len(datos[0])} pacientes, {len(datos[1])} evaluaciones, "
          f"{len(datos[2])} atenciones, {len(datos[3])} controles")


if __name__ == "__main__":
    main()
