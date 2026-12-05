"""
app_gateway_bridge.py - Pasarela de integración (Trabajo integrador EOII)

Escucha en el puerto UDP y, por cada datagrama, ejecuta EN ORDEN:
  ③ TCP:    reenvía la trama (terminada en '\\n') al servidor de control por una
            conexión persistente y lee el ACK con makefile('r').readline().
  ④ MQTT:   añade a la trama el server_status del ACK y la publica en
            planta1/celda1/robots/telemetria.
  ⑤ OPC UA: escribe posición, batería, temperatura y estado en Robot1.

Es el único módulo que publica en MQTT y escribe en OPC UA. Mantiene las tres
conexiones abiertas (se abren una vez al arrancar) y es
tolerante a fallos: si un destino no está disponible lo indica por consola y
sigue con los demás (reintenta la conexión cada pocos segundos). Si el servidor
TCP no responde o responde NACK, publica la trama con server_status="SIN_EVALUAR".

Interfaz obligatoria:
    clase DataGatewayBridge(udp_port=3000, tcp_port=5000, num_iter=360,
                            mqtt_port=1883, opcua_port=4840)
        .start_bridge()
Argumentos:
    --udp-port, --tcp-port, --mqtt-port, --opcua-port, --num-iter
"""

import argparse
import json
import socket
import time

import paho.mqtt.client as mqtt
from asyncua import ua
from asyncua.sync import Client

HOST = "127.0.0.1"
TOPIC_TELEMETRIA = "planta1/celda1/robots/telemetria"
NAMESPACE_URI = "urn:freeopcua:python:server"
SIN_EVALUAR = "SIN_EVALUAR"
TCP_TIMEOUT = 2.0           # segundos máximos esperando el ACK
REINTENTO_CONEXION = 5.0    # segundos entre reintentos de un destino caído
QOS = 1


def crear_cliente_mqtt(client_id=""):                                              
    """Crea un cliente Paho compatible con paho-mqtt 1.x y 2.x."""
    if hasattr(mqtt, "CallbackAPIVersion"):
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    return mqtt.Client(client_id=client_id)


