# Prototipo de sistema distribuido con líder único sobre SeQUeNCe

Prototipo didáctico y sencillo escrito en Python. Simula cinco nodos que eligen
un único líder usando una versión simplificada del algoritmo Bully: gana el nodo
disponible con mayor identificador.

La simulación se construye con SeQUeNCe, un simulador de eventos discretos para
redes cuánticas. Los nodos son entidades simuladas dentro de una única `Timeline`,
se comunican entre sí mediante canales clásicos con retardo configurable y el tiempo
avanza en picosegundos simulados. La comunicación entre nodos no usa sockets TCP ni
procesos independientes; el WebSocket del modo web solo conecta el navegador con el
servidor.

El prototipo tiene dos formas de ejecución que comparten la misma lógica:
`nodo.py` contiene el protocolo y la construcción de la simulación; ejecutarlo
directamente corre un escenario fijo de consola, mientras que `servidor.py` usa esa
misma lógica para ofrecer una interfaz web interactiva.

Archivos principales:

- `nodo.py`: `ProtocoloNodo`, construcción de la red (`crear_simulacion`), estado
  (`estado_simulacion`) y escenario fijo de consola.
- `servidor.py`: backend FastAPI + WebSocket y controlador que avanza la timeline
  evento a evento en tiempo real.
- `vista.html` y `app.js`: interfaz web de la malla, inspector y consola de eventos.

## Requisitos

- Python 3.12 a 3.14.
- Dependencias de `requirements.txt` (SeQUeNCe 1.3.1, FastAPI y Uvicorn):

```powershell
pip install -r requirements.txt
```

## Cómo ejecutar

### Modo consola (escenario fijo)

Desde la raíz del proyecto, con el entorno virtual del proyecto activado:

```powershell
python nodo.py
```

Si el entorno virtual no está activado, se puede usar directamente:

```powershell
.venv\Scripts\python.exe nodo.py
```

Este modo crea la simulación, programa el escenario fijo que se describe más abajo,
ejecuta la timeline completa y termina sola; no deja procesos ni puertos abiertos.
La salida muestra los eventos con su tiempo simulado en milisegundos.

### Modo web interactivo

```powershell
.venv\Scripts\python.exe servidor.py
```

Luego abrir `http://127.0.0.1:8000` en el navegador. La simulación comienza cuando
se conecta el primer cliente y avanza en tiempo real según la velocidad elegida
(0.5x, 1x o 2x).

En la interfaz se puede:

- Ver la malla completa de 5 nodos y los 20 canales clásicos.
- Hacer caer o levantar cualquier nodo desde su tarjeta o desde el inspector.
- Si cae el líder, observar la detección de fallo y la elección del nuevo líder.
- Ver en la consola de eventos los mismos registros que se imprimen en la consola
  del IDE, filtrados por tipo (`ELECCION`, `OK`, `LIDER`, `LATIDO`, `Fallos`,
  `SISTEMA`).
- Pausar, reanudar, cambiar la velocidad y reiniciar la simulación.

El backend no usa el escenario de caídas fijas: las caídas y recuperaciones ocurren
solo cuando el usuario las provoca.

## Arquitectura

- Una `Timeline` con tiempo simulado en picosegundos. En el escenario de consola
  dura 15 segundos simulados; en el modo web se crea con una duración amplia y se
  avanza evento a evento desde `servidor.py`.
- Cinco nodos simulados: `nodo1` a `nodo5`, con IDs numéricos 1 a 5.
- Veinte `ClassicalChannel` unidireccionales (malla completa: dos por cada par de
  nodos), con distancia de 1000 m y retardo de 1 ms.
- Un `ProtocoloNodo` asociado a cada nodo, con su estado:
  `id`, `lider`, `es_lider`, `en_eleccion`, `ultimo_latido`, `inicio`,
  `activo` y `num_eleccion`.
- Mensajes `Message` con tipo `TipoMensaje` y `payload` cuando se requiere
  (por ejemplo, el ID del líder en `LIDER` y `LATIDO`).
- Temporizadores y tareas periódicas implementados como `Event`/`Process`
  programados en la timeline.
- `crear_simulacion()` permite construir la red sin programar caídas fijas y
  acepta un notificador de eventos; el servidor lo usa para emitir logs y mensajes
  por WebSocket.
- El controlador de `servidor.py` reemplaza a `timeline.run()`: toma el siguiente
  evento válido, espera el tiempo real correspondiente según la velocidad, ejecuta
  el proceso y emite el estado actualizado. Entre eventos atiende comandos del
  usuario (`caer`, `recuperar`, `pausar`, `reanudar`, `velocidad`, `reiniciar`).

## Mensajes

- `ELECCION`: un nodo consulta a los nodos de mayor ID.
- `OK`: un nodo superior responde que está disponible.
- `LIDER`: anuncia quién es el líder.
- `LATIDO`: heartbeat periódico del líder.

## Funcionamiento

1. Al iniciar, cada nodo revisa periódicamente si conoce líder. Si tras
   `TIEMPO_INICIO` no conoce ninguno, inicia una elección.
2. Envía `ELECCION` a los nodos con ID mayor y programa un timeout de espera.
3. Si un nodo superior recibe `ELECCION`, responde `OK` y, si corresponde, inicia
   su propia elección.
4. Si el iniciador no recibe `OK` dentro de `TIEMPO_ESPERA_OK`, se proclama líder
   y envía `LIDER` a todos los demás.
5. Si un nodo recibe `OK` de un superior, espera el anuncio `LIDER`; si no llega a
   tiempo, reintenta la elección.
6. El líder envía `LATIDO` cada `INTERVALO_LATIDO`.
7. Si un seguidor pasa `TIEMPO_FALLO` sin recibir latidos del líder, sospecha que
   falló e inicia una nueva elección.
8. `caer()` y `recuperar()` simulan la caída y el reinicio de un nodo sin
   terminar procesos reales.

## Escenario simulado de consola

El `main()` de `nodo.py` programa el siguiente escenario fijo (solo aplica al modo
consola; en el modo web las caídas las controla el usuario):

| Tiempo simulado | Evento |
|---|---|
| 0 ms | Arrancan los cinco nodos |
| 1500 ms | Elección inicial: `nodo5` se proclama líder |
| 1501 ms | Los demás nodos aceptan a `nodo5` como líder |
| 3000 ms | Cae `nodo5` |
| 5250 ms | Los seguidores sospechan fallo del líder |
| 6250 ms | `nodo4` se proclama nuevo líder |
| 6500 ms | Cae `nodo4` |
| 8500 ms | Los seguidores sospechan fallo del líder |
| 9500 ms | `nodo3` se proclama nuevo líder |
| 11000 ms | Se recupera `nodo5` |
| 12500 ms | `nodo5` retoma el liderazgo y `nodo3` cede |

Los tiempos de detección dependen de la revisión periódica cada 250 ms y del
orden determinista de los eventos en la timeline.

## Parámetros configurables

Al inicio de `nodo.py` se pueden ajustar:

```python
SEGUNDO = 1_000_000_000_000
MILISEGUNDO = 1_000_000_000

RETARDO_CANAL = MILISEGUNDO
DURACION_SIMULACION = 15 * SEGUNDO

INTERVALO_LATIDO = 500 * MILISEGUNDO
INTERVALO_REVISION = 250 * MILISEGUNDO
TIEMPO_ESPERA_OK = 1000 * MILISEGUNDO
TIEMPO_INICIO = 1500 * MILISEGUNDO
TIEMPO_FALLO = 2000 * MILISEGUNDO

MOMENTO_CAIDA_NODO5 = 3 * SEGUNDO
MOMENTO_CAIDA_NODO4 = 6500 * MILISEGUNDO
MOMENTO_RECUPERACION_NODO5 = 11 * SEGUNDO
```

## Estado

La lógica base del sistema está implementada y el escenario de consola cubre
inicio, elección, caída del líder, segunda caída y recuperación. La interfaz web
interactiva permite visualizar la malla, tumbar y recuperar nodos en tiempo real y
ver la elección resultante cuando cae el líder.
