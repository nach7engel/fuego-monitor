# Verificación de datos — AshWatch Fuego 1.1.0 (Beta)

**Fuente única:** eAIP Centroamérica (COCESNA), NON AIRAC AMDT 61/26, vigente 26 NOV 2026,
descargado sin modificar con el flujo "Descargar fuentes AIP" el 10 DIC 2026. Nada se dibujó
a ojo desde una carta: las cartas Jeppesen solo sirvieron para saber qué procedimientos cargar.

## Qué se cargó

| Archivo | Contenido | Sección del AIP |
|---|---|---|
| `data/procedures.json` | 15 SID RNAV (RNP), 12 STAR (RNAV y RNP 2C), 7 APP RNP AR de MGGT; 194 puntos | AD 2 MGGT: tablas de codificación y listas de waypoints / centros de arco |
| `data/procedimientos_fuente.txt` | Secuencia de tramos de cada procedimiento, con su página del AIP | (mismo) |
| `data/ctr.json` | CTR y ATZ La Aurora (y ATZ Retalhuleu, que solo se usa si la ceniza está a 40 NM o menos) | ENR 2.2 Guatemala |
| `data/airports.json` | ARP y elevación de MGGT y MSLP (MGSJ se omitió a pedido: el mapa se enfoca en MGGT) | AD 2.2 |
| `data/navdata.json` | 116 aerovías y 18 VOR/DME | ENR 3.1, ENR 3.2, ENR 4.1 |

## Cómo se verificó

1. **Dos lecturas independientes** de cada tabla de codificación (celda por celda y página
   completa). La segunda encontró 3 filas que la primera omitió (GT730 en GABEN 2A, GT814 en
   IMASO 2B y GABEN 2B, GT780 en MAVAL 2A); se confirmaron en la imagen de la tabla.
2. **Lectura visual** de las páginas donde la tabla es una imagen de baja resolución
   (IAC RNP X RWY 02 B, X RWY 20 B y B1, Y RWY 02 B, B1 y C, Y RWY 20 B, Z RWY 02 B y B1,
   Z RWY 20 B y B1).
3. **Verificación geodésica (WGS-84)** de cada tramo contra la misma tabla del AIP:
   236 tramos (TF: distancia publicada ±0.5 %; RF: el inicio y el fin a la misma distancia del
   centro y coincidente con el radio publicado). Además, todas las SID se verificaron por rumbo y
   distancia en la primera lectura.
4. **Cruce con otras secciones del AIP:** ASOKU, ENALO, GABEN, IMASO, KAPAN, MAVAL, OBRAS y TIKIS
   coinciden con la ENR 4.4 (≤ 0.1 m); umbrales RW02/RW20 con la AD 2.12 (< 0.1 m); AUR con la
   ENR 4.1 (0.4 m).

**Diferencias publicadas en el propio AIP** (se usan las coordenadas publicadas; el rumbo coincide):
OMAMA→DESNI publica 65.000 NM y las coordenadas dan 65.40 NM; KAPAN→GT522 publica 18.000 NM y
las coordenadas dan 17.62 NM (KAPAN y OMAMA vienen con segundos redondeados).

## Altitudes usadas para "vertical conflict" (aproximado: es una alerta)

- STAR y APP: altitudes de la tabla de codificación (+, -, @), interpoladas entre puntos.
- SID: gradiente mínimo publicado (RWY 02: 4.1 % hasta 5300 ft y luego 3.3 %; RWY 20: el AIP no
  publica gradiente, se usa el estándar de 3.3 %), sin tope.
- Aproximación frustrada: 2.5 % publicado, hasta 8500 ft.
- CTR/ATZ en AGL: se suman 4952 ft (elevación de MGGT) → CTR ~7952 ft y ATZ ~8452 ft AMSL.
  Nota: el AIP publica la ATZ (3500 FT AGL) más alta que el CTR (3000 FT AGL); se deja como está.

## No cargado (y por qué)

- **ILS o LOC Y/Z RWY 02:** procedimientos convencionales (radiales y DME de AUR, curso del
  localizador). El AIP no publica tabla de coordenadas; dibujarlos exigiría reconstruir virajes.
- VOR y SID convencionales: fuera del alcance acordado (solo RNAV/RNP).
- MGRT y MGQZ: no tienen AD 2 en esta edición del eAIP (la ATZ de Retalhuleu sí está en ENR 2.2).

## Cuándo actualizar

Cuando una enmienda del eAIP cambie MGGT, las rutas o los CTR (la siguiente edición es la
AMDT 62/26, vigente 24 DIC 2026): correr **Actions > Descargar fuentes AIP** y regenerar los datos.