class DataGatewayBridge:
    """Pasarela UDP -> TCP -> MQTT -> OPC UA."""

    def __init__(self, udp_port=3000, tcp_port=5000, num_iter=360,
                 mqtt_port=1883, opcua_port=4840):
        self.udp_port = udp_port          # puerto de escucha UDP
        self.tcp_port = tcp_port          # puerto del servidor TCP
        self.num_iter = num_iter          # datagramas a procesar (0 = sin fin)
        self.mqtt_port = mqtt_port        # puerto del bróker MQTT
        self.opcua_port = opcua_port      # puerto del servidor OPC UA

        # Conexiones persistentes (None = no disponible)
        self.udp_socket = None              # socket UDP de escucha
        self.tcp_socket = None              # socket TCP con el servidor de control 
        self.tcp_lector = None              # fichero de texto sobre el socket TCP
        self.mqtt_client = None             # cliente Paho con el bróker MQTT
        self.opcua_client = None            # cliente con el servidor OPC UA
        self.opcua_nodos = None             # diccionario de nodos de Robot1 (None = no disponible)

        # Instante del último intento de conexión de cada destino
        self.ultimo_intento = {"tcp": 0.0, "mqtt": 0.0, "opcua": 0.0}

    # ------------------------------------------------------------------
    # Apertura / cierre de conexiones
    # ------------------------------------------------------------------
    def _toca_reintentar(self, destino):
        """Evita intentar reconectar en cada trama: como mucho cada REINTENTO_CONEXION s."""
        ahora = time.time()
        if ahora - self.ultimo_intento[destino] >= REINTENTO_CONEXION:      # comprobar si toca reintentar
            self.ultimo_intento[destino] = ahora
            return True
        return False

    def conectar_tcp(self):
        """Abre la conexión TCP persistente con el servidor de control."""
        try:
            sock = socket.create_connection((HOST, self.tcp_port), timeout=TCP_TIMEOUT)         # timeout para la conexión inicial
            sock.settimeout(TCP_TIMEOUT)  # para detectar "el servidor no responde"             # timeout para la lectura del ACK
            self.tcp_socket = sock                                                              # socket TCP
            self.tcp_lector = sock.makefile("r", encoding="utf-8")                              # fichero de texto para leer ACKs con readline() 
            print(f"[BRIDGE] TCP conectado a {HOST}:{self.tcp_port}")                           
        except OSError as err:
            self.tcp_socket = self.tcp_lector = None
            print(f"[BRIDGE] TCP no disponible en {HOST}:{self.tcp_port}: {err}")

    def cerrar_tcp(self):
        """Cierra el fichero y el socket TCP (cerrar uno no cierra el otro)."""                 
        for recurso in (self.tcp_lector, self.tcp_socket):                                     # cerrar ambos recursos aunque uno falle
            try:
                if recurso:
                    recurso.close()
            except OSError:
                pass
        self.tcp_socket = self.tcp_lector = None                                               # marcar como no disponible

    def conectar_mqtt(self):
        """Conecta con el bróker MQTT; paho atiende la red en su propio hilo
        (loop_start) y reconecta solo si el bróker se cae."""
        try:
            cliente = crear_cliente_mqtt()                                                      # crear cliente Paho compatible con paho-mqtt 1.x y 2.x
            cliente.connect(HOST, self.mqtt_port, 60)                                           # timeout de keepalive (s) para detectar bróker caído
            cliente.loop_start()                                                                # inicia el hilo de red de Paho (no bloquea)
            self.mqtt_client = cliente                                                          # marca como disponible
            print(f"[BRIDGE] MQTT conectado a {HOST}:{self.mqtt_port}")                         
        except OSError as err:
            self.mqtt_client = None
            print(f"[BRIDGE] MQTT no disponible en {HOST}:{self.mqtt_port}: {err}")

    def cerrar_mqtt(self):
        if self.mqtt_client:
            try:
                self.mqtt_client.loop_stop()                                                    # detiene el hilo de red de Paho (no bloquea)
                self.mqtt_client.disconnect()                                                   # cierra la conexión con el bróker                     
            except Exception:
                pass
        self.mqtt_client = None

    def conectar_opcua(self):
        """Abre la sesión OPC UA y localiza los nodos de Robot1 por el índice del namespace."""
        url = f"opc.tcp://{HOST}:{self.opcua_port}/freeopcua/server/"
        try:
            cliente = Client(url, timeout=3)                                                    # timeout para la conexión inicial
            cliente.connect()                                                                   # inicia la sesión OPC UA
            idx = cliente.get_namespace_index(NAMESPACE_URI)                                    # índice del namespace de la aplicación (para localizar los nodos)
            objetos = cliente.nodes.objects                                                     # nodo raíz de los objetos del servidor
            nodos = {}                                                                          # diccionario de nodos de Robot1
            for nombre in ("R1Pos_x", "R1Pos_y", "Bateria", "TempMotor", "Estado"):
                nodos[nombre] = objetos.get_child([f"{idx}:Robot1", f"{idx}:{nombre}"])
            try:                                   # variable extra (opcional)
                nodos["Seq"] = objetos.get_child([f"{idx}:Robot1", f"{idx}:Seq"])
            except Exception:
                pass
            self.opcua_client, self.opcua_nodos = cliente, nodos                                # marca como disponible
            print(f"[BRIDGE] OPC UA conectado a {url}")
        except Exception as err:
            self.opcua_client = self.opcua_nodos = None
            print(f"[BRIDGE] OPC UA no disponible en {url}: {err}")

    def cerrar_opcua(self):
        if self.opcua_client:
            try:
                self.opcua_client.disconnect()                                                 # cierra la sesión OPC UA
            except Exception:
                pass
        self.opcua_client = self.opcua_nodos = None

    # ------------------------------------------------------------------
    # Pasos ③, ④ y ⑤
    # ------------------------------------------------------------------
    def enviar_tcp(self, linea):
        """③ Envía la trama (una línea terminada en '\\n') y lee el ACK.
        Devuelve el server_status del ACK, o SIN_EVALUAR si no hay respuesta o es NACK."""
        if self.tcp_socket is None and self._toca_reintentar("tcp"):
            self.conectar_tcp()
        if self.tcp_socket is None:
            return SIN_EVALUAR
        try:
            self.tcp_socket.sendall((linea + "\n").encode("utf-8"))                             # envía la línea al servidor TCP
            respuesta = self.tcp_lector.readline()                                              # lee la respuesta (ACK o NACK) del servidor TCP
            if not respuesta:                       # '' -> el servidor cerró la conexión
                raise ConnectionError("el servidor TCP cerró la conexión")
            ack = json.loads(respuesta)                                                         # parsea la respuesta JSON
            if ack.get("status") == "ACK":                                                      # si es ACK, devuelve el server_status
                return ack.get("server_status", SIN_EVALUAR)
            print(f"[BRIDGE] TCP respondió NACK: {ack.get('reason')}")
            return SIN_EVALUAR
        except (OSError, ValueError) as err:
            # timeout, conexión rota o respuesta ilegible: se descarta la conexión
            print(f"[BRIDGE] TCP sin respuesta válida ({err}). Se reconectará.")
            self.cerrar_tcp()
            self.ultimo_intento["tcp"] = 0.0                                                    # reintentar en la siguiente trama
            return SIN_EVALUAR

    def publicar_mqtt(self, trama):
        """④ Publica la trama (con server_status) en planta1/celda1/robots/telemetria."""
        if self.mqtt_client is None and self._toca_reintentar("mqtt"):                          # si no hay cliente MQTT y toca reintentar, intenta conectar
            self.conectar_mqtt()
        if self.mqtt_client is None:
            return False
        info = self.mqtt_client.publish(TOPIC_TELEMETRIA, json.dumps(trama), qos=QOS)           # publica la trama en el tópico MQTT
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            print(f"[BRIDGE] MQTT: error al publicar (rc={info.rc})")
            return False
        return True

    def escribir_opcua(self, trama, server_status):
        """⑤ Escribe posición, batería, temperatura y estado en las variables de Robot1."""
        if self.opcua_client is None and self._toca_reintentar("opcua"):                                # si no hay cliente OPC UA y toca reintentar, intenta conectar
            self.conectar_opcua()   
        if self.opcua_client is None:                                                                   # no hay cliente OPC UA disponible, no se escribe nada
            return False
        try:
            n = self.opcua_nodos                                                                        # diccionario de nodos de Robot1
            n["R1Pos_x"].write_value(ua.Variant(float(trama["pos_x"]), ua.VariantType.Double))          # escribe la posición X en el nodo R1Pos_x
            n["R1Pos_y"].write_value(ua.Variant(float(trama["pos_y"]), ua.VariantType.Double))          # escribe la posición Y en el nodo R1Pos_y
            n["Bateria"].write_value(ua.Variant(float(trama["battery"]), ua.VariantType.Double))        # escribe la batería en el nodo Bateria
            n["TempMotor"].write_value(ua.Variant(float(trama["temp_motor"]), ua.VariantType.Double))   # escribe la temperatura del motor en el nodo TempMotor
            n["Estado"].write_value(ua.Variant(str(server_status), ua.VariantType.String))              # escribe el estado en el nodo Estado
            if "Seq" in n:
                n["Seq"].write_value(ua.Variant(int(trama.get("seq", 0)), ua.VariantType.Int64))        # escribe el número de secuencia en el nodo Seq (si existe)
            return True
        except (KeyError, TypeError, ValueError) as err:
            print(f"[BRIDGE] OPC UA: trama incompleta, no se escribe ({err})")                          
            return False
        except Exception as err:
            print(f"[BRIDGE] OPC UA: error al escribir ({err}). Se reconectará.")
            self.cerrar_opcua()
            return False

    def procesar_datagrama(self, datos):
        """Ejecuta en orden ③ TCP, ④ MQTT y ⑤ OPC UA para un datagrama."""
        texto = datos.decode("utf-8", errors="replace").strip().replace("\n", " ")                      # decodifica el datagrama UDP y elimina saltos de línea (para que sea una sola línea JSON)
        try:
            trama = json.loads(texto)                                                                   # parsea la línea JSON; si no es JSON, se lanza ValueError
            if not isinstance(trama, dict):                                                             # si no es un objeto JSON, se lanza ValueError
                raise ValueError("no es un objeto JSON")
        except ValueError:
            trama = None

        # ③ decisión de control (el servidor responde NACK si no es JSON)
        server_status = self.enviar_tcp(texto)                                                          # devuelve el server_status del ACK, o SIN_EVALUAR si no hay respuesta o es NACK

        if trama is None:
            # se publica igualmente, marcada como SIN_EVALUAR; no se escribe en OPC UA
            ok_mqtt = self.publicar_mqtt({"raw": texto, "server_status": SIN_EVALUAR})                  # publica la trama "cruda" con server_status= SIN_EVALUAR
            print(f"[BRIDGE] datagrama no JSON -> {SIN_EVALUAR} | MQTT={'ok' if ok_mqtt else 'NO'}")
            return None

        # ④ difusión: la trama no se modifica, solo se le añade server_status
        trama["server_status"] = server_status                                                          # añade el server_status a la trama JSON
        ok_mqtt = self.publicar_mqtt(trama)                                                             # publica la trama JSON con server_status en el tópico MQTT
        # ⑤ modelo de información
        ok_opcua = self.escribir_opcua(trama, server_status)                                            # escribe posición, batería, temperatura y estado en los nodos de Robot1

        print(f"[BRIDGE] seq={trama.get('seq')} temp={trama.get('temp_motor')} "
              f"bat={trama.get('battery')} -> {server_status} | "
              f"MQTT={'ok' if ok_mqtt else 'NO'} OPCUA={'ok' if ok_opcua else 'NO'}")
        return trama

    # ------------------------------------------------------------------
    # Bucle principal
    # ------------------------------------------------------------------
    def start_bridge(self):
        """Abre las conexiones una vez, escucha en UDP y procesa num_iter
        datagramas (0 = sin fin). Devuelve el número de datagramas procesados."""
        self.udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)                              # crea el socket UDP de escucha
        self.udp_socket.bind((HOST, self.udp_port))                                                     # vincula el socket al puerto UDP
        self.udp_socket.settimeout(1.0)                                                                 # para poder parar con Ctrl+C              
        print(f"[BRIDGE] Escuchando UDP en {HOST}:{self.udp_port} "
              f"({self.num_iter if self.num_iter else 'sin fin'} datagramas)")

        # conexiones persistentes: se abren una sola vez al arrancar
        for destino, conectar in (("tcp", self.conectar_tcp), ("mqtt", self.conectar_mqtt),
                                  ("opcua", self.conectar_opcua)):
            self.ultimo_intento[destino] = time.time()
            conectar()

        procesados = 0
        try:
            while self.num_iter == 0 or procesados < self.num_iter:                                     # bucle principal: escucha en UDP y procesa datagramas
                try:
                    datos, _origen = self.udp_socket.recvfrom(4096)
                except socket.timeout:
                    continue
                self.procesar_datagrama(datos)
                procesados += 1
        except KeyboardInterrupt:
            print("\n[BRIDGE] Interrumpido por el usuario")
        finally:
            time.sleep(0.2)                                                                             # deja salir los últimos mensajes MQTT
            self.cerrar_tcp()                                                                           # cierra el fichero y el socket TCP
            self.cerrar_mqtt()                                                                          # detiene el hilo de red de Paho y cierra la conexión con el bróker
            self.cerrar_opcua()                                                                         # cierra la sesión OPC UA
            self.udp_socket.close()                                                                     # cierra el socket UDP de escucha
            print(f"[BRIDGE] Fin. Datagramas procesados: {procesados}")
        return procesados


