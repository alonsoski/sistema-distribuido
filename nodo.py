import socket
import sys

# Direcciones locales de los cinco nodos.
NODOS = {1: 7001, 2: 7002, 3: 7003, 4: 7004, 5: 7005}
HOST = "127.0.0.1"


class Nodo:
    def __init__(self, id_nodo):
        self.id = id_nodo

    def log(self, texto):
        print(f"[Nodo {self.id}] {texto}", flush=True)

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
                conexion.close()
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
