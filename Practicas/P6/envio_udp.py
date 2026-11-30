import socket
import time

server_address = ("127.0.0.1", 3000)
udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

valor = 0
try:
    while True:
        mensaje = str(valor)            # el entero se envía como texto: "0", "1", ...
        udp_socket.sendto(mensaje.encode(), server_address)
        print("Enviado:", mensaje)

        valor += 1
        if valor > 100:
            valor = 0
        time.sleep(1)
except KeyboardInterrupt:
    print("\nFin")
finally:
    udp_socket.close()
