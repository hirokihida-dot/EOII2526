"""
app_udp_sensor.py - Sensor UDP del AGV (Trabajo integrador EOII)

Simula el robot ROBOT_AGV_01 y envía, cada `period` segundos, una trama JSON
por UDP a 127.0.0.1:<port> (por defecto 3000, donde escucha el Gateway Bridge).
Opcionalmente envía una copia de cada datagrama a 127.0.0.1:<scada_port>
(driver UDP de Ignition, por defecto 3001; 0 = no enviar).

Basado en las prácticas:
  - P3 (cliente UDP con socket.SOCK_DGRAM y sendto)
  - P6 (envio_json.py / envio_udp_500ms.py: trama JSON cada 500 ms, cierre en finally)

Interfaz obligatoria:
    run_udp_sensor(port=3000, iterations=360)
Argumentos:
    --port, --scada-port, --num-iter, --period
"""

import argparse                 # Librería para parsear argumentos de línea de comandos
import json                     # Librería para codificar y decodificar JSON
import random                   # Librería para generar números aleatorios (para simular el comportamiento del robot)
import socket                   # Librería para crear sockets de red (UDP en este caso)
import time                     # Librería para funciones de tiempo (sleep, etc.)
from datetime import datetime   # Librería para obtener la fecha y hora actual (timestamp en la trama JSON)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------
HOST = "127.0.0.1"              # La IP es fija en el laboratorio
ROBOT_ID = "ROBOT_AGV_01"

# Valores posibles del campo "status" (modo de operación que informa el robot)
STATUS_MOVING = "MOVING"
STATUS_IDLE = "IDLE"
STATUS_CHARGING = "CHARGING"

# Parámetros de la simulación
VELOCIDAD = 0.6                 # m/s cuando el AGV se mueve
CONSUMO_MOVING = 0.35           # % de batería que se gasta por ciclo en MOVING
CONSUMO_IDLE = 0.00             # % de batería que se gasta por ciclo en IDLE
CARGA_POR_CICLO = 2.0           # % que sube la batería por ciclo en CHARGING
UMBRAL_IR_A_CARGAR = 15.0       # por debajo de este % pasa a CHARGING
UMBRAL_FIN_CARGA = 95.0         # al llegar a este % vuelve a MOVING
PROB_PARADA = 0.05              # probabilidad de pasar a IDLE en cada ciclo

# Ruta que recorre el AGV dentro de la nave (puntos en metros)
RUTA = [(1.0, 1.0), (18.0, 1.0), (18.0, 9.0), (1.0, 9.0)]


