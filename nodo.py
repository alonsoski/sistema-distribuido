from enum import Enum

import sequence as sq

SEGUNDO = 1_000_000_000_000
MILISEGUNDO = 1_000_000_000

NOMBRES = ["nodo1", "nodo2", "nodo3", "nodo4", "nodo5"]
RETARDO_CANAL = MILISEGUNDO
DURACION_SIMULACION = 10 * SEGUNDO


class TipoMensaje(Enum):
    HOLA = 1


class ProtocoloNodo(sq.Protocol):
    def __init__(self, owner, nombre):
        super().__init__(owner, nombre)

    def enviar(self, destino, tipo):
        mensaje = sq.Message(tipo, self.name)
        self.owner.send_message(destino, mensaje)
        self.log(f"Envie {tipo.name} a {destino}")

    def received_message(self, src, msg):
        self.log(f"Recibi {msg.msg_type.name} de {src}")
        return True

    def iniciar(self):
        self.log("Nodo iniciado")

    def log(self, texto):
        ahora_ms = self.owner.timeline.now() // MILISEGUNDO
        print(f"[{ahora_ms} ms] [{self.owner.name}] {texto}", flush=True)


def crear_red():
    timeline = sq.Timeline(stop_time=DURACION_SIMULACION)
    timeline.show_progress = False
    nodos = {nombre: sq.Node(nombre, timeline) for nombre in NOMBRES}
    for origen in NOMBRES:
        for destino in NOMBRES:
            if origen == destino:
                continue
            canal = sq.ClassicalChannel(
                f"cc.{origen}.{destino}",
                timeline,
                distance=1000,
                delay=RETARDO_CANAL,
            )
            canal.set_ends(nodos[origen], destino)
    return timeline, nodos


def main():
    timeline, nodos = crear_red()
    protocolos = {}
    for nombre, nodo in nodos.items():
        protocolo = ProtocoloNodo(nodo, "bully")
        nodo.protocols.append(protocolo)
        protocolos[nombre] = protocolo

    for protocolo in protocolos.values():
        timeline.schedule(sq.Event(0, sq.Process(protocolo, "iniciar", [])))
    timeline.schedule(
        sq.Event(
            0,
            sq.Process(
                protocolos["nodo1"],
                "enviar",
                ["nodo2", TipoMensaje.HOLA],
            ),
        )
    )

    timeline.init()
    timeline.run()


if __name__ == "__main__":
    main()
