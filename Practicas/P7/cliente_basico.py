from asyncua.sync import Client

if __name__ == "__main__":
    with Client("opc.tcp://localhost:4840/freeopcua/server/") as client:
        espacio_obj = client.nodes.root.get_children()
        print("los hijos a partir de la raiz son: ", espacio_obj)

        myvar = client.nodes.root.get_child(["0:Objects", "2:MyObject", "2:MyVariable"])

        result1 = myvar.read_data_value()   # lectura del DataValue completo
        print("el valor del dato es: ", result1)

        result2 = myvar.read_value()        # lectura como tipo Python
        print("el valor antes de escribir es: ", result2)

        myvar.set_value(1000.9)             # escritura de la variable

        result3 = myvar.read_value()
        print("el valor después de escribir: ", result3)

        obj = client.nodes.root.get_child(["0:Objects", "2:MyObject"])
        print("myobj is: ", obj)
