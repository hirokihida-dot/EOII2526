# Importar biblioteca de Socket 
import socket
from datetime import datetime
import time
import pickle





if __name__ == '__main__':

    # Creamos un objeto socket TCP
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Definimos el puerto y la dirección IP en la que el servidor va a escuchar las conexiones entrantes
    puerto = 12345
    direccion_ip = "127.0.0.1"


    # Enlazamos el objeto socket al puert y dirección IP
    servidor.bind((direccion_ip, puerto))
   

    while True:

        # Ponemos el servidor en modo escucha para aceptar conexiones entrantes
        servidor.listen(1)
        # Establecemos un tiempo de espera de 30 segundos para aceptar conexiones entrantes
        servidor.settimeout(30)
        
        print("Esperando conexiones entrantes...")

        # Aceptamos una conexión entrante
        try:
            conexion, direccion = servidor.accept()
        except socket.timeout:
            print("La espera de conexión ha espirado.")
            break
        except socket.error as err:
            print(f"Error de conexión: {err}")
            
            

        while True:
         

            print("Conexión establecida desde:", direccion)
            # Establecemos un tiempo de espera de 5 segundos para recibir datos del cliente
            conexion.settimeout(5)  

            # Recibimos datos del cliente
            try:
                datos_recibidos = conexion.recv(1024)
            except socket.timeout:
                print("La recepción de datos ha espirado.")
                break
            except socket.error as err:
                print(f"Error de recepción de datos: {err}")
                
                

            mensaje = datos_recibidos.decode().strip()

            if mensaje == "FIN":
                print("Recibido FIN por parte del cliente", datos_recibidos.decode())
                print("Cerrando el servidor...")
                break
            elif mensaje == "HORA":
                # Obtenemos la hora actual
                hora_actual = datetime.now().time()
                # convertir hora actual en string con formato hh:mm:ss
                respuesta = hora_actual.strftime("%H:%M:%S").encode()

            elif mensaje == "SERIALIZADA":
                respuesta = pickle.dumps([1, 2, 3, 4, 5])
            else:
                respuesta = ("Mensaje recibido: " + mensaje).encode()
            print("Datos recibidos:", datos_recibidos.decode())
            
            # Enviamos una respuesta al cliente
            conexion.send(respuesta)

        # Enviamos mensaje de espera a otro cliente
        print ("Conexion cerrada, esperando otro cliente...")

           

            

    # Cerramos la conexión con el cliente
    conexion.close()
    servidor.close()