"""
app_mqtt_pubsub.py - Publicador y suscriptor MQTT (Trabajo integrador EOII)

Se conecta al bróker Mosquitto en 127.0.0.1:<port> con Eclipse Paho (paho-mqtt).
  - Suscriptor (monitor): se suscribe a <topic_base>/+ (por defecto
    planta1/celda1/robots/*), muestra cada mensaje en una línea y avisa de
    las alarmas con una línea que empieza por [ALARMA]. No evalua
    umbrales: se fía del server_status. Al terminar indica cuántos mensajes y
    cuántas alarmas ha recibido.
  - Sin hilos propios: la red se atiende con client.loop() en el hilo
    principal, y paho llama a on_message() dentro de esa llamada.
  - Publicador de prueba: publica tramas sintéticas en <topic_base>/telemetria.

Interfaz obligatoria:
    run_mqtt_demo(broker, port, count, topic_base)
Argumentos:
    --port, --mode {sub,pub,both}, --topic-base, --num-iter
"""

import argparse
import json
import random
import time
from datetime import datetime

import paho.mqtt.client as mqtt

BROKER = "127.0.0.1"                                                                        # dirección del bróker MQTT (localhost)
TOPIC_BASE = "planta1/celda1/robots"                                                        # base de la jerarquía de topics (por defecto, planta1/celda1/robots)
SUBTOPIC_TELEMETRIA = "telemetria"                                                          # subtopic donde se publican las tramas de telemetría
QOS = 1                                                                                     # calidad de servicio (QoS) para publicar y suscribirse
ALARMAS = ("ALARM_HIGH_TEMP", "ALARM_LOW_BATTERY")                                          # tupla con los posibles valores de server_status que indican alarma


def crear_cliente_mqtt(client_id=""):
    """Crea un cliente Paho compatible con paho-mqtt 1.x y 2.x."""
    if hasattr(mqtt, "CallbackAPIVersion"):          # paho-mqtt >= 2.0
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    return mqtt.Client(client_id=client_id)          # paho-mqtt 1.x


# ---------------------------------------------------------------------------
# Formato de las líneas del monitor
# ---------------------------------------------------------------------------
def formatear_mensaje(topic, datos):
    """Una línea por mensaje: topic, robot, seq, temperatura, batería y server_status."""
    return (f"[MQTT] {topic} | robot={datos.get('robot_id')} seq={datos.get('seq')} "
            f"temp={datos.get('temp_motor')} °C bat={datos.get('battery')} % "
            f"server_status={datos.get('server_status')}")


def mensaje_alarma(datos):
    """Si server_status es una alarma devuelve la línea [ALARMA] con el valor
    que la ha provocado; si no, devuelve None. No reevalúa los umbrales."""
    server_status = datos.get("server_status")
    if server_status == "ALARM_HIGH_TEMP":                                                      # si es alarma de temperatura alta
        valor = f"temp_motor={datos.get('temp_motor')} °C"  
    elif server_status == "ALARM_LOW_BATTERY":                                                  # si es alarma de batería baja
        valor = f"battery={datos.get('battery')} %"
    else:
        return None
    return f"[ALARMA] {datos.get('robot_id')} seq={datos.get('seq')} {server_status} {valor}"


# ---------------------------------------------------------------------------
# Callbacks de Paho (se ejecutan dentro de client.loop(), en el hilo principal)
# ---------------------------------------------------------------------------
def on_connect(client, userdata, flags, rc, properties=None):
    """Al conectar (o reconectar) se suscribe al filtro <topic_base>/+."""
    print(f"[MQTT] Conectado al bróker (rc={rc}). Suscrito a {userdata['filtro']}")
    client.subscribe(userdata["filtro"], qos=QOS)                                               # se suscribe al filtro de topics con QoS 1


def on_message(client, userdata, msg):
    """Decodifica el JSON, lo guarda en la lista, lo muestra y avisa de alarmas.
    Los contadores viven en userdata y solo los toca el hilo principal."""
    try:
        datos = json.loads(msg.payload.decode("utf-8"))                                         # intenta decodificar el payload como JSON
        if not isinstance(datos, dict):
            datos = {"raw": datos}                                                              # si no es un dict, lo guarda como "raw" (por ejemplo, si es una lista)
    except (ValueError, UnicodeDecodeError):
        datos = {"raw": msg.payload.decode("utf-8", errors="replace")}                          # si no es JSON, lo guarda como "raw" (por ejemplo, si es un string)
    userdata["mensajes"].append({"topic": msg.topic, "payload": datos})
    if userdata["verbose"]:
        print(formatear_mensaje(msg.topic, datos))                                              # muestra la línea del mensaje recibido
    alarma = mensaje_alarma(datos)                                                              # si es alarma, devuelve la línea de alarma; si no, devuelve None
    if alarma:
        userdata["alarmas"] += 1                                                                # incrementa el contador de alarmas
        if userdata["verbose"]:                                                                 # solo muestra la línea de alarma si verbose=True
            print(alarma)                                                                       


# ---------------------------------------------------------------------------
# Publicador de prueba
# ---------------------------------------------------------------------------
def generar_trama_sintetica(seq):
    """Trama de prueba con server_status ya incluido (como la que publica el bridge)."""
    temp = round(random.uniform(30.0, 44.0), 2)                                                 # temperatura del motor entre 30 y 44 °C
    bat = round(random.uniform(10.0, 100.0), 2)                                                 # batería entre 10 y 100 %
    if temp > 40.0:
        estado = "ALARM_HIGH_TEMP"
    elif bat < 20.0:
        estado = "ALARM_LOW_BATTERY"
    else:
        estado = "NORMAL"
    return {"robot_id": "ROBOT_AGV_01", "seq": seq,                                             # secuencia de la trama
            "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "pos_x": round(random.uniform(0, 20), 2), "pos_y": round(random.uniform(0, 10), 2),
            "battery": bat, "temp_motor": temp, "status": "MOVING",
            "server_status": estado}


