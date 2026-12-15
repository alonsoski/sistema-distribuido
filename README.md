# Prototipo de sistema distribuido con líder único sobre SeQUeNCe

Prototipo didáctico y sencillo escrito en Python. Simula cinco nodos que eligen
un único líder usando una versión simplificada del algoritmo Bully: gana el nodo
disponible con mayor identificador.

La simulación se construye con SeQUeNCe, un simulador de eventos discretos para
redes cuánticas. Por eso no hay sockets ni procesos independientes: los nodos son
entidades simuladas dentro de una única `Timeline`, se comunican mediante canales
clásicos con retardo configurable y el tiempo avanza en picosegundos simulados.

Todo el código está en un solo archivo: `nodo.py`.

## Requisitos

- Python 3.12 a 3.14.
- SeQUeNCe 1.3.1:

```powershell
pip install -r requirements.txt
```

## Cómo ejecutar

Desde la raíz del proyecto, con el entorno virtual del proyecto activado:

```powershell
python nodo.py
```

Si el entorno virtual no está activado, se puede usar directamente:

```powershell
.venv\Scripts\python.exe nodo.py
```

El programa ejecuta toda la simulación y termina sola; no deja procesos ni puertos
abiertos. La salida muestra los eventos con su tiempo simulado en milisegundos.

## Arquitectura

- Una `Timeline` con duración de 15 segundos simulados y tiempo en picosegundos.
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

## Escenario simulado

`main()` programa el siguiente escenario:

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

La lógica base del sistema está implementada y el escenario cubre inicio, elección,
caída del líder, segunda caída y recuperación. Queda pendiente la capa web
interactiva para visualizar y controlar la simulación en tiempo real.
