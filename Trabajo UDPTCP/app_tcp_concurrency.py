"""
app_tcp_concurrency.py - Servidor TCP concurrente de control (Trabajo integrador EOII)

Modelo "un hilo por cliente":
  - Hilo principal  -> run_application(): accept() y crea un hilo por cliente.
  - Hilo de atención -> client_handler_thread(conn, addr): lee líneas con
    makefile('r'), llama a evaluate_status() y responde el ACK con send_json().

evaluate_status() y send_json() NO son hilos: son funciones que se ejecutan
dentro del hilo que las llama. Los hilos no comparten datos: cada hilo de
atención trabaja solo con su socket y sus variables locales.


Interfaz obligatoria:
    clase MultithreadedTCPApp(port=5000, num_iter=360)
        .client_handler_thread(conn, addr)
        .run_application()
    función evaluate_status(trama)
Argumentos:
    --port, --num-iter, --self-test, --clients, --process-delay
"""

import argparse
import json
import random
import socket
import threading
import time
from datetime import datetime

HOST = "127.0.0.1"

# Umbrales de las reglas de control (apartado 2.1)
UMBRAL_TEMP = 40.0                                  # temp_motor > 40.0  -> ALARM_HIGH_TEMP (prioridad)
UMBRAL_BATERIA = 20.0                               # battery    < 20.0  -> ALARM_LOW_BATTERY

NORMAL = "NORMAL"                                   # estado normal (ninguna alarma)
ALARM_HIGH_TEMP = "ALARM_HIGH_TEMP"                 # estado de alarma por temperatura alta del motor
ALARM_LOW_BATTERY = "ALARM_LOW_BATTERY"             # estado de alarma por batería baja


# ---------------------------------------------------------------------------
# Funciones (se ejecutan dentro del hilo que las llama)
# ---------------------------------------------------------------------------
def evaluate_status(trama):
    """Aplica las dos reglas de control y devuelve el server_status:
       temp_motor > 40.0 -> ALARM_HIGH_TEMP (tiene prioridad)
       battery    < 20.0 -> ALARM_LOW_BATTERY
       en otro caso      -> NORMAL"""
    temp_motor = float(trama.get("temp_motor", 0.0))                # temperatura del motor (por defecto 0.0)
    battery = float(trama.get("battery", 100.0))                    # nivel de batería (por defecto 100.0)
    if temp_motor > UMBRAL_TEMP:
        return ALARM_HIGH_TEMP
    if battery < UMBRAL_BATERIA:
        return ALARM_LOW_BATTERY
    return NORMAL


def send_json(conn, datos):
    """Envía un diccionario como JSON terminado en '\\n' por el socket conn."""
    conn.sendall((json.dumps(datos) + "\n").encode("utf-8"))


def hora():
    """Hora actual con milisegundos, para ver en consola la concurrencia."""
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


