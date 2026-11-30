import socket
import time
import random
import json

server_address = ("127.0.0.1", 3000)
udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

try:
    while True:
        valor = random.randint(0, 100)
        the_time = time.strftime("%H:%M:%S")
        the_msg = {'Sensor': 0, 'C_F': 'C', 'Value': valor.__str__(), 'Time': the_time}
        the_msg_str = json.dumps(the_msg)

        udp_socket.sendto(the_msg_str.encode(), server_address)
        print("Enviado:", the_msg_str)
        time.sleep(1)
except KeyboardInterrupt:
    print("\nFin")
finally:
    udp_socket.close()
