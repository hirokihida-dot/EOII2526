import time
from asyncua.sync import Server

if __name__ == "__main__":
    server = Server()
    server.set_endpoint("opc.tcp://localhost:4840/freeopcua/server/")

    uri = "http://localhost/mynamespace"
    idx = server.register_namespace(uri)

    server.start()
    time.sleep(30)
    print("voy a crear los nuevos nodos")

    myobj = server.nodes.objects.add_object(idx, "MyObject")
    myvar = myobj.add_variable(idx, "MyVariable", 6.7)
    myvar.set_writable()

    print("Servidor arrancado en opc.tcp://localhost:4840/freeopcua/server/")

    try:
        while True:
            time.sleep(1)
            # solo LEEMOS la variable, ya no escribimos sobre ella
            print("Valor de MyVariable:", myvar.read_value())
    except KeyboardInterrupt:
        print("\nParando servidor...")
    finally:
        server.stop()