def publicar_trama(client, topic_base, trama):
    """Publica una trama JSON en <topic_base>/telemetria."""
    topic = f"{topic_base}/{SUBTOPIC_TELEMETRIA}"                                               # construye el topic completo
    client.publish(topic, json.dumps(trama), qos=QOS)                                           # publica la trama como JSON con QoS 1
    return topic


def run_mqtt_publisher(broker=BROKER, port=1883, count=360, topic_base=TOPIC_BASE, period=0.5):
    """Publica `count` tramas sintéticas (0 = sin fin) en <topic_base>/telemetria."""
    client = crear_cliente_mqtt()                                                               # crea el cliente MQTT
    client.connect(broker, port, 60)                                                            # conecta al bróker MQTT
    enviados = 0                                                                                # contador de tramas publicadas
    try:
        while count == 0 or enviados < count:
            trama = generar_trama_sintetica(enviados + 1)                                       # genera la trama sintética con el número de secuencia
            topic = publicar_trama(client, topic_base, trama)                                   # publica la trama en el topic correspondiente
            enviados += 1                                                                       # incrementa el contador de tramas publicadas
            print(f"[PUB] {topic} seq={trama['seq']} server_status={trama['server_status']}")
            fin = time.time() + period                                                          # espera `period` segundos, atendiendo la red   
            while time.time() < fin:
                client.loop(timeout=0.05)                                                       # atiende la red en este hilo
    except KeyboardInterrupt:
        print("\n[PUB] Interrumpido por el usuario")
    finally:
        client.loop(timeout=0.2)                                                                # atiende la red un poco más para que salgan los últimos mensajes
        client.disconnect()                                                                     # cierra la conexión con el bróker
        print(f"[PUB] Fin. Mensajes publicados: {enviados}")
    return enviados


# ---------------------------------------------------------------------------
# Suscriptor / monitor
# ---------------------------------------------------------------------------
def run_mqtt_demo(broker=BROKER, port=1883, count=10, topic_base=TOPIC_BASE,
                  publish=False, period=0.5, verbose=True):
    """Se suscribe a <topic_base>/+, espera `count` mensajes (0 = sin fin) y
    devuelve la lista de mensajes recibidos. Cada elemento de la lista es
    {"topic": <topic>, "payload": <dict con la trama>}.
    Con publish=True publica además tramas de prueba desde este mismo hilo
    (modo 'both'), sin crear hilos."""
    userdata = {"filtro": f"{topic_base}/+", "mensajes": [], "alarmas": 0,
                "verbose": verbose}
    client = crear_cliente_mqtt()                                                              # crea el cliente MQTT
    client.user_data_set(userdata)                                                             # pasa el diccionario userdata a los callbacks 
    client.on_connect = on_connect                                                             # callback de conexión (suscripción al filtro) 
    client.on_message = on_message                                                             # callback de recepción de mensajes                                     
    client.connect(broker, port, 60)                                                           # conecta al bróker MQTT

    seq_pub = 0                                                                                # contador de tramas publicadas (solo si publish=True)
    proxima_pub = time.time() + 1.0                                                            # deja tiempo a la suscripción
    try:
        while count == 0 or len(userdata["mensajes"]) < count:
            client.loop(timeout=0.1)                                                           # paho llama aquí a on_message()
            if publish and time.time() >= proxima_pub:
                seq_pub += 1                                                                    # contador de tramas publicadas
                publicar_trama(client, topic_base, generar_trama_sintetica(seq_pub))            # publica la trama sintética en <topic_base>/telemetria
                proxima_pub = time.time() + period                                              # espera `period` segundos antes de publicar la siguiente trama
    except KeyboardInterrupt:
        print("\n[MQTT] Interrumpido por el usuario")
    finally:
        client.disconnect()
        if verbose:
            print(f"[MQTT] Fin. Mensajes recibidos: {len(userdata['mensajes'])}, "
                  f"alarmas: {userdata['alarmas']}")
    return userdata["mensajes"]


def main():
    parser = argparse.ArgumentParser(description="Publicador y suscriptor MQTT (EOII)")         # parser de argumentos de línea de comandos
    parser.add_argument("--port", type=int, default=1883, help="Puerto del bróker MQTT")        # puerto del bróker MQTT
    parser.add_argument("--mode", choices=["sub", "pub", "both"], default="sub",                # modo de operación: sub = monitor, pub = publicador de prueba, both = ambos
                        help="sub = monitor, pub = publicador de prueba, both = ambos")         
    parser.add_argument("--topic-base", default=TOPIC_BASE,                                     # base de la jerarquía de topics (por defecto, planta1/celda1/robots)
                        help="Base de la jerarquía de topics")
    parser.add_argument("--num-iter", type=int, default=360,                                    # número de mensajes a recibir/publicar (0 = sin fin)
                        help="Mensajes a recibir/publicar (0 = sin fin)")
    args = parser.parse_args()                                                                  # crea el cliente MQTT y ejecuta el modo correspondiente

    if args.mode == "pub":
        run_mqtt_publisher(BROKER, args.port, args.num_iter, args.topic_base)                   # publica tramas sintéticas en <topic_base>/telemetria
    else:
        run_mqtt_demo(BROKER, args.port, args.num_iter, args.topic_base,                        # si publish=True publica tramas sintéticas en <topic_base>/telemetria
                      publish=(args.mode == "both"))


if __name__ == "__main__":
    main()
