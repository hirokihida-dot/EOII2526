"""
app_opcua_server.py - Servidor OPC UA (Trabajo integrador EOII)

Usa opcua-asyncio con su API síncrona (from asyncua.sync import Server).
Endpoint:  opc.tcp://127.0.0.1:<port>/freeopcua/server/
Namespace: urn:freeopcua:python:server

Espacio de direcciones (todas las variables con set_writable()):
    Objects
    ├── PlantaIndustrial
    │   └── Temperatura   (Double, 20.0)        <- escribe el cliente OPC UA
    └── Robot1
        ├── R1Pos_x       (Double, 0.0)         <- escribe el bridge
        ├── R1Pos_y       (Double, 0.0)         <- escribe el bridge
        ├── Bateria       (Double, 100.0)       <- escribe el bridge
        ├── TempMotor     (Double, 0.0)         <- escribe el bridge
        ├── Estado        (String, "SIN_DATOS") <- escribe el bridge
        └── Seq           (Int64, 0)            <- extra: seq de la última trama


Interfaz obligatoria:
    run_opcua_server(port=4840, runtime_sec=0)
Argumentos:
    --port, --runtime
"""

import argparse
import time

from asyncua import ua
from asyncua.sync import Server

HOST = "127.0.0.1"                                                              # dirección del servidor OPC UA (localhost)
NAMESPACE_URI = "urn:freeopcua:python:server"                                   # URI del namespace del servidor OPC UA (el mismo que en app_opcua_client.py)


def endpoint_url(port):
    """URL del endpoint del servidor para un puerto dado."""
    return f"opc.tcp://{HOST}:{port}/freeopcua/server/"


def add_double(objeto, idx, nombre, valor):
    """Crea una variable Double escribible dentro de `objeto`."""
    var = objeto.add_variable(idx, nombre, ua.Variant(float(valor), ua.VariantType.Double))             # crea la variable Double con valor inicial
    var.set_writable()                                                                                  # permite que el cliente OPC UA pueda escribir en ella
    return var


def crear_espacio_direcciones(server, idx):
    """Crea los objetos PlantaIndustrial y Robot1 con sus variables y valores
    iniciales. Devuelve un diccionario nombre -> nodo."""
    objects = server.nodes.objects                                                                      # nodo raíz de los objetos
    nodos = {}                                                                                          # diccionario nombre -> nodo

    planta = objects.add_object(idx, "PlantaIndustrial")                                                # crea el objeto PlantaIndustrial
    nodos["Temperatura"] = add_double(planta, idx, "Temperatura", 20.0)                                 # crea el nodo de la temperatura ambiente con valor inicial 20.0 °C

    robot1 = objects.add_object(idx, "Robot1")                                                          # crea el objeto Robot1
    nodos["R1Pos_x"] = add_double(robot1, idx, "R1Pos_x", 0.0)                                          # crea el nodo de la posición x con valor inicial 0.0
    nodos["R1Pos_y"] = add_double(robot1, idx, "R1Pos_y", 0.0)                                          # crea el nodo de la posición y con valor inicial 0.0
    nodos["Bateria"] = add_double(robot1, idx, "Bateria", 100.0)                                        # crea el nodo de la batería con valor inicial 100.0 %
    nodos["TempMotor"] = add_double(robot1, idx, "TempMotor", 0.0)                                      # crea el nodo de la temperatura del motor con valor inicial 0.0 °C 
    estado = robot1.add_variable(idx, "Estado", ua.Variant("SIN_DATOS", ua.VariantType.String))         # crea el nodo de estado con valor inicial "SIN_DATOS"
    estado.set_writable()                                                                               # permite que el cliente OPC UA pueda escribir en ella
    nodos["Estado"] = estado                                                                            # añade el nodo de estado al diccionario
    seq = robot1.add_variable(idx, "Seq", ua.Variant(0, ua.VariantType.Int64))                          # crea el nodo de secuencia con valor inicial 0
    seq.set_writable()                                                                                  # permite que el cliente OPC UA pueda escribir en ella
    nodos["Seq"] = seq                                                                                  # añade el nodo de secuencia al diccionario
    return nodos    


def leer_estado(nodos):
    """Lee todas las variables del servidor y las devuelve en un diccionario."""
    return {nombre: nodo.read_value() for nombre, nodo in nodos.items()}


def run_opcua_server(port=4840, runtime_sec=0):
    """Arranca el servidor OPC UA y lo mantiene activo runtime_sec segundos
    (0 = hasta Ctrl+C). Muestra en consola cada nueva trama escrita por el bridge
    y los cambios de la temperatura ambiente."""
    server = Server()                                                                                   # crea el servidor OPC UA
    server.set_endpoint(endpoint_url(port))                                                             # establece el endpoint del servidor
    server.set_server_name("EOII AGV OPC UA Server")                                                    # establece el nombre del servidor
    # Sin seguridad: así Ignition se conecta con la política "None"         
    server.set_security_policy([ua.SecurityPolicyType.NoSecurity])                                      

    idx = server.register_namespace(NAMESPACE_URI)                                                      # registra el namespace y obtiene su índice
    nodos = crear_espacio_direcciones(server, idx)                                                      # crea el espacio de direcciones con los objetos y variables

    server.start()
    print(f"[OPCUA] Servidor en {endpoint_url(port)}  namespace={NAMESPACE_URI} (idx={idx})")
    print(f"[OPCUA] Activo {str(runtime_sec) + ' s' if runtime_sec else 'hasta Ctrl+C'}")

    inicio = time.time()                                                                                # marca de tiempo de inicio
    ultimo = leer_estado(nodos)                                                                         # lee el estado inicial de todas las variables
    try:
        while runtime_sec == 0 or time.time() - inicio < runtime_sec:
            time.sleep(0.1)
            actual = leer_estado(nodos)                                                                 # lee el estado actual de todas las variables
            if actual["Seq"] != ultimo["Seq"] or actual["Estado"] != ultimo["Estado"]:
                print(f"[OPCUA] Robot1 seq={actual['Seq']} "
                      f"pos=({actual['R1Pos_x']:.2f}, {actual['R1Pos_y']:.2f}) "                        
                      f"bat={actual['Bateria']:.2f}% temp={actual['TempMotor']:.2f}°C "
                      f"Estado={actual['Estado']}")
            if actual["Temperatura"] != ultimo["Temperatura"]:
                print(f"[OPCUA] PlantaIndustrial.Temperatura = {actual['Temperatura']:.2f} °C")
            ultimo = actual
    except KeyboardInterrupt:
        print("\n[OPCUA] Interrumpido por el usuario")
    finally:
        server.stop()
        print("[OPCUA] Servidor detenido")


def main():
    parser = argparse.ArgumentParser(description="Servidor OPC UA del AGV (EOII)")                      # parser de argumentos de línea de comandos
    parser.add_argument("--port", type=int, default=4840, help="Puerto OPC UA")                         # puerto del servidor OPC UA
    parser.add_argument("--runtime", type=int, default=0,                                               # tiempo de ejecución en segundos (0 = hasta Ctrl+C)
                        help="Segundos que permanece activo (0 = hasta Ctrl+C)")                        
    args = parser.parse_args()                                                                          # ejecuta el servidor OPC UA con los argumentos de línea de comandos
    run_opcua_server(port=args.port, runtime_sec=args.runtime)


if __name__ == "__main__":
    main()
