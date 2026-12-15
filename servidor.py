import asyncio
from collections import deque
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from nodo import (
    SEGUNDO,
    crear_simulacion,
    estado_simulacion,
)

DURACION_WEB = 3600 * SEGUNDO
MAX_LOGS = 500
BASE_DIR = Path(__file__).resolve().parent


class MotorSimulacion:
    def __init__(self):
        self.clientes = set()
        self.comandos = asyncio.Queue()
        self.historial_logs = deque(maxlen=MAX_LOGS)
        self.pausado = False
        self.velocidad = 1.0
        self.finalizado = False
        self.tarea = None
        self._crear_simulacion()

    def _crear_simulacion(self):
        self.timeline, self.nodos, self.protocolos = crear_simulacion(
            notificador=self._on_evento,
            duracion=DURACION_WEB,
        )
        self.timeline.init()
        self.finalizado = False

    def _on_evento(self, evento):
        if evento.get("tipo") == "log":
            self.historial_logs.append(evento)
        self.emitir(evento)

    def emitir(self, mensaje):
        for cola in list(self.clientes):
            cola.put_nowait(mensaje)

    def estado(self):
        estado = estado_simulacion(self.timeline, self.protocolos)
        estado.update(
            {
                "pausado": self.pausado,
                "velocidad": self.velocidad,
                "finalizado": self.finalizado,
            }
        )
        return estado

    def iniciar(self):
        if self.tarea is None or self.tarea.done():
            self.tarea = asyncio.create_task(self._loop())

    def registrar_cliente(self, cola):
        self.clientes.add(cola)
        self.iniciar()

    def quitar_cliente(self, cola):
        self.clientes.discard(cola)

    async def encolar_comando(self, comando):
        await self.comandos.put(comando)

    def _siguiente_evento(self):
        while len(self.timeline.events) > 0:
            evento = self.timeline.events.top()
            if evento.is_invalid():
                self.timeline.events.pop()
                continue
            if evento.time >= self.timeline.stop_time:
                return None
            return evento
        return None

    def _ejecutar_evento(self, evento):
        self.timeline.events.pop()
        if evento.is_invalid() or evento.time < self.timeline.time:
            return
        self.timeline.time = evento.time
        evento.process.run()
        self.timeline.run_counter += 1

    def _procesar_comando(self, comando):
        accion = comando.get("accion")
        if accion in ("caer", "recuperar"):
            nodo_id = comando.get("nodo")
            protocolo = self.protocolos.get(f"nodo{nodo_id}")
            if protocolo is not None:
                if accion == "caer":
                    protocolo.caer()
                else:
                    protocolo.recuperar()
        elif accion == "pausar":
            self.pausado = True
        elif accion == "reanudar":
            self.pausado = False
        elif accion == "velocidad":
            try:
                valor = float(comando.get("valor", 1))
            except (TypeError, ValueError):
                valor = 1.0
            if valor > 0:
                self.velocidad = max(0.25, min(valor, 8.0))
        elif accion == "reiniciar":
            self.historial_logs.clear()
            self.pausado = False
            self._crear_simulacion()
            self.emitir({"tipo": "reinicio", "estado": self.estado()})

    async def _loop(self):
        while True:
            while not self.comandos.empty():
                self._procesar_comando(self.comandos.get_nowait())
                self.emitir({"tipo": "estado", "estado": self.estado()})

            if self.pausado:
                comando = await self.comandos.get()
                self._procesar_comando(comando)
                self.emitir({"tipo": "estado", "estado": self.estado()})
                continue

            evento = self._siguiente_evento()
            if evento is None:
                self.finalizado = True
                self.emitir({"tipo": "estado", "estado": self.estado()})
                break

            espera_ps = max(0, evento.time - self.timeline.time)
            espera_s = (espera_ps / SEGUNDO) / self.velocidad
            if espera_s > 0:
                try:
                    comando = await asyncio.wait_for(
                        self.comandos.get(), timeout=espera_s
                    )
                except asyncio.TimeoutError:
                    pass
                else:
                    self._procesar_comando(comando)
                    self.emitir({"tipo": "estado", "estado": self.estado()})
                    continue

            self._ejecutar_evento(evento)
            self.emitir({"tipo": "estado", "estado": self.estado()})


app = FastAPI()
motor = MotorSimulacion()


@app.get("/")
async def vista():
    return FileResponse(BASE_DIR / "vista.html")


@app.get("/app.js")
async def script():
    return FileResponse(BASE_DIR / "app.js")


@app.get("/api/estado")
async def estado():
    return motor.estado()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    await websocket.send_json(
        {
            "tipo": "inicial",
            "estado": motor.estado(),
            "historial": list(motor.historial_logs),
        }
    )

    cola = asyncio.Queue()
    motor.registrar_cliente(cola)

    async def enviar_eventos():
        try:
            while True:
                mensaje = await cola.get()
                await websocket.send_json(mensaje)
        except (WebSocketDisconnect, RuntimeError, asyncio.CancelledError):
            pass

    tarea_envio = asyncio.create_task(enviar_eventos())
    try:
        while True:
            comando = await websocket.receive_json()
            if isinstance(comando, dict):
                await motor.encolar_comando(comando)
    except WebSocketDisconnect:
        pass
    except (RuntimeError, ValueError):
        pass
    finally:
        tarea_envio.cancel()
        motor.quitar_cliente(cola)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
