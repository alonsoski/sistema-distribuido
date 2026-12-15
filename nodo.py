from enum import Enum

import sequence as sq

SEGUNDO = 1_000_000_000_000
MILISEGUNDO = 1_000_000_000

NOMBRES = ["nodo1", "nodo2", "nodo3", "nodo4", "nodo5"]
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


class TipoMensaje(Enum):
    ELECCION = 1
    OK = 2
    LIDER = 3
    LATIDO = 4


def id_de(nombre):
    return int(nombre.removeprefix("nodo"))


class ProtocoloNodo(sq.Protocol):
    def __init__(self, owner, nombre, id_nodo, notificador=None):
        super().__init__(owner, nombre)
        self.id = id_nodo
        self.lider = None
        self.es_lider = False
        self.en_eleccion = False
        self.ultimo_latido = owner.timeline.now()
        self.inicio = owner.timeline.now()
        self.activo = True
        self.num_eleccion = 0
        self.notificador = notificador

    def log(self, texto, categoria="SISTEMA"):
        ahora_ms = self.owner.timeline.now() // MILISEGUNDO
        print(f"[{ahora_ms} ms] [{self.owner.name}] {texto}", flush=True)
        if self.notificador:
            self.notificador(
                {
                    "tipo": "log",
                    "time_ms": ahora_ms,
                    "node": self.owner.name,
                    "node_id": self.id,
                    "categoria": categoria,
                    "mensaje": texto,
                }
            )

    def enviar(self, destino, tipo, datos=None):
        mensaje = sq.Message(tipo, self.name)
        mensaje.payload = datos
        self.owner.send_message(destino, mensaje)
        self.log(f"Envie {tipo.name} a {destino}", tipo.name)
        if self.notificador:
            self.notificador(
                {
                    "tipo": "mensaje",
                    "from": self.id,
                    "to": id_de(destino),
                    "mensaje": tipo.name,
                    "time_ms": self.owner.timeline.now() // MILISEGUNDO,
                }
            )

    def iniciar(self):
        self.inicio = self.owner.timeline.now()
        self.ultimo_latido = self.inicio
        self.log("Nodo iniciado")
        self.programar_revision()

    def programar_revision(self):
        self.owner.timeline.schedule(
            sq.Event(
                self.owner.timeline.now() + INTERVALO_REVISION,
                sq.Process(self, "revisar_lider", []),
            )
        )

    def revisar_lider(self):
        if not self.activo:
            return
        ahora = self.owner.timeline.now()
        iniciar = False
        if not self.es_lider and not self.en_eleccion:
            if self.lider is None:
                if ahora - self.inicio >= TIEMPO_INICIO:
                    iniciar = True
            elif ahora - self.ultimo_latido > TIEMPO_FALLO:
                self.log(
                    f"No recibo latidos del lider {self.lider}; sospecho fallo",
                    "Fallos",
                )
                self.lider = None
                iniciar = True
        if iniciar:
            self.iniciar_eleccion()
        self.programar_revision()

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

        self.log("Inicio eleccion; consulto a los nodos superiores", "ELECCION")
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
            self.log(f"El nodo {self.lider} fue anunciado como lider; cedo", "LIDER")
            return
        self.proclamar_lider()

    def reintentar_eleccion(self, token):
        if token != self.num_eleccion or not self.en_eleccion or not self.activo:
            return
        if self.lider is not None and self.lider > self.id:
            self.en_eleccion = False
            return
        self.en_eleccion = False
        self.log("No llego LIDER; reintento eleccion", "ELECCION")
        self.iniciar_eleccion()

    def proclamar_lider(self):
        if self.es_lider:
            return
        self.es_lider = True
        self.lider = self.id
        self.ultimo_latido = self.owner.timeline.now()
        self.en_eleccion = False
        self.log("No hubo respuesta de nodos superiores: soy el nuevo lider", "LIDER")
        for destino in NOMBRES:
            if destino != self.owner.name:
                self.enviar(destino, TipoMensaje.LIDER, {"lider": self.id})
        self.programar_latido()

    def programar_latido(self):
        self.owner.timeline.schedule(
            sq.Event(
                self.owner.timeline.now() + INTERVALO_LATIDO,
                sq.Process(self, "enviar_latido", []),
            )
        )

    def enviar_latido(self):
        if not self.activo or not self.es_lider:
            return
        for destino in NOMBRES:
            if destino != self.owner.name:
                self.enviar(destino, TipoMensaje.LATIDO, {"lider": self.id})
        self.programar_latido()

    def aceptar_lider(self, lider, por_latido=False):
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
                    self.log(f"El nodo {lider} asumio el liderazgo; cedo", "LIDER")
                elif por_latido:
                    self.log(f"Lider actualizado por latido: nodo {lider}", "LIDER")
                else:
                    self.log(f"Nuevo lider: nodo {lider}", "LIDER")
        elif not por_latido:
            self.log(f"Anuncio de lider {lider} ignorado", "LIDER")

    def received_message(self, src, msg):
        if not self.activo:
            return True
        emisor = id_de(src)
        self.log(f"Recibi {msg.msg_type.name} del nodo {emisor}", msg.msg_type.name)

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
                token = self.num_eleccion
                self.log("Recibi OK de un nodo superior; espero al nuevo lider", "OK")
                self.owner.timeline.schedule(
                    sq.Event(
                        self.owner.timeline.now() + TIEMPO_ESPERA_OK,
                        sq.Process(self, "reintentar_eleccion", [token]),
                    )
                )

        elif msg.msg_type == TipoMensaje.LIDER:
            lider = msg.payload.get("lider") if isinstance(msg.payload, dict) else None
            if lider != emisor:
                return True
            self.aceptar_lider(lider)

        elif msg.msg_type == TipoMensaje.LATIDO:
            lider = msg.payload.get("lider") if isinstance(msg.payload, dict) else None
            if lider != emisor:
                return True
            self.aceptar_lider(lider, por_latido=True)

        return True

    def caer(self):
        if not self.activo:
            return
        self.activo = False
        self.es_lider = False
        self.en_eleccion = False
        self.num_eleccion += 1
        self.log("Nodo fuera de servicio", "Fallos")

    def recuperar(self):
        if self.activo:
            return
        ahora = self.owner.timeline.now()
        self.activo = True
        self.lider = None
        self.es_lider = False
        self.en_eleccion = False
        self.ultimo_latido = ahora
        self.inicio = ahora
        self.num_eleccion += 1
        self.log("Nodo recuperado", "Fallos")
        self.programar_revision()


