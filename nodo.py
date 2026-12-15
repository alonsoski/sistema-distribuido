from enum import Enum

import sequence as sq

SEGUNDO = 1_000_000_000_000
MILISEGUNDO = 1_000_000_000

NOMBRES = ["nodo1", "nodo2", "nodo3", "nodo4", "nodo5"]
RETARDO_CANAL = MILISEGUNDO
DURACION_SIMULACION = 10 * SEGUNDO

TIEMPO_ESPERA_OK = 1000 * MILISEGUNDO
TIEMPO_INICIO = 1500 * MILISEGUNDO
TIEMPO_FALLO = 2000 * MILISEGUNDO


class TipoMensaje(Enum):
    ELECCION = 1
    OK = 2
    LIDER = 3


def id_de(nombre):
    return int(nombre.removeprefix("nodo"))


class ProtocoloNodo(sq.Protocol):
    def __init__(self, owner, nombre, id_nodo):
        super().__init__(owner, nombre)
        self.id = id_nodo
        self.lider = None
        self.es_lider = False
        self.en_eleccion = False
        self.ultimo_latido = owner.timeline.now()
        self.inicio = owner.timeline.now()
        self.activo = True
        self.num_eleccion = 0

    def log(self, texto):
        ahora_ms = self.owner.timeline.now() // MILISEGUNDO
        print(f"[{ahora_ms} ms] [{self.owner.name}] {texto}", flush=True)

    def enviar(self, destino, tipo, datos=None):
        mensaje = sq.Message(tipo, self.name)
        mensaje.payload = datos
        self.owner.send_message(destino, mensaje)
        self.log(f"Envie {tipo.name} a {destino}")

    def iniciar(self):
        self.inicio = self.owner.timeline.now()
        self.ultimo_latido = self.inicio
        self.log("Nodo iniciado")
        self.owner.timeline.schedule(
            sq.Event(
                self.inicio + TIEMPO_INICIO,
                sq.Process(self, "revisar_inicio", []),
            )
        )

    def revisar_inicio(self):
        if not self.activo or self.es_lider or self.en_eleccion:
            return
        if self.lider is None:
            self.iniciar_eleccion()

    def iniciar_eleccion(self):
        if not self.activo or self.en_eleccion or self.es_lider:
            return
        ahora = self.owner.timeline.now()
        if (
            self.lider is not None
            and self.lider > self.id
            and ahora - self.ultimo_latido <= TIEMPO_FALLO
        ):
            return

        self.en_eleccion = True
        self.num_eleccion += 1
        token = self.num_eleccion
        superiores = [n for n in NOMBRES if id_de(n) > self.id]

        self.log("Inicio eleccion; consulto a los nodos superiores")
        for destino in superiores:
            self.enviar(destino, TipoMensaje.ELECCION)

        if superiores:
            self.owner.timeline.schedule(
                sq.Event(
                    ahora + TIEMPO_ESPERA_OK,
                    sq.Process(self, "expirar_espera_ok", [token]),
                )
            )
        else:
            self.proclamar_lider()

    def expirar_espera_ok(self, token):
        if token != self.num_eleccion or not self.en_eleccion or not self.activo:
            return
        if self.lider is not None and self.lider > self.id:
            self.en_eleccion = False
            self.log(f"El nodo {self.lider} fue anunciado como lider; cedo")
            return
        self.proclamar_lider()

    def proclamar_lider(self):
        self.es_lider = True
        self.lider = self.id
        self.ultimo_latido = self.owner.timeline.now()
        self.en_eleccion = False
        self.log("No hubo respuesta de nodos superiores: soy el nuevo lider")
        for destino in NOMBRES:
            if destino != self.owner.name:
                self.enviar(destino, TipoMensaje.LIDER, {"lider": self.id})

    def received_message(self, src, msg):
        emisor = id_de(src)
        self.log(f"Recibi {msg.msg_type.name} del nodo {emisor}")
        if not self.activo:
            return True

        if msg.msg_type == TipoMensaje.ELECCION:
            if self.id > emisor:
                self.enviar(src, TipoMensaje.OK)
                if self.es_lider:
                    self.enviar(src, TipoMensaje.LIDER, {"lider": self.id})
                elif not self.en_eleccion:
                    vigente = (
                        self.lider is not None
                        and self.lider > self.id
                        and self.owner.timeline.now() - self.ultimo_latido <= TIEMPO_FALLO
                    )
                    if not vigente:
                        self.iniciar_eleccion()

        elif msg.msg_type == TipoMensaje.OK:
            if emisor > self.id and self.en_eleccion:
                self.num_eleccion += 1
                self.en_eleccion = False
                self.log("Recibi OK de un nodo superior; espero al nuevo lider")

        elif msg.msg_type == TipoMensaje.LIDER:
            lider = msg.payload.get("lider") if isinstance(msg.payload, dict) else None
            if lider != emisor:
                return True
            if lider >= self.id and (self.lider is None or lider >= self.lider):
                anterior = self.lider
                era_lider = self.es_lider
                self.lider = lider
                self.ultimo_latido = self.owner.timeline.now()
                if era_lider and lider > self.id:
                    self.es_lider = False
                if self.en_eleccion and lider > self.id:
                    self.num_eleccion += 1
                    self.en_eleccion = False
                if anterior != lider:
                    if era_lider and lider > self.id:
                        self.log(f"El nodo {lider} asumio el liderazgo; cedo")
                    else:
                        self.log(f"Nuevo lider: nodo {lider}")
            else:
                self.log(f"Anuncio de lider {lider} ignorado")

        return True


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
    for id_nodo, nombre in enumerate(NOMBRES, start=1):
        protocolo = ProtocoloNodo(nodos[nombre], "bully", id_nodo)
        nodos[nombre].protocols.append(protocolo)
        timeline.schedule(sq.Event(0, sq.Process(protocolo, "iniciar", [])))

    timeline.init()
    timeline.run()


if __name__ == "__main__":
    main()
