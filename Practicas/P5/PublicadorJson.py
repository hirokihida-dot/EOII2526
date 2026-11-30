import paho.mqtt.client as mqtt
import json
import time
from datetime import datetime

# Conectar al broker
client = mqtt.Client()
client.connect("localhost", 1883, 60)

# Función para publicar un mensaje en formato JSON
def publish_temperature(temperature):
    # Crear el mensaje en formato JSON
    message = {
        "temperature": temperature,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    # Publicar el mensaje en el tema
    client.publish("fabrica/temperatura/sensor1", json.dumps(message))

# Publicar varios mensajes con distitnas temperaturas
for temp in [22.5, 23.0, 23.5]:
    publish_temperature(temp)
    time.sleep(2)  # Esperar entre cada publicacion

# Desconectar del broker
client.disconnect()