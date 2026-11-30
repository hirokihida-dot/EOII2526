import socket # Importamos la libreria socket 
from datetime import datetime # Importamos la libreria datetime para obtener la fecha y hora actual
import pickle # Importamos la libreria pickle para poder serializar y deserializar objetos


if __name__ == '__main__':

    # Crear un socket UDP
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    # Establecer un tiempo de espera de 5 segundos
    udp_socket.settimeout(5)
    
    # Obtener la dirección IP y el puerto del servidor
    server_address = ('localhost', 10000) # Cambia el puerto según sea necesario

     # Enviar mensajes al servidor

    while True:

        # Leer un mensaje desde pantalla
        mensaje = input("Escribe un mensaje: ")

        # Convertir el mensaje a bytes y enviarlo al servidor
        udp_socket.sendto(mensaje.encode(), server_address)

        # Si escribirmos FIN, terminamos el cliente
        if mensaje == "FIN":
            print("Cerrando el cliente...")
            break
        if mensaje == "Solicito mensaje serializado":
            # Recibir los datos a través del socket UDP
            data, server = udp_socket.recvfrom(4096)

            # Deserializar los datos usando pickle.loads()
            data_deserialized = pickle.loads(data)

            #Im primir los datos deserializados
            print("Datos deserializados recibidos del servidor:", data_deserialized)
        else:
            try:
                # Recibir una respuesta del servidor
                data, server = udp_socket.recvfrom(4096)
                print("Recibido del servidor:", data.decode())
            except socket.timeout:
                # Si el servidor no responde en 5 segundos, mostramos un mensaje de error
                print("Error: El servidor no ha respondido en 5 segundos.")

    # Cerrar el socket
    udp_socket.close()