def crear_red(duracion=DURACION_SIMULACION):
    timeline = sq.Timeline(stop_time=duracion)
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


def crear_simulacion(notificador=None, duracion=DURACION_SIMULACION):
    timeline, nodos = crear_red(duracion)
    protocolos = {}
    for id_nodo, nombre in enumerate(NOMBRES, start=1):
        protocolo = ProtocoloNodo(nodos[nombre], "bully", id_nodo, notificador)
        nodos[nombre].protocols.append(protocolo)
        protocolos[nombre] = protocolo
        timeline.schedule(sq.Event(0, sq.Process(protocolo, "iniciar", [])))
    return timeline, nodos, protocolos


def estado_simulacion(timeline, protocolos):
    nodos = {}
    for nombre, protocolo in protocolos.items():
        nodos[str(protocolo.id)] = {
            "id": protocolo.id,
            "name": nombre,
            "activo": protocolo.activo,
            "es_lider": protocolo.es_lider,
            "lider": protocolo.lider,
            "en_eleccion": protocolo.en_eleccion,
            "inicio_ms": protocolo.inicio / MILISEGUNDO,
            "ultimo_latido_ms": protocolo.ultimo_latido / MILISEGUNDO,
        }
    lideres = [
        protocolo.id
        for protocolo in protocolos.values()
        if protocolo.activo and protocolo.es_lider
    ]
    return {
        "time_ms": timeline.now() / MILISEGUNDO,
        "nodos": nodos,
        "lider": lideres[0] if lideres else None,
        "eleccion_en_curso": any(
            protocolo.activo and protocolo.en_eleccion
            for protocolo in protocolos.values()
        ),
    }


def main():
    timeline, nodos, protocolos = crear_simulacion()

    timeline.schedule(
        sq.Event(
            MOMENTO_CAIDA_NODO5,
            sq.Process(protocolos["nodo5"], "caer", []),
        )
    )
    timeline.schedule(
        sq.Event(
            MOMENTO_CAIDA_NODO4,
            sq.Process(protocolos["nodo4"], "caer", []),
        )
    )
    timeline.schedule(
        sq.Event(
            MOMENTO_RECUPERACION_NODO5,
            sq.Process(protocolos["nodo5"], "recuperar", []),
        )
    )

    timeline.init()
    timeline.run()


if __name__ == "__main__":
    main()
