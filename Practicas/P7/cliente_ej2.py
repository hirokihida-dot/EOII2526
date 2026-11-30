import time
import random
from asyncua.sync import Client

if __name__ == "__main__":
    with Client("opc.tcp://localhost:4840/freeopcua/server/") as client:
        myvar = client.nodes.root.get_child(["0:Objects", "2:MyObject", "2:MyVariable"])

        try:
            while True:
                valor = random.uniform(-100.0, 100.0)   # aleatorio en [-100.0, 100.0]
                myvar.write_value(valor)
                print(f"Cliente escribe: {valor:.4f}")
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nCliente terminado")
