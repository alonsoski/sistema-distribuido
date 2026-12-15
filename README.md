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

El programa ejecuta toda la simulación y termina. Por ahora crea la red, programa
el arranque de los cinco nodos y muestra sus mensajes de inicio:

```text
[0 ms] [nodo1] Nodo iniciado
[0 ms] [nodo2] Nodo iniciado
[0 ms] [nodo3] Nodo iniciado
[0 ms] [nodo4] Nodo iniciado
[0 ms] [nodo5] Nodo iniciado
```

## Arquitectura actual

- Una `Timeline` con tiempo simulado en picosegundos.
- Cinco nodos simulados: `nodo1` a `nodo5`.
- Veinte `ClassicalChannel` unidireccionales (malla completa: dos por cada par de
  nodos) con retardo de 1 ms.
- Un `ProtocoloNodo` asociado a cada nodo.

## Mensajes y funcionamiento previstos

Los mensajes serán objetos `Message` de SeQUeNCe con estos tipos:

- `ELECCION`: un nodo consulta a los nodos de mayor ID.
- `OK`: un nodo superior responde que está disponible.
- `LIDER`: anuncia quién es el líder.
- `LATIDO`: heartbeat periódico del líder.

Comportamiento del algoritmo:

1. Si un nodo no conoce líder tras `TIEMPO_INICIO`, inicia una elección.
2. Envía `ELECCION` a los nodos con ID mayor.
3. Si un nodo superior recibe `ELECCION`, responde `OK` y, si corresponde, inicia
   su propia elección.
4. Si el iniciador no recibe `OK` dentro de `TIEMPO_ESPERA_OK`, se proclama líder y
   envía `LIDER` a todos.
5. El líder envía `LATIDO` cada `INTERVALO_LATIDO`.
6. Si un seguidor pasa `TIEMPO_FALLO` sin recibir latidos del líder, sospecha que
   falló e inicia una nueva elección.

## Pruebas previstas

- **Inicio:** los cinco nodos arrancan y el nodo 5 se proclama líder.
- **Caída del líder:** se simula la caída del nodo 5 y el nodo 4 pasa a ser líder.
- **Otra caída:** se simula la caída del nodo 4 y el nodo 3 pasa a ser líder.
- **Recuperación:** el nodo 5 vuelve y retoma el liderazgo por tener el mayor ID.

## Estado

Base de simulación implementada: red de nodos con canales clásicos y arranque de
la timeline. La mensajería y el protocolo de elección se incorporan en los
siguientes pasos.
