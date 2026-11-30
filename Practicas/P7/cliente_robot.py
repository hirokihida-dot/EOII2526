import time
from asyncua.sync import Client

if __name__ == "__main__":
    with Client("opc.tcp://localhost:4840/freeopcua/server/") as client:
        # Obtenemos los nodos X e Y de los 3 robots
        r1x = client.nodes.root.get_child(["0:Objects", "2:Robot1", "2:R1Pos_x"])
        r1y = client.nodes.root.get_child(["0:Objects", "2:Robot1", "2:R1Pos_y"])
        r2x = client.nodes.root.get_child(["0:Objects", "2:Robot2", "2:R2Pos_x"])
        r2y = client.nodes.root.get_child(["0:Objects", "2:Robot2", "2:R2Pos_y"])
        r3x = client.nodes.root.get_child(["0:Objects", "2:Robot3", "2:R3Pos_x"])
        r3y = client.nodes.root.get_child(["0:Objects", "2:Robot3", "2:R3Pos_y"])

        v1, v2, v3 = 0, 201, 401   # valores iniciales de cada robot
        try:
            while True:
                r1x.write_value(v1)
                r1y.write_value(v1)
                r2x.write_value(v2)
                r2y.write_value(v2)
                r3x.write_value(v3)
                r3y.write_value(v3)
                print(f"R1={v1}  R2={v2}  R3={v3}")

                # incremento de 1 en 1; al llegar al tope vuelve al inicio del rango
                v1 = v1 + 1 if v1 < 200 else 0
                v2 = v2 + 1 if v2 < 400 else 201
                v3 = v3 + 1 if v3 < 600 else 401

                time.sleep(0.5)   # periodo de 500 ms
        except KeyboardInterrupt:
            print("\nCliente terminado")
