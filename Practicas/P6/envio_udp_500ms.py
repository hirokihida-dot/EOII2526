import socket
import time
import random

server_address = ("127.0.0.1", 3000)
udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

try:
    while True:
        valor = random.randint(0, 100)
        udp_socket.sendto(str(valor).encode(), server_address)
        print("Enviado:", valor)
        time.sleep(0.5)
except KeyboardInterrupt:
    print("\nFin")
finally:
    udp_socket.close()