class AGVSimulator:
    """Estado interno del AGV simulado. Cada llamada a siguiente_trama()
    avanza un ciclo de simulación y devuelve la trama (dict) a enviar."""

    def __init__(self, robot_id=ROBOT_ID, period=0.5):
        self.robot_id = robot_id
        self.period = period if period > 0 else 0.5
        self.seq = 0                       # el primer envío tendrá seq = 1
        self.pos_x, self.pos_y = RUTA[0]
        self.indice_destino = 1            # índice del siguiente punto de la ruta
        self.battery = 100.0
        self.temp_motor = 32.0
        self.status = STATUS_MOVING
        self.ciclos_parado = 0             # ciclos que le quedan en IDLE

    # ---------------- modelo de cada magnitud ----------------
    def actualizar_status(self):
        """Máquina de estados MOVING / IDLE / CHARGING (tabla del apartado 3.1)."""
        if self.status == STATUS_CHARGING:                 # Si está cargando, solo pasa a MOVING si llega al umbral de carga
            if self.battery >= UMBRAL_FIN_CARGA:
                self.status = STATUS_MOVING
        elif self.battery < UMBRAL_IR_A_CARGAR:           # Si la batería baja del umbral, pasa a CHARGING
            self.status = STATUS_CHARGING
        elif self.status == STATUS_IDLE:                  # Si está parado, va descontando ciclos hasta volver a MOVING
            self.ciclos_parado -= 1
            if self.ciclos_parado <= 0:
                self.status = STATUS_MOVING
        elif random.random() < PROB_PARADA:               # Si está MOVING, con cierta probabilidad pasa a IDLE
            self.status = STATUS_IDLE
            self.ciclos_parado = random.randint(2, 6)

    def mover(self):
        """La posición avanza hacia el siguiente punto de la ruta (solo en MOVING)."""
        if self.status != STATUS_MOVING:
            return                          # IDLE y CHARGING: la posición no cambia
        destino_x, destino_y = RUTA[self.indice_destino]                # siguiente punto de la ruta
        dx, dy = destino_x - self.pos_x, destino_y - self.pos_y         # vector hacia el destino
        distancia = (dx ** 2 + dy ** 2) ** 0.5                          # distancia al destino
        paso = VELOCIDAD * self.period                                  # distancia que recorre en este ciclo     
        if distancia <= paso:                                           # si llega al destino, se coloca exactamente en él y pasa al siguiente punto de la ruta
            self.pos_x, self.pos_y = destino_x, destino_y
            self.indice_destino = (self.indice_destino + 1) % len(RUTA)
        else:                                                           # si no llega, avanza en la dirección del destino
            self.pos_x += paso * dx / distancia
            self.pos_y += paso * dy / distancia

    def actualizar_bateria(self):
        """MOVING: baja; IDLE: baja muy poco; CHARGING: sube 2 puntos por ciclo."""
        if self.status == STATUS_MOVING:                                
            self.battery -= CONSUMO_MOVING
        elif self.status == STATUS_IDLE:
            self.battery -= CONSUMO_IDLE
        else:
            self.battery += CARGA_POR_CICLO
        self.battery = max(0.0, min(100.0, self.battery))

    def actualizar_temperatura(self):
        """La temperatura tiende a un valor según el status del robot, con ruido.
        De vez en cuando hay un pico de esfuerzo que supera los 40 °C."""
        objetivo = {STATUS_MOVING: 37.5, STATUS_IDLE: 33.0, STATUS_CHARGING: 30.0}[self.status] # De acuerdo al estado, la temperatura tiende a un valor objetivo
        self.temp_motor += 0.15 * (objetivo - self.temp_motor) + random.gauss(0.0, 0.6)         # Se aplica un filtro exponencial y ruido gaussiano para simular la temperatura que recoge el sensor, el ruido sigue una distribución gaussiana.
        if self.status == STATUS_MOVING and random.random() < 0.04:                             # De vez en cuando, con cierta probabilidad, hay un pico de temperatura por esfuerzo
            self.temp_motor += random.uniform(3.0, 5.0)   # pico (rampa, carga pesada...)

    def siguiente_trama(self):
        """Avanza un ciclo y construye la trama de telemetría (apartado 3.1)."""
        self.actualizar_status()                    # Actualiza el estado del robot según la máquina de estados
        self.mover()                                # Actualiza la posición del robot según el estado y la ruta
        self.actualizar_bateria()                   # Actualiza la batería según el estado del robot
        self.actualizar_temperatura()               # Actualiza la temperatura del motor según el estado del robot
        self.seq += 1                               # Incrementa el contador de secuencia
        return {                                    # Devuelve un diccionario con los datos de telemetría del robot
            "robot_id": self.robot_id,
            "seq": self.seq,
            "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "pos_x": round(float(self.pos_x), 2),
            "pos_y": round(float(self.pos_y), 2),
            "battery": round(float(self.battery), 2),
            "temp_motor": round(float(self.temp_motor), 2),
            "status": self.status,
        }


