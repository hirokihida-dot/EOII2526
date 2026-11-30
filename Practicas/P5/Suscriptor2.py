import paho.mqtt.client as mqtt

# Configuración del broker MQTT
broker_address = "localhost"
topic = "fabrica/temperatura/#"

# Función de callback para cuando se recibe un mensaje
def on_message(client, userdata, message):
    print(f"Mensaje recibido en el tema {message.topic}: {message.payload.decode()}")

# Crear un clietne MQTT
client = mqtt.Client("SuscriptorGeneralTemperatura")

# Conectar al broker
client.connect(broker_address)

# Suscribirse a todos los temas bajo 'fabrica/temperatura/'
client.subscribe(topic)

# Asignar la función de callback
client.on_message = on_message

# Mantener al suscriptor activo para recibir mensajes
print(f"Suscrito a todos los temas de {topic}. Esperando mensajes... ")
client.loop_forever()