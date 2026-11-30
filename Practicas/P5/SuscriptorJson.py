import paho.mqtt.client as mqtt
import json

# Función de callback que se ejecuta cuandp se recibe un mensaje

def on_message(client, userdata, msg):
    # Decodificar el mensajae en Json
    message = json.loads(msg.payload.decode())

    # Obtener la temperatura y la hora del mensaje
    temperature = message["temperature"]
    timestamp = message["timestamp"]

    # Imprimir datos recibidos
    print(f"Mensaje recibido en {msg.topic}: Temperatura: {temperature}ºC, Hora: {timestamp}")

    # Conectar al broker
client = mqtt.Client()
client.connect("localhost", 1883, 60)

    # Suscribirse al tema
client.subscribe("fabrica/temperatura/sensor1")

    # Asignar la función de callback
client.on_message = on_message

    # Mantener la conexión para recibir mensajes
client.loop_forever()