# ---------------------------------------------------------------------------
# Servidor concurrente
# ---------------------------------------------------------------------------
class MultithreadedTCPApp:
    """Servidor TCP de control: un hilo de atención por cliente conectado."""

    # También accesible como método: app.evaluate_status(trama)
    evaluate_status = staticmethod(evaluate_status)                                             # permite llamar a evaluate_status() como método de la clase

    def __init__(self, port=5000, num_iter=360, process_delay=0.0):
        self.port = port                                                                        # puerto TCP de escucha
        self.num_iter = num_iter                                                                # máx. tramas atendidas por cliente (0 = sin fin)
        self.process_delay = process_delay                                                      # segundos de procesado simulado por trama
        self.listo = threading.Event()                                                          # se activa cuando el servidor ya escucha
        self.parar = threading.Event()                                                          # permite detener run_application() desde fuera

    def client_handler_thread(self, conn, addr):
        """Hilo de atención: lee el socket de SU cliente línea a línea,
        evalúa cada trama y responde un ACK (o NACK) por ese mismo socket."""
        nombre = threading.current_thread().name                                                # nombre del hilo (Atencion-1, Atencion-2, ...)
        print(f"[TCP {hora()}] {nombre}: cliente conectado {addr}")
        atendidas = 0                                                                           # contador de tramas atendidas por este hilo
        conn.settimeout(None)                                                                   # socket en modo bloqueante (requisito de makefile)
        try:
            # Cerrar el fichero no cierra el socket: se cierran los dos con 'with'
            with conn, conn.makefile("r", encoding="utf-8") as lector:
                for linea in lector:                                                            # una iteración por línea completa
                    linea = linea.strip()                                                       # elimina espacios y '\n' al principio y al final
                    if not linea:
                        continue
                    try:
                        trama = json.loads(linea)                                               # convierte la línea JSON en un diccionario
                        if not isinstance(trama, dict):
                            raise ValueError("la trama no es un objeto JSON")
                        server_status = evaluate_status(trama)                                  # evalúa las reglas de control y devuelve el estado del servidor
                    except (ValueError, TypeError):
                        send_json(conn, {"status": "NACK", "reason": "INVALID_JSON"})           # responde NACK si la línea no es un JSON válido
                        print(f"[TCP {hora()}] {nombre}: NACK (línea no JSON): {linea[:60]}")
                    else:
                        if self.process_delay > 0:
                            time.sleep(self.process_delay)   # procesado simulado
                        ack = {"status": "ACK",                                                 # responde ACK con el estado del servidor
                               "robot_id": trama.get("robot_id"),
                               "seq": trama.get("seq"),
                               "server_status": server_status}
                        send_json(conn, ack)                                                    # responde ACK con el estado del servidor
                        print(f"[TCP {hora()}] {nombre}: seq={trama.get('seq')} "
                              f"temp={trama.get('temp_motor')} bat={trama.get('battery')} "
                              f"-> ACK {server_status}")
                    atendidas += 1
                    if self.num_iter and atendidas >= self.num_iter:
                        print(f"[TCP {hora()}] {nombre}: alcanzado num_iter={self.num_iter}")
                        break
        except (ConnectionError, OSError) as err:
            print(f"[TCP {hora()}] {nombre}: error de conexión con {addr}: {err}")
        print(f"[TCP {hora()}] {nombre}: cliente {addr} desconectado "
              f"({atendidas} tramas atendidas)")

    def run_application(self):
        """Hilo principal: escucha con accept() y, por cada cliente,
        crea y arranca un hilo de atención. No lee ni escribe tramas."""
        servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)                        # crea el socket TCP de escucha
        servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)                      # permite reusar la dirección y puerto tras Ctrl+C
        servidor.bind((HOST, self.port))                                                    # vincula el socket a la dirección y puerto
        servidor.listen()                                                                   # pone el socket en modo escucha (acepta conexiones entrantes)
        servidor.settimeout(1.0)                                                            # solo el socket de escucha: permite parar con Ctrl+C
        self.listo.set()                                                                    # marca que el servidor ya está escuchando (para pruebas internas)
        print(f"[TCP] Servidor de control escuchando en {HOST}:{self.port} "
              f"(num_iter por cliente = {self.num_iter if self.num_iter else 'sin fin'})")
        num_cliente = 0                                                                     # contador de clientes atendidos (para nombrar los hilos)
        try:
            while not self.parar.is_set():
                try:
                    conn, addr = servidor.accept()
                except socket.timeout:
                    continue
                num_cliente += 1                                                            # contador de clientes atendidos (para nombrar los hilos)
                hilo = threading.Thread(target=self.client_handler_thread,                  # crea un hilo de atención para el cliente
                                        args=(conn, addr),
                                        name=f"Atencion-{num_cliente}",
                                        daemon=True)
                hilo.start()                                                                # arranca el hilo de atención (el hilo principal sigue escuchando)
        except KeyboardInterrupt:
            print("\n[TCP] Interrumpido por el usuario")
        finally:
            servidor.close()
            print("[TCP] Servidor detenido")


