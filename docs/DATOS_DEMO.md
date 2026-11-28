# Datos de demostración

`scripts/generar_datos_demo.py` genera un archivo `.sql` con pacientes, evaluaciones (puntaje del modelo real + triaje real), atenciones y controles de seguimiento ficticios, repartidos en el último año.

```bash
python scripts/generar_datos_demo.py --pacientes 600 --salida datos_demo.sql
mysql -u USUARIO -p NOMBRE_BD < datos_demo.sql
```

- Requiere que existan `dr.garcia@healthcure.com` y `ana.martinez@healthcure.com` (o pasa otros con `--medicos`).
- Los pacientes demo tienen historia clínica `DM-nnnnnn`; el .sql trae comentado el bloque para borrarlos.
- Los ids parten de `--base` (1000). Si ya tienes más de 1000 registros en alguna tabla, usa `--base` mayor.
- Ejecutarlo dos veces falla por DNI duplicado (no duplica datos).
- Todo es inventado; ningún DNI, nombre o teléfono es real.