def enviar_trama(udp_socket, trama, port, scada_port=0):
    """Codifica la trama en JSON (UTF-8) y la envía al puerto destino
    y, si scada_port > 0, una copia al driver UDP de Ignition."""
    datos = json.dumps(trama).encode("utf-8")                           # Codifica la trama en JSON y luego en bytes UTF-8
    udp_socket.sendto(datos, (HOST, port))                              # Envía el datagrama al puerto destino visto en práctica P3
    if scada_port and scada_port > 0:                                   # Si se especifica un puerto para SCADA, envía una copia del datagrama al driver UDP de Ignition
        udp_socket.sendto(datos, (HOST, scada_port))


def run_udp_sensor(port=3000, iterations=360, scada_port=0, period=0.5):                    # definimos por defecto el puerto 3000, 360 iteraciones, scada_port=0 (no enviar) y periodo de 0.5 segundos
    """Envía `iterations` datagramas JSON a 127.0.0.1:port y retorna al terminar.
    iterations = 0 -> sin fin (hasta Ctrl+C).
    Usa un único socket UDP durante toda la ejecución y lo cierra al terminar.
    Devuelve el número de datagramas enviados."""
    agv = AGVSimulator(period=period)                                                       # Crea una instancia del simulador de AGV con el periodo especificado
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)   # único socket          # Crea un socket UDP (SOCK_DGRAM) para enviar los datagramas
    enviados = 0                                                                            # Inicializa el contador de datagramas enviados
    print(f"[SENSOR] Enviando telemetría a {HOST}:{port}"                                   # Imprime un mensaje indicando a qué puerto se enviará la telemetría y cuántas tramas se enviarán, así como el periodo entre envíos
          + (f" (copia SCADA a {HOST}:{scada_port})" if scada_port else "")
          + f", {iterations if iterations else 'sin fin'} tramas, periodo {period} s")      
    try:
        while iterations == 0 or enviados < iterations:                                         # Bucle principal: mientras no se alcance el número de iteraciones especificado (o sea infinito si iterations=0)
            trama = agv.siguiente_trama()                                                       # Obtiene la siguiente trama de telemetría del simulador de AGV             
            enviar_trama(udp_socket, trama, port, scada_port)                                   # Envía la trama al puerto destino y, si se especifica, al puerto SCADA
            enviados += 1                                                                       # Incrementa el contador de datagramas enviados
            print(f"[SENSOR] seq={trama['seq']} pos=({trama['pos_x']}, {trama['pos_y']}) "      # Imprime un mensaje indicando la secuencia, posición, batería, temperatura y estado del robot
                  f"bat={trama['battery']}% temp={trama['temp_motor']}°C {trama['status']}")    
            if iterations == 0 or enviados < iterations:                                        # Si no se ha alcanzado el número de iteraciones, espera el periodo especificado antes de enviar la siguiente trama
                time.sleep(period)
    except KeyboardInterrupt:                                                                   # Captura la interrupción del usuario (Ctrl+C) y sale del bucle
        print("\n[SENSOR] Interrumpido por el usuario")
    finally:                                                                                    # Cierra el socket UDP y devuelve el número de datagramas enviados
        udp_socket.close()                                                                      # se cierra siempre al terminar
        print(f"[SENSOR] Fin. Datagramas enviados: {enviados}")
    return enviados


def main():
    parser = argparse.ArgumentParser(description="Sensor UDP del AGV (EOII)")                  # Crea un parser de argumentos para la línea de comandos, esto permite cambiar el puerto, el número de iteraciones y el periodo entre envíos sin modificar el código fuente
    parser.add_argument("--port", type=int, default=3000,
                        help="Puerto UDP destino (Gateway Bridge)")
    parser.add_argument("--scada-port", type=int, default=0,
                        help="Puerto UDP de la copia para Ignition (0 = no enviar)")
    parser.add_argument("--num-iter", type=int, default=360,
                        help="Número de tramas a enviar (0 = sin fin)")
    parser.add_argument("--period", type=float, default=0.5,
                        help="Segundos entre envíos")
    args = parser.parse_args()
    run_udp_sensor(port=args.port, iterations=args.num_iter,
                   scada_port=args.scada_port, period=args.period)


if __name__ == "__main__":
    main()
