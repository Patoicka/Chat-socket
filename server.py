"""
server.py — Servidor de chat TCP multicliente con threading.

Usa únicamente la librería estándar de Python (socket y threading).
Escucha en 0.0.0.0:5000 para aceptar conexiones que llegan por la
interfaz de Tailscale (IP 100.x.y.z) desde otros dispositivos.

Protocolo: los mensajes se delimitan con '\n'. Esto resuelve el hecho
de que TCP es un *stream* de bytes y no respeta "mensajes": sin un
delimitador, dos mensajes pueden llegar pegados o uno partido en dos.
"""

import socket
import threading

# --- Configuración del servidor ---
HOST = "0.0.0.0"      # Escucha en todas las interfaces (incluida la de Tailscale)
PORT = 5050           # Puerto TCP (5000 lo ocupa el AirPlay de macOS)
ENCODING = "utf-8"    # Codificación de texto

# Lista de clientes conectados. Cada elemento es una tupla (socket, nombre).
# Se accede desde varios hilos, así que la protegemos con un lock.
clientes = []
clientes_lock = threading.Lock()


def broadcast(mensaje, emisor_sock=None):
    """
    Reenvía 'mensaje' (string, sin '\n' final) a todos los clientes
    conectados, excepto al 'emisor_sock' (el que lo envió).

    Si al escribir a un cliente ocurre un error, lo damos por desconectado
    y lo quitamos de la lista, sin que el servidor truene.
    """
    # Aseguramos el delimitador de fin de mensaje.
    datos = (mensaje + "\n").encode(ENCODING)

    # Lista de clientes muertos detectados durante el envío.
    muertos = []

    with clientes_lock:
        for sock, nombre in clientes:
            if sock is emisor_sock:
                continue  # No reenviamos el mensaje a quien lo originó
            try:
                sock.sendall(datos)
            except OSError:
                # El socket falló al enviar -> cliente desconectado
                muertos.append((sock, nombre))

        # Limpiamos los clientes muertos de la lista.
        for cliente in muertos:
            if cliente in clientes:
                clientes.remove(cliente)


def quitar_cliente(sock):
    """Quita un cliente de la lista (de forma segura) y devuelve su nombre."""
    nombre = None
    with clientes_lock:
        for cliente in list(clientes):
            if cliente[0] is sock:
                nombre = cliente[1]
                clientes.remove(cliente)
                break
    return nombre


def manejar_cliente(sock, direccion):
    """
    Atiende a un cliente en su propio hilo:
      1) Lee la PRIMERA línea, que es el nombre de usuario.
      2) Luego entra en bucle leyendo mensajes línea por línea
         y los reenvía (broadcast) a los demás.

    Maneja el problema del stream con un buffer: vamos acumulando los
    bytes recibidos y cortamos por cada '\n'.
    """
    buffer = ""        # Acumulador de texto pendiente de procesar
    nombre = None

    try:
        # Convertimos el socket en un objeto tipo archivo para leer cómodo,
        # pero aquí lo hacemos a mano con recv() para mostrar el buffer.

        # --- 1) Recibir el nombre de usuario (primera línea) ---
        while "\n" not in buffer:
            datos = sock.recv(1024)
            if not datos:
                # El cliente cerró antes de mandar el nombre.
                return
            buffer += datos.decode(ENCODING, errors="replace")

        # Separamos la primera línea (el nombre) del resto del buffer.
        nombre, buffer = buffer.split("\n", 1)
        nombre = nombre.strip()
        if not nombre:
            nombre = f"{direccion[0]}:{direccion[1]}"  # Nombre por defecto

        # Registramos el cliente en la lista compartida.
        with clientes_lock:
            clientes.append((sock, nombre))

        print(f"[+] {nombre} conectado desde {direccion[0]}:{direccion[1]}")
        broadcast(f"*** {nombre} se ha unido al chat ***", emisor_sock=sock)

        # --- 2) Bucle principal de recepción de mensajes ---
        while True:
            # Procesamos todas las líneas completas que ya tengamos en buffer.
            while "\n" in buffer:
                linea, buffer = buffer.split("\n", 1)
                linea = linea.rstrip("\r")  # Por si llega '\r\n'
                if linea:
                    print(f"{nombre}: {linea}")
                    broadcast(f"{nombre}: {linea}", emisor_sock=sock)

            # Leemos más datos del socket.
            datos = sock.recv(1024)
            if not datos:
                break  # recv vacío = el cliente cerró la conexión
            buffer += datos.decode(ENCODING, errors="replace")

    except (ConnectionResetError, OSError):
        # Conexión cortada bruscamente: lo tratamos como desconexión normal.
        pass
    finally:
        # Pase lo que pase, limpiamos el cliente y avisamos a los demás.
        nombre_final = quitar_cliente(sock) or nombre
        try:
            sock.close()
        except OSError:
            pass
        if nombre_final:
            print(f"[-] {nombre_final} desconectado")
            broadcast(f"*** {nombre_final} ha salido del chat ***")


def main():
    """Crea el socket servidor y acepta clientes en un bucle infinito."""
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # SO_REUSEADDR: permite reusar la dirección/puerto inmediatamente al
    # reiniciar el servidor, sin esperar el TIME_WAIT del sistema.
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    servidor.bind((HOST, PORT))
    servidor.listen()
    print(f"[*] Servidor escuchando en {HOST}:{PORT}")
    print("[*] Esperando conexiones (Ctrl+C para detener)...")

    try:
        while True:
            sock, direccion = servidor.accept()
            # Un hilo por cliente. daemon=True para que no bloquee al cerrar.
            hilo = threading.Thread(
                target=manejar_cliente,
                args=(sock, direccion),
                daemon=True,
            )
            hilo.start()
    except KeyboardInterrupt:
        print("\n[*] Cerrando servidor...")
    finally:
        servidor.close()


if __name__ == "__main__":
    main()
