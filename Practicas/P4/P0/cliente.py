# Importar biblioteca de Socket
import socket

if __name__ == '__main__':

    # Creamos un objeto socket TCP
    conexion = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Definimos el puerto y la dirección IP del servidor al que nos vamos a conectar
    puerto = 12345
    direccion_ip = "127.0.0.1"

    # Establecemos una conexión con el servidor
    conexion.connect((direccion_ip, puerto))

    # Enviamos un mensaje al servidor
    message = "Hola, servidor!"
    conexion.sendall(message.encode())

    # Recibimos una respuesta del servidor
    respuesta = conexion.recv(1024)

    print ("Respuesta del servidor:", respuesta.decode())

    # Cerramos la conexión
    conexion.close()