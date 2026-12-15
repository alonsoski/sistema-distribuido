import json
import socket
import sys
import threading

# Direcciones locales de los cinco nodos.
NODOS = {1: 7001, 2: 7002, 3: 7003, 4: 7004, 5: 7005}
HOST = "127.0.0.1"
TIMEOUT_TCP = 0.3


class Nodo:
    def __init__(self, id_nodo):
        self.id = id_nodo

    def log(self, texto):
        print(f"[Nodo {self.id}] {texto}", flush=True)

    def enviar(self, destino, datos):
        mensaje = dict(datos)
        mensaje["emisor"] = self.id
        try:
            with socket.create_connection(
                (HOST, NODOS[destino]), timeout=TIMEOUT_TCP
            ) as conexion:
                conexion.sendall((json.dumps(mensaje) + "\n").encode("utf-8"))
            return True
        except OSError:
            return False

    def procesar(self, mensaje):
        emisor = mensaje.get("emisor")
        if not isinstance(emisor, int) or emisor == self.id:
            return
        self.log(f"Recibi {mensaje.get('tipo')} del nodo {emisor}")

    def atender_conexion(self, conexion):
        try:
            with conexion:
                conexion.settimeout(1.0)
                archivo = conexion.makefile("r", encoding="utf-8")
                linea = archivo.readline()
                if not linea:
                    return
                mensaje = json.loads(linea)
                if isinstance(mensaje, dict):
                    self.procesar(mensaje)
        except (OSError, ValueError):
            pass

    def escuchar(self):
        servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        servidor.bind((HOST, NODOS[self.id]))
        servidor.listen(10)
        servidor.settimeout(0.5)
        self.log(f"Escuchando en {HOST}:{NODOS[self.id]}")
        try:
            while True:
                try:
                    conexion, _ = servidor.accept()
                except socket.timeout:
                    continue
                threading.Thread(
                    target=self.atender_conexion, args=(conexion,), daemon=True
                ).start()
        except KeyboardInterrupt:
            self.log("Nodo detenido")
        finally:
            servidor.close()


def main():
    if len(sys.argv) != 2 or not sys.argv[1].isdigit() or int(sys.argv[1]) not in NODOS:
        print("Uso: python nodo.py <id>   (id entre 1 y 5)")
        raise SystemExit(1)
    Nodo(int(sys.argv[1])).escuchar()


if __name__ == "__main__":
    main()
