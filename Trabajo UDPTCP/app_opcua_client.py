"""
app_opcua_client.py - Cliente OPC UA (Trabajo integrador EOII)

Simula el sensor de temperatura ambiente de la celda. En cada ciclo (0.5 s):
  1. Escribe la temperatura ambiente simulada en PlantaIndustrial.Temperatura.
  2. Lee las cinco variables de Robot1 y las muestra en una línea.
  3. Si Robot1.Estado es distinto del leído en el ciclo anterior escribe un
     aviso de cambio (p. ej. "Robot1: NORMAL -> ALARM_HIGH_TEMP") y, si es
     una alarma (ALARM_*), la marca en la línea.
Al terminar cierra la sesión y devuelve la lista de estados leídos.

Los nodos se localizan con el índice del namespace
(client.get_namespace_index(uri)), sin suponer que vale 2.

Interfaz obligatoria:
    run_opcua_client(port=4840, num_iter=360)
Argumentos:
    --port, --num-iter
"""

import argparse
import math
import random
import time

from asyncua import ua
from asyncua.sync import Client

HOST = "127.0.0.1"                                                                  # dirección del servidor OPC UA (localhost)
NAMESPACE_URI = "urn:freeopcua:python:server"                                       # URI del namespace del servidor OPC UA (el mismo que en app_opcua_server.py)
PERIODO = 0.5                                                                       # período de cada ciclo (s)
VARIABLES_ROBOT1 = ["R1Pos_x", "R1Pos_y", "Bateria", "TempMotor", "Estado"]         # variables de Robot1 que se leen en cada ciclo


def endpoint_url(port):
    """URL del endpoint del servidor OPC UA."""
    return f"opc.tcp://{HOST}:{port}/freeopcua/server/"


def obtener_nodos(client):
    """Localiza los nodos usando el índice del namespace. Devuelve
    (nodo_temperatura, {nombre: nodo} de las variables de Robot1)."""
    idx = client.get_namespace_index(NAMESPACE_URI)                                         # obtiene el índice del namespace
    objects = client.nodes.objects                                                          # nodo raíz de los objetos      
    temperatura = objects.get_child([f"{idx}:PlantaIndustrial", f"{idx}:Temperatura"])      # nodo de la temperatura ambiente
    robot1 = {nombre: objects.get_child([f"{idx}:Robot1", f"{idx}:{nombre}"])               # diccionario {nombre: nodo} de las variables de Robot1
              for nombre in VARIABLES_ROBOT1}
    return temperatura, robot1


def simular_temperatura_ambiente(ciclo):
    """Temperatura ambiente de la celda: oscilación lenta entre ~20 y ~26 °C con ruido."""
    return round(23.0 + 3.0 * math.sin(ciclo / 40.0) + random.gauss(0.0, 0.2), 2)


def run_opcua_client(port=4840, num_iter=360):
    """Abre una sesión con el servidor y ejecuta num_iter ciclos (0 = sin fin).
    Devuelve la lista de estados de Robot1.Estado leídos en cada ciclo."""
    estados = []                                                                            # lista de estados leídos
    estado_anterior = None                                                                  # estado leído en el ciclo anterior (para detectar cambios)
    with Client(endpoint_url(port)) as client:        # abre y cierra la sesión
        print(f"[CLIENTE OPCUA] Conectado a {endpoint_url(port)}")
        nodo_temp, nodos_robot = obtener_nodos(client)                                      # obtiene los nodos de la temperatura y de Robot1
        ciclo = 0                                                                           # contador de ciclos        
        try:
            while num_iter == 0 or ciclo < num_iter:
                ciclo += 1                                                                  # contador de ciclos
                # (1) escribir la temperatura ambiente simulada
                temp_amb = simular_temperatura_ambiente(ciclo)                              # temperatura ambiente simulada
                nodo_temp.write_value(ua.Variant(temp_amb, ua.VariantType.Double))          # escribe la temperatura en el nodo

                # (2) leer las cinco variables de Robot1
                valores = {n: nodo.read_value() for n, nodo in nodos_robot.items()}         
                estado = valores["Estado"]                                                  # estado leído de Robot1
                estados.append(estado)                                                      # añade el estado a la lista de estados leídos

                # (3) aviso de cambio de estado
                if estado_anterior is not None and estado != estado_anterior:
                    print(f"Robot1: {estado_anterior} -> {estado}")
                estado_anterior = estado                                                    # actualiza el estado anterior para el próximo ciclo

                marca = "  <-- [ALARMA]" if str(estado).startswith("ALARM_") else ""        # marca si es un estado de alarma
                print(f"[CLIENTE OPCUA] ciclo={ciclo} T_amb={temp_amb:.2f}°C | Robot1 "
                      f"x={valores['R1Pos_x']:.2f} y={valores['R1Pos_y']:.2f} "
                      f"bat={valores['Bateria']:.2f}% temp={valores['TempMotor']:.2f}°C "
                      f"Estado={estado}{marca}")
                if num_iter == 0 or ciclo < num_iter:
                    time.sleep(PERIODO)
        except KeyboardInterrupt:
            print("\n[CLIENTE OPCUA] Interrumpido por el usuario")
    print(f"[CLIENTE OPCUA] Sesión cerrada. Estados leídos: {len(estados)}")
    return estados


def main():
    parser = argparse.ArgumentParser(description="Cliente OPC UA de la celda (EOII)")               # parser de argumentos de línea de comandos
    parser.add_argument("--port", type=int, default=4840, help="Puerto del servidor OPC UA")        # puerto del servidor OPC UA
    parser.add_argument("--num-iter", type=int, default=360,                                        # número de ciclos (0 = sin fin)
                        help="Número de ciclos (0 = sin fin)")
    args = parser.parse_args()                                                                      # ejecuta el cliente OPC UA con los argumentos de línea de comandos
    run_opcua_client(port=args.port, num_iter=args.num_iter)


if __name__ == "__main__":
    main()
