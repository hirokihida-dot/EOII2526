#!/usr/bin/env python
# coding: utf-8


import tkinter as tk
import threading
import random
import time
import json
import paho.mqtt.client as mqtt

WINDOW_SIZE = 50
ROBOT_SIZE = 10

BROKER = "localhost"
PORT = 1883


class Robot(threading.Thread):
    def __init__(self, canvas, robot_id, name, color, start_pos):
        super().__init__()
        self.canvas = canvas
        self.robot_id = robot_id
        self.name = name
        self.color = color
        self.current_pos = start_pos
        self.target_pos = None # la recibiremos a través de MQTT
        self.robot_size = ROBOT_SIZE
        self._stop_event = threading.Event()
        self._target_received = threading.Event()  # Evento para indicar que se ha recibido el objetivo

        # Cada robot es un cliente suscriptor

        self.topic = f"{self.name}/target_pos"

        self.client = mqtt.Client(client_id = f"{self.name}_subscriber")

        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message

        # Callbacks MQTT
    def on_connect(self, client, userdata, flags, rc):
        if (rc == 0):
            print(f"{self.name} ({self.color}) - Conectado al broker con código de resultado: {rc}")
            self.client.subscribe(self.topic)
        else:
            print(f"{self.nanme} -  Error de conexión (rc ={rc})")
    def on_message(self, client, userdata, msg):
        # Decodificar el mensaje JSON
        message = json.loads(msg.payload.decode())
        self.target_pos = message["target_pos"]
        print(f"{self.name} ({self.color}) - Nuevo objetivo recibido: {self.target_pos}")
        self._target_received.set()  # Indicar que se ha recibido el objetivo      

    def run(self):

        # Conectar y arrancar el bucle de red en segundo plano

        self.client.connect(BROKER, PORT, 60)
        self.client.loop_start()

        # Esperar a recibir el objetivo

        while not self._target_received.wait(0.1):
            if self._stop_event.is_set():
                self._cerrar_mqtt()
                return
            
        print(f"{self.name} ({self.color}) - Iniciando en posición {self.current_pos} con objetivo {self.target_pos}")
        
        # El robot se representa como un círculo en el canvas
        self.robot_shape = self.canvas.create_oval(
            self.current_pos[0] * self.robot_size, self.current_pos[1] * self.robot_size, 
            (self.current_pos[0] + 1) *  self.robot_size, (self.current_pos[1] + 1) * self.robot_size,
            fill=self.color
        )
        # representamos el objetivo
        self.target_shape = self.canvas.create_rectangle(
            self.target_pos[0] * self.robot_size, self.target_pos[1] * self.robot_size, 
            (self.target_pos[0] + 1) *  self.robot_size, (self.target_pos[1] + 1) * self.robot_size,
            fill=self.color)

        while self.current_pos != self.target_pos and not self._stop_event.is_set():
            self.move_towards_target()
            self.update_position_on_canvas()
            time.sleep(0.5)  # Pausa para simular el movimiento
            
        if not self._stop_event.is_set():
            print(f"{self.name} ({self.color}) - Ha llegado a la posición {self.target_pos}!")
            self._cerrar_mqtt()

    def _cerrar_mqtt(self):
        self.client.loop_stop()
        self.client.disconnect()
        print(f"{self.name} ({self.color}) - Desconectado del broker MQTT.")

    def move_towards_target(self):
        # Mover en el eje X
        if self.current_pos[0] < self.target_pos[0]:
            self.current_pos[0] += 1
        elif self.current_pos[0] > self.target_pos[0]:
            self.current_pos[0] -= 1

        # Mover en el eje Y
        if self.current_pos[1] < self.target_pos[1]:
            self.current_pos[1] += 1
        elif self.current_pos[1] > self.target_pos[1]:
            self.current_pos[1] -= 1

    def update_position_on_canvas(self):
        # Actualizar la posición del robot en el canvas
        self.canvas.coords(
            self.robot_shape,
            self.current_pos[0] * self.robot_size, self.current_pos[1] * self.robot_size,
            (self.current_pos[0] + 1) * self.robot_size, (self.current_pos[1] + 1) * self.robot_size
        )

    def stop(self):
        self._stop_event.set()

class RobotSimulatorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador de Robots")

        # Crear el canvas donde los robots se moverán
        self.canvas = tk.Canvas(self.root, width=ROBOT_SIZE*WINDOW_SIZE, height=ROBOT_SIZE*WINDOW_SIZE)
        self.canvas.pack()

        # Botón para iniciar la simulación
        self.start_button = tk.Button(self.root, text="Iniciar Simulación", command=self.start_simulation)
        self.start_button.pack(pady=10)

        # Publicador MQTT creado en el constructor
        self.publisher_client = mqtt.Client(client_id="Publisher")
        self.publisher_client.connect(BROKER, PORT, 60)
        self.publisher_client.loop_start()

        # Crear los robots y mostrar su posición inicial
        self.robots = [
            Robot(self.canvas, 1, "Robot1", "red", [1, 1]),
            Robot(self.canvas, 2, "Robot2", "green", [48, 1]),
            Robot(self.canvas, 3, "Robot3", "blue", [1, 48])
        ]
        self.targets = {
            "Robot1": [15,5], "Robot2": [20, 30], "Robot3": [40, 40]
        }
        self.display_initial_positions()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def display_initial_positions(self):
        # Dibujar los robots en su posición inicial (sin que se muevan aún)
        for robot in self.robots:
            robot.robot_shape = self.canvas.create_oval(
                robot.current_pos[0] * robot.robot_size, robot.current_pos[1] * robot.robot_size,
                (robot.current_pos[0] + 1) * robot.robot_size, (robot.current_pos[1] + 1) * robot.robot_size,
                fill=robot.color
            )

    # Publicamos los objetivos en JSON para cada robot
    def publish_targets(self):
        for robot in self.robots:
            target_pos = self.targets[robot.name]
            message = json.dumps({"target_pos": target_pos})
            self.publisher_client.publish(f"{robot.name}/target_pos", message, qos=1, retain=True)
            print(f"Publicado objetivo para {robot.name}: {target_pos}")

    def start_simulation(self):
        # Eliminar las formas iniciales del canvas
        for robot in self.robots:
            self.canvas.delete(robot.robot_shape)
        self.publish_targets()  # Publicar los objetivos antes de iniciar la simulación
        # Iniciar los threads de los robots para que empiecen a moverse
        for robot in self.robots:
            robot.start()
        # Deshabilitar el boton para que solo se pueda hacer una simulacion
        self.start_button["state"] = "disabled"
    
    def stop_simulation(self):
        # Detener todos los robots (opcional)
        for robot in self.robots:
            robot.stop()

    def on_closing(self):
        # Detener la simulación y cerrar la ventana. y cerrar la conexión MQTT del publicador
        self.stop_simulation
        self.publisher_client.loop_stop()
        self.publisher_client.disconnect()
        self.root.destroy()

# Crear la ventana principal y ejecutar el simulador
root = tk.Tk()
app = RobotSimulatorApp(root)
root.mainloop()