def main():
    parser = argparse.ArgumentParser(description="Pasarela de integración (EOII)")                      # parser de argumentos de línea de comandos
    parser.add_argument("--udp-port", type=int, default=3000, help="Puerto UDP de escucha")             # puerto UDP de escucha
    parser.add_argument("--tcp-port", type=int, default=5000, help="Puerto del servidor TCP")           # puerto del servidor TCP
    parser.add_argument("--mqtt-port", type=int, default=1883, help="Puerto del bróker MQTT")           # puerto del bróker MQTT
    parser.add_argument("--opcua-port", type=int, default=4840, help="Puerto del servidor OPC UA")      # puerto del servidor OPC UA
    parser.add_argument("--num-iter", type=int, default=360,                                            # número de datagramas a procesar (0 = sin fin)
                        help="Datagramas a procesar (0 = sin fin)")
    args = parser.parse_args()                                                                          # crea la pasarela y la inicia

    bridge = DataGatewayBridge(udp_port=args.udp_port, tcp_port=args.tcp_port,                          # pasa los argumentos al constructor de la clase DataGatewayBridge
                               num_iter=args.num_iter, mqtt_port=args.mqtt_port,
                               opcua_port=args.opcua_port)
    bridge.start_bridge()                                                                               # inicia la pasarela (escucha en UDP y procesa datagramas)


if __name__ == "__main__":
    main()
