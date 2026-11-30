import time
from asyncua.sync import Server

if __name__ == "__main__":
	# arrancamos el servidor
	server = Server()
	server.set_endpoint("opc.tcp://localhost:4840/freeopcua/server/")
	#creamos namespace, no es estrictamente necesario pero lo hacemos
	uri = "http://localhost/mynamespace"
	idx = server.register_namespace(uri)
	# cargamos definiciones en el espacio de nombres
	server.start()
	time.sleep(30)
	print("voy a crear los nuevos nodos")
	myobj = server.nodes.objects.add_object(idx, "MyObject")
	myvar = myobj.add_variable(idx, "MyVariable", 6.7)
	#hacemos la vble que sea de escritura por los clientes
	myvar.set_writable()
	# arrancamos cliente
	try:
		count = 0
		while True:
			time.sleep(1)
			count += 0.1
			myvar.write_value(count)
	finally:
		# cerramos conexión, eliminamos suscripciones, etc
		server.stop()
