# Importar biblioteca de Socket 
import socket
from datetime import datetime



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
        
        print("Esperando conexiones entrantes...")

        # Aceptamos una conexión entrante
        conexion, direccion = servidor.accept()

        while True:
         

            print("Conexión establecida desde:", direccion)

            # Recibimos datos del cliente
            datos_recibidos = conexion.recv(1024)
            mensaje = datos_recibidos.decode().strip()
            if not datos_recibidos:
                print("Cliente desconectado")
                break
            if mensaje == "FIN":
                print("Recibido FIN por parte del cliente", datos_recibidos.decode())
                print("Cerrando el servidor...")
                break
            elif mensaje == "HORA":
                # Obtenemos la hora actual
                hora_actual = datetime.now().time()
                # convertir hora actual en string con formato hh:mm:ss
                respuesta = hora_actual.strftime("%H:%M:%S")
            else:
                respuesta = "Mensaje recibido: " + mensaje
            print("Datos recibidos:", datos_recibidos.decode())
            
            # Enviamos una respuesta al cliente
            conexion.send(respuesta.encode())

        # Enviamos mensaje de espera a otro cliente
        print ("Conexion cerrada, esperando otro cliente...")

           

            

    # Cerramos la conexión con el cliente
    conexion.close()
    servidor.close()