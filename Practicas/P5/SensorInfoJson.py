import paho.mqtt.client as mqtt
import json

# Definir la clase SensorInfo

class SensorInfo:
    def __init__(self, name, location):
        self.name = name
        self.location = location

# Funcion de callback que se ejecuta cuando se recibe un mensaje
def on_message(client, userdata, msg):
    # Decodificar el mensaje JSON
    message = json.loads(msg.payload.decode())
    temperature = message["temperature"]
    timestamp = message["timestamp"]

    # Acceder a los datos del objeto SensorInfo (userdata)
    print(f"Mensaje recibido en {msg.topic} : Temperatura: {temperature}ºC, Hora: {timestamp}")
    print(f"Información del sensor: Nombre - {userdata.name}, Ubicación - {userdata.location}")


# Crear una instancia del cliente MQTT
client = mqtt.Client()

# Crear una instancia de la clase SensorInfo
sensor_info = SensorInfo("Sensor_Temp_01", "Planta 1")

# Establecer la instancia de la clase como user_data
client.user_data_set(sensor_info)

# Asignar la función de callback
client.on_message = on_message

# Conectar al broker
client.connect("localhost", 1883, 60)

# Suscribirse al tema
client.subscribe("fabrica/temperatura/sensor1")

# Mantener la conexión para recibir mensajes
client.loop_forever()