import paho.mqtt.client as mqtt

# Definir funcion de callback cuando se recibe un mensaje
def on_message(client, userdata, msg):
    print(f"Mensaje recibido en {msg.topic}: {msg.payload.decode()}")

# Conectar al broker
client = mqtt.Client()
client.connect("localhost", 1883, 60)

# Suscribirse a un tema
client.subscribe("fabrica/temperatura/sensor1")

# Asignar la función de callback
client.on_message = on_message

# Mmantener conexión
client.loop_forever()