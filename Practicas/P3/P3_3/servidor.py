# Importar la bilbioteca de Socket
import socket
from datetime import datetime # Importamos la libreria datetime para obtener la fecha y hora actual
import time # Importamos la libreria time para poder hacer un sleep y simular un retraso en el servidor
import pickle # Importamos la libreria pickle para poder serializar y deserializar objetos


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
        print("Datos recibidos:", data.decode())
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
        elif mensaje == "Solicito mensaje serializado":
            # Datos a enviar (una lista de números)
            data = [1, 2, 3, 4, 5] 
            
            # Serializar los datos usando pickle.dumps ()
            data_serialized = pickle.dumps(data)
            
            #Enviar los datos serializados a traves del socket UDP
            udp_socket.sendto(data_serialized, client)
        else:
            # Enviar un mensaje de confirmación al cliente
            respuesta = "Mensaje recibido: " + mensaje
            udp_socket.sendto(respuesta.encode(), client)
        
              
        
    # Cerrar el socket
    udp_socket.close()