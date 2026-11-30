# Importar biblioteca de Socket
import socket
import pickle

if __name__ == '__main__':

    # Creamos un objeto socket TCP
    conexion = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Definimos el puerto y la dirección IP del servidor al que nos vamos a conectar
    puerto = 12345
    direccion_ip = "127.0.0.1"

    # Establecemos un timeout para el socket, en segundos
    conexion.settimeout(5)
    
    # Establecemos una conexión con el servidor
    try:
        conexion.connect((direccion_ip, puerto))
    except socket.timeout:
        print ("La conexion ha espirado.")
    except socket.error as err:
        print (f"Error de conexion: {err}")
    
     

    while True:
        # Avisamos por pantalla que hay que escribir un mensaje
        mensaje = input("Escribe un mensaje para enviar al servidor (o 'FIN' para terminar):")
        conexion.send(mensaje.encode())
        if mensaje == "FIN":
            break    
        respuesta = conexion.recv(1024)
        if not respuesta:
            print("El servidor ha cerrado la conexión.")
            break
    
        if mensaje == "SERIALIZADA":
            data = pickle.loads(respuesta)
            print("Respuesta del servidor (deserializada):", data)
        else:
            print("Respuesta del servidor:", respuesta.decode())
    
    # Cerramos la conexión
    conexion.close()