<p align="center">
  <a href="README.ja.md">日本語</a> | <a href="README.zh.md">中文</a> | <a href="README.md">English</a> | <a href="README.fr.md">Français</a> | <a href="README.hi.md">हिन्दी</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt-BR.md">Português (BR)</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/mcp-tool-shop-org/brand/main/logos/escape-the-valley/readme.png" width="400" alt="Ledger Trail: Escape the Valley">
</p>

<p align="center">
  <a href="https://github.com/mcp-tool-shop-org/escape-the-valley/actions"><img src="https://github.com/mcp-tool-shop-org/escape-the-valley/workflows/CI/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/escape-the-valley/"><img src="https://img.shields.io/pypi/v/escape-the-valley" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License">
  <a href="https://mcp-tool-shop-org.github.io/escape-the-valley/"><img src="https://img.shields.io/badge/Landing_Page-live-blue" alt="Landing Page"></a>
</p>

<p align="center">
  <em>A survival game where the trail is the teacher and the ledger keeps you honest.</em>
</p>

---

## ¿Qué es esto?

Escape the Valley es un juego de supervivencia al estilo de Oregon Trail que se ejecuta en tu terminal. Lidera a un grupo de colonos a través de un territorio salvaje generado de forma procedimental. Administra los alimentos, el agua, el estado de la carreta y la moral mientras afrontas eventos, peligros y decisiones difíciles.

Un Maestro de Juego de IA opcional (impulsado por Ollama) narra tu viaje con tres voces narrativas distintas. Un libro de registro opcional XRPL Testnet registra los cambios en tus suministros como recibos en la cadena de bloques: prueba de que sobreviviste o prueba de que lo intentaste.

## Novedades

**1.3.5** — Guardar datos en medio de un evento trail o durante la configuración interrumpida de un XRPL ahora permite reanudar el proceso de forma limpia, retomando justo donde se había dejado. La interfaz TUI en pantalla completa corrige el renderizado de superposiciones, los bordes de enfoque para terminales estrechos, los mapas de bifurcación de rutas y la disposición de la barra inferior, mientras que `trail status` mejora el ajuste de texto en terminales estrechos y la legibilidad en terminales con fondo claro. Las páginas del manual ahora comparten un tema unificado, tanto claro como oscuro, y `npx @mcptoolshop/escape-the-valley` inicia el archivo binario v1.3.5.

**1.3.4** — Las eliminaciones de XRPL Testnet ya no convierten un archivo de guardado antiguo en un `FAIL`: `trail ledger proof` informa `INCONCLUSIVE` y nombra la cuenta faltante cuando se ha restablecido el Testnet (mientras que los archivos de guardado cuyos cálculos o notas difieren siguen informando `FAIL`), y `trail ledger reconcile` / `trail ledger wallet` explican el restablecimiento en lugar de volver a intentarlo ciegamente. Los avisos clásicos de campamento CLI ahora aceptan nombres de acciones y prefijos inequívocos junto con los números (#22), `trail status` muestra el equipo extendido (#23, #106), importar `escape_the_valley.cli` ya no reconfigura `stdio` en el momento de la importación (#27, #105) y los binarios de lanzamiento de Linux se compilan en `ubuntu:22.04` con un umbral `GLIBC <= 2.35` verificado.

**1.3.3** — Volver a cargar un archivo de guardado en una bifurcación ahora te devuelve al campamento, donde lo dejaste, por lo que una partida recargada se reproduce de la misma manera que una que nunca cerraste (#41). Cada muerte ahora se informa con su causa, incluidas las muertes mientras se descansa, se caza, se repara, se raciona o se sufre una herida por un evento; estas llegan al Libro de registro del Sendero, las estadísticas y la memoria del Maestro de Juego (#42).

**1.3.2** — El enfriamiento por `event_id` (`N=4`) evita que el mismo esqueleto de evento se repita en turnos consecutivos o casi consecutivos (#21; 1.3.1 → 1.3.2 mueve los sorteos de eventos después de que se hubiera producido una repetición, por lo que una partida guardada en 1.3.1 continúa de manera diferente después de actualizar a 1.3.2 porque los sorteos de eventos se mueven. Dentro de una versión, la misma semilla y las mismas elecciones reproducen la misma partida). El panel de resultados CLI sin GM renderiza el resumen de respaldo una vez (#20), las sugerencias de elección eliminan la puntuación doble final y `1 mile remaining.` utiliza la gramática singular. Los archivos `.trail/secrets.json` corruptos se ponen en cuarentena antes de reescribirse (#31.7). La salida `THIRD_PARTY_NOTICES*.txt` y `trail licenses` se normaliza a LF en todas las plataformas, y CI verifica la integridad de la licencia proporcionada en comparación con el archivo python-build-standalone descargado (#31.1, #31.2, #31.3, #31.5).

**1.3.1** — Las ejecuciones de CLI (`trail new` / `trail continue`) ahora emiten tarjetas de memoria y la causa de muerte canónica, como lo hace la TUI (`trail stats`, los días de muerte del Libro de registro del Sendero y los resúmenes de memoria del GM funcionan en ambos modos). TUI Abandon Cargo informa el cargamento real que se abandonó. Los avisos de ruta de bifurcación ya no consumen un turno de mantenimiento de la carreta o de enfriamiento de la válvula de escape. Las partidas repetidas con la misma semilla obtienen `run_id` distintos para las notas XRPL. Los binarios GitHub Release / `npx` ahora incluyen `xrpl-py`. La salida con canalización de Windows (`cp1252`) ya no se bloquea con los caracteres de dibujo de caja Rich (#19).

**1.3.0** — Cuatro finales que realmente puedes alcanzar, incluido el curtido. La carreta es una amenaza, no todo el juego. El principio del invierno ralentiza un año marcado. Los vados del desierto se mantienen alejados de la arena. La caza indica quién resultó herido. `npx @mcptoolshop/escape-the-valley` lanza el binario v1.3.0 (había estado atascado en el artefacto muerto v1.1.1 GitHub).

**1.2.1** — La rueda PyPI realmente se carga (versión de metadatos 2.3). El mismo producto que 1.2.0.

**1.2.0** — Los binarios GitHub Release se lanzan (biblioteca de eventos + hoja de estilo incluidos; las aserciones de humo `--help` y ≥200 eventos). `trail ledger proof` audita el archivo de guardado cargado. La TUI muestra la semilla/doctrina/giros/moral; `c` cambia el ritmo; el menú del libro de registro `R` prueba este archivo de guardado. La interfaz de usuario es legible a 80×24 y 120×30.

**1.1.1** — `pip install "escape-the-valley[voice]"` realmente se instala (el paquete adicional había fijado un paquete no publicado). El binario PyInstaller ya no incluye el paquete de voz adicional.

**1.1.0** — narración en streaming, finales graduados, eventos que pueden herir, prueba de conciliación en el libro de registro, artefactos de la partida.

Los binarios adjuntos a los v1.1.0 y v1.1.1 GitHub Releases no se lanzan (una importación relativa en el punto de entrada congelado). Utiliza `pip install escape-the-valley` o el binario v1.2.0+ GitHub / el lanzador `npx`.

## Comienzo rápido

```bash
pip install escape-the-valley

# Zero-prerequisite npm launcher (GitHub v1.3.5 binary; v1.1.0 and v1.1.1
# artifacts do not start):
#   npx @mcptoolshop/escape-the-valley tui --seed 42

# Launch the full-screen TUI (recommended)
trail tui --seed 42

# Resume a saved game
trail tui --continue

# Spoken voice (opt-in; needs pip install "escape-the-valley[voice]").
# AI narration is already on by default when Ollama is running;
# pass --gm-off to disable the GM. --voice does not turn the GM on.
trail tui --seed 42 --voice

# With voice pacing control
trail tui --seed 42 --voice --voice-pace slow

# Without AI narration (deterministic mode; same seed and choices give the same run in this version)
trail tui --seed 42 --gm-off

# Use a specific Ollama model
trail tui --seed 42 --model mistral
```

## Cómo jugar

En cada turno, eliges una acción del campamento:

| Acción | Qué hace |
|--------|-------------|
| **Travel** | Muévete hacia la salida del valle. Cuesta alimentos y agua. Riesgo de avería y eventos. |
| **Rest** | Cura al grupo, recupera la moral. Cuesta suministros pero no avanza. |
| **Hunt** | Gasta munición para tener la oportunidad de obtener alimentos. Mejor en bosques y llanuras. |
| **Repair** | Gasta una pieza de repuesto para reparar la carreta. Fundamental para la supervivencia. |

Los **eventos** interrumpen el viaje con elecciones (A/B/C). Las elecciones cautelosas son más seguras, pero cuestan tiempo. Las elecciones audaces son más rápidas, pero arriesgadas. No hay una respuesta siempre correcta.

**La carreta es todo.** Si se avería y no quedan piezas, la partida termina. Mantenla por encima de la mitad de su capacidad y realiza ventanas de mantenimiento (descansa y luego repara) para obtener una resistencia temporal a las averías.

**El ritmo** controla la velocidad frente a la seguridad. El ritmo constante es el predeterminado. El ritmo rápido cubre más terreno, pero consume más suministros y daña las carretas más rápido.

Las **válvulas de escape** (raciones escasas, reparación desesperada, abandono del cargamento) existen para emergencias. Tienen efectos secundarios y tiempos de enfriamiento: son el último recurso, no estrategias.

Para obtener consejos más detallados, consulta la [Guía de supervivencia](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/survival-guide/).

## Perfiles de GM

El narrador de IA da forma al tono, no a la mecánica. Los tres perfiles juegan al mismo juego.

- **Chronicler** — Sólido, práctico, austero. Mínimo folclore. Relata lo que sucedió.
- **Fireside** — Narrador serio alrededor de la fogata. Momentos sutilmente inquietantes. La opción predeterminada.
- **Lantern-Bearer** — Inquietante y liminal, pero aún así con consecuencias tangibles. El más extraño.

Configurado con `--gm-profile`: `trail tui --gm-profile lantern`

## Suministros

El juego registra 12 tipos de recursos en dos categorías:

**Consumibles:** comida, agua, leña, medicamentos, sal, munición, aceite para lámpara, tela

**Equipo:** piezas, cuerda, herramientas, botas

Los 5 suministros principales (comida, agua, medicamentos, munición, piezas) son los más críticos. Los suministros adicionales, como leña, sal, aceite para lámpara y tela, añaden profundidad: la leña alimenta los campamentos nocturnos, la sal previene el deterioro de los alimentos, el aceite para lámpara permite viajar de forma más segura por la noche y la tela sirve para reparar el equipo y la cubierta del carro.

## Ledger Backpack (Opcional)

El Ledger Backpack registra sus 5 suministros principales (comida, agua, medicamentos, munición, piezas) como tokens en el XRPL Testnet. Cada punto de control de la ciudad registra un recibo del asentamiento en la cadena. Al final de su partida, su trail incluye los ID de las transacciones que cualquiera puede consultar en el Testnet, hasta que se borre la siguiente vez: el Testnet se restablece de vez en cuando, lo que elimina todas las cuentas. Después de un restablecimiento, `trail ledger proof` en una partida guardada anterior informa INCONCLUSIVE y nombra la cuenta que falta; el restablecimiento por sí solo nunca hace que informe FAIL ([manual](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/xrpl-ledger/#when-the-testnet-is-reset)).

Completamente opcional. El juego funciona de la misma manera con él desactivado (la opción predeterminada). Actívelo desde el menú L en la TUI o a través de la CLI:

```bash
trail ledger enable
trail ledger status
trail ledger reconcile  # retry failed settlements
trail ledger proof      # PASS / FAIL / INCONCLUSIVE on this save
```

En la TUI, **L** abre el menú del libro mayor; con la mochila puesta, **R** verifica esta partida (los mismos resultados). No descansa.

Incluido en el `npx` / GitHub binario de lanzamiento; para instalaciones `pip`, ejecute `pip install "escape-the-valley[xrpl]"` (o `pip install -e ".[xrpl]"`) para la dependencia `xrpl-py`.

## Comandos

| Comando | Descripción |
|---------|-------------|
| `trail tui` | Inicia la interfaz de usuario Textual en pantalla completa |
| `trail new` | Comienza una nueva partida (modo CLI clásico) |
| `trail play` | Continúa una partida guardada (modo CLI clásico) |
| `trail status` | Muestra el grupo, el carro y los suministros |
| `trail journal` | Muestra las entradas recientes del diario |
| `trail self-check` | Verifica el estado del entorno del juego |
| `trail version` | Muestra la versión |
| `trail licenses` | Muestra la licencia y los avisos de terceros (o `trail --licenses`) |
| `trail ledger status` | Muestra el estado de la mochila |
| `trail ledger enable` | Habilita la mochila XRPL |
| `trail ledger disable` | Deshabilita la mochila XRPL |
| `trail ledger settle` | Resuelve manualmente un punto de control |
| `trail ledger reconcile` | Reintenta los asentamientos fallidos |
| `trail ledger proof` | Verifica la partida cargada (PASS/FAIL/INCONCLUSIVE) |
| `trail ledger wallet` | Muestra los detalles de la billetera |
| `trail stats` | Muestra las estadísticas de la partida y las tarjetas de memoria (admite `--json`, `--gm`) |
| `trail postcard` | Imprime la postal del final de la partida (admite `--save`) |
| `trail parcel send <addr> <supply> <amount>` | Envía suministros a otro viajero |
| `trail parcel list` | Lista los paquetes recibidos |
| `trail parcel accept <id>` | Acepta un paquete pendiente |
| `trail parcel sent` | Lista los paquetes que ha enviado |
| `trail wallet share` | Imprime la dirección de su billetera para el intercambio |

## Alertas de advertencia

De forma predeterminada, el juego muestra advertencias detalladas para ayudar a los nuevos jugadores a detectar el peligro desde el principio. Los jugadores experimentados pueden cambiar al modo mínimo, que solo muestra las advertencias de último momento (amenazas críticas):

```bash
trail tui --callouts minimal
trail new --callouts minimal
```

## Solución de problemas

**Si algo parece incorrecto, ejecute `trail self-check` primero.** Informa si Ollama es accesible, si su partida se carga y qué modelo está instalado. Problemas comunes y cómo solucionarlos:

| Síntoma | Causa | Solución |
|---------|-------|-----|
| **Generic / no narration** | Ollama no se está ejecutando (el GM es opcional y retrocede, nunca lo estropea) | Inicie Ollama (`ollama serve`) o juegue de forma determinista con `--gm-off`. Ejecute `trail self-check` para confirmar. |
| **Libro mayor pendiente / asentamiento fallido** | XRPL Testnet es una red de prueba pública y, a veces, es inestable | `trail ledger reconcile` reintenta los asentamientos fallidos; ejecútelo de nuevo cuando la red se recupere. Los suministros son correctos localmente de todos modos. |
| **"No está en el XRPL Testnet"** | El Testnet se restableció, lo que elimina todas las cuentas. | No hay nada malo en su partida y los suministros son correctos localmente. La prueba lee INCONCLUSIVE y la conciliación no puede resolver las cuentas antiguas. |
| **Save won't resume** | Lanzado desde un directorio de trabajo diferente, o `.trail/run.json` se truncó a la mitad de la escritura | Confirme que está en la carpeta donde comenzó la partida (las partidas guardadas se encuentran en `.trail/run.json`). Si está dañado, el motor pone en cuarentena `.trail/run.json.corrupt-<timestamp>` antes de rechazarlo; recupérese de esa copia de seguridad o comience una nueva partida desde una semilla. |

La primera partida narrada carga el modelo y puede tardar entre 10 y 30 segundos; eso es normal, no es un bloqueo. Detalles completos: [Manual de solución de problemas](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/troubleshooting/).

## Requisitos

- **PyPI (`pip install escape-the-valley`):** Python 3.11+ (más extras opcionales `[xrpl]` o `[voice]`)
- **Lanzador independiente / npm (`npx @mcptoolshop/escape-the-valley`):** Node.js 18+ (descarga el binario de lanzamiento GitHub precompilado con `xrpl-py` incluido; no se necesita instalación de Python, mientras que `--voice` requiere una instalación de `pip`)
- **Ollama** (opcional, narración de IA local)

## Seguridad

Sin telemetría. Sin cuentas. La narración del GM está activada de forma predeterminada (HTTP a Ollama local); pase `--gm-off` para desactivarla. XRPL está desactivado hasta `trail ledger enable` (solo Testnet). La voz es opcional (`--voice`). Consulte [SECURITY.md](SECURITY.md) para ver el modelo de amenazas completo.

## Licencia

MIT: ejecute `trail licenses` (o `trail --licenses`) para ver la licencia del juego y los avisos de dependencias de terceros (también adjuntos a cada GitHub Release, un archivo por plataforma: `THIRD_PARTY_NOTICES-<os>-<arch>.txt`).

Creado por <a href="https://mcp-tool-shop.github.io/">MCP Tool Shop</a>