# ---------------------------------------------------------------------------
# Autoprueba (--self-test): clientes internos sin necesidad del bridge
# ---------------------------------------------------------------------------
def self_test_client(port, id_cliente, num_tramas):
    """Cliente de prueba: envía num_tramas tramas sintéticas (terminadas en '\\n')
    y espera el ACK de cada una. Devuelve la lista de respuestas."""
    respuestas = []                                                                         # lista de respuestas recibidas del servidor
    with socket.create_connection((HOST, port)) as sock, \
            sock.makefile("r", encoding="utf-8") as lector:
        for seq in range(1, num_tramas + 1):
            trama = {"robot_id": f"TEST_CLIENT_{id_cliente}", "seq": seq,                   # genera una trama sintética con datos aleatorios
                     "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                     "pos_x": round(random.uniform(0, 20), 2),
                     "pos_y": round(random.uniform(0, 10), 2),
                     "battery": round(random.uniform(10, 100), 2),
                     "temp_motor": round(random.uniform(30, 45), 2),
                     "status": "MOVING"}
            t0 = time.time()                                                                # marca de tiempo antes de enviar la trama (para medir el tiempo de respuesta)
            sock.sendall((json.dumps(trama) + "\n").encode("utf-8"))                        # envía la trama como JSON terminada en '\n'
            respuesta = json.loads(lector.readline())                                       # lee la respuesta del servidor (ACK o NACK) y la convierte en diccionario
            respuestas.append(respuesta)                                                    # añade la respuesta a la lista de respuestas
            print(f"[CLIENTE {id_cliente} {hora()}] seq={seq} -> "
                  f"{respuesta.get('server_status')} ({time.time() - t0:.2f} s)")
    return respuestas


def run_self_test(port, num_iter, clients, process_delay):
    """Arranca el servidor en un hilo y lanza `clients` clientes a la vez."""
    app = MultithreadedTCPApp(port=port, num_iter=num_iter, process_delay=process_delay)            # crea la instancia del servidor TCP
    hilo_servidor = threading.Thread(target=app.run_application, name="Principal", daemon=True)     # crea un hilo para ejecutar el servidor TCP
    hilo_servidor.start()                                                                           # arranca el hilo del servidor TCP
    app.listo.wait(5)                                                                               # espera hasta 5 s a que el servidor esté listo (aceptando conexiones)

    num_tramas = num_iter if num_iter > 0 else 5                                                    # número de tramas por cliente (si num_iter=0, se envían 5 tramas de prueba)
    t0 = time.time()                                                                                # marca de tiempo antes de lanzar los clientes (para medir el tiempo total de la autoprueba)
    hilos = [threading.Thread(target=self_test_client, args=(port, i, num_tramas))
             for i in range(1, clients + 1)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    print(f"[SELF-TEST] {clients} clientes x {num_tramas} tramas en "
          f"{time.time() - t0:.2f} s (process_delay={process_delay} s)")
    app.parar.set()                                                                                # marca que el servidor debe parar (para salir de run_application())
    hilo_servidor.join(3)                                                                          # espera hasta 3 s a que el hilo del servidor termine (si no, se cierra al salir del main)


def main():
    parser = argparse.ArgumentParser(description="Servidor TCP concurrente de control (EOII)")      # parser de argumentos de línea de comandos
    parser.add_argument("--port", type=int, default=5000, help="Puerto TCP de escucha")             # puerto TCP de escucha
    parser.add_argument("--num-iter", type=int, default=360,                                        # número de tramas atendidas por cliente (0 = sin fin)
                        help="Tramas por cliente (0 = sin fin)")
    parser.add_argument("--self-test", action="store_true",                                         # lanza clientes internos de prueba (sin bridge)
                        help="Lanza clientes internos de prueba (sin bridge)")
    parser.add_argument("--clients", type=int, default=1,                                           # número de clientes de prueba a la vez (con --self-test)
                        help="Número de clientes de prueba a la vez (con --self-test)")            
    parser.add_argument("--process-delay", type=float, default=0.0,                                 # segundos de procesado simulado por trama (con --self-test)
                        help="Segundos de procesado simulado por trama")
    args = parser.parse_args()                                                                      # ejecuta el servidor TCP con los argumentos de línea de comandos

    if args.self_test:                                                                              # lanza clientes internos de prueba (sin bridge)
        run_self_test(args.port, args.num_iter, args.clients, args.process_delay)
    else:
        app = MultithreadedTCPApp(port=args.port, num_iter=args.num_iter,
                                  process_delay=args.process_delay)
        app.run_application()


if __name__ == "__main__":
    main()
