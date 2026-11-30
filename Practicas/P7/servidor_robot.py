from asyncua.sync import Server


class SubHandler:
    """Se ejecuta automáticamente cada vez que cambia una variable suscrita."""
    def __init__(self, nombres):
        self.nombres = nombres          # NodeId -> nombre de la variable

    def datachange_notification(self, node, val, data):
        # OJO: aquí no se puede llamar a métodos del nodo (read_..., write_...)
        nombre = self.nombres.get(node.nodeid, str(node))
        print(f"{nombre} = {val}")


if __name__ == "__main__":
    server = Server()
    server.set_endpoint("opc.tcp://localhost:4840/freeopcua/server/")

    uri = "http://localhost/mynamespace"
    idx = server.register_namespace(uri)
    print(f"Espacio de nombres registrado: {uri} con índice: {idx}")

    # Creamos los 3 robots, cada uno con sus variables X e Y
    variables = []
    nombres = {}
    for n in range(1, 4):
        robot = server.nodes.objects.add_object(idx, f"Robot{n}")
        posx = robot.add_variable(idx, f"R{n}Pos_x", 0)
        posy = robot.add_variable(idx, f"R{n}Pos_y", 0)
        posx.set_writable()
        posy.set_writable()
        variables += [posx, posy]
        nombres[posx.nodeid] = f"R{n}Pos_x"
        nombres[posy.nodeid] = f"R{n}Pos_y"

    server.start()
    print("Servidor arrancado")

    sub = server.create_subscription(100, SubHandler(nombres))
    sub.subscribe_data_change(variables)

    try:
        while True:
            input()   # mantiene vivo el programa; Ctrl+C para salir
    except (KeyboardInterrupt, EOFError):
        print("\nParando servidor...")
    finally:
        sub.delete()
        server.stop()
