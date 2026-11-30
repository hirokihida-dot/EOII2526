# Importar la bilbioteca de Socket
import socket
from datetime import datetime # Importamos la libreria datetime para obtener la fecha y hora actual
import time # Importamos la libreria time para poder hacer un sleep y simular un retraso en el servidor
# Establecemos un tiempo de espera de 5 segundos para recibir mensajes del cliente



if __name__ == '__main__':

    # Crear un socket UDP
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    # Obtener la dirección IP y el puerto del servidor
    server_address = ('localhost', 10000) # Cambia el puerto según sea necesario

    # Enlazar el socket a la dirección y puerto del servidor
    udp_socket.bind(server_address)

    # Recibir un mensajes de cliente hasta que escriba FIN
    
    while True:
        data, client = udp_socket.recvfrom(4096)
        print("Recibido del cliente:", data.decode())
        mensaje = data.decode()
        if mensaje == "FIN":
                    print("Recibido FIN por parte del cliente", data.decode())
                    print("Cerrando el servidor...")
                    break
        elif mensaje == "HORA":
            # Obtener la hora actual
            hora_actual = datetime.now().time() 
            # Convertir la hora actual en un string con formato hh:mm:ss
            respuesta = hora_actual.strftime("%H:%M:%S")
            # Enviar la respuesta al cliente
            udp_socket.sendto(respuesta.encode(), client)
        elif mensaje == "ERROR":
              time.sleep(6)  # Simular un retraso de 6 segundos para provocar un timeout en el cliente
        else:
            # Enviar un mensaje de confirmación al cliente
            respuesta = "Mensaje recibido: " + mensaje
            udp_socket.sendto(respuesta.encode(), client)
        
              
        
    # Cerrar el socket
    udp_socket.close()