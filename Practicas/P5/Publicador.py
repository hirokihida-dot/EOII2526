import paho.mqtt.client as mqtt

# Conectar al broker

client = mqtt.Client()
client.connect("localhost", 1883, 60)

# Publicar un mensaje en un tema
client.publish("fabrica/temperatura/sensor1", "23.5ºC")

#client.disconnect()