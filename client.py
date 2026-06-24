"""
client.py — Cliente de chat TCP por terminal.

Se conecta al servidor por su IP de Tailscale (constante SERVER_IP).
Tiene dos hilos de trabajo:
  - Un hilo RECEPTOR que lee del socket e imprime los mensajes entrantes.
  - El hilo PRINCIPAL que lee lo que tú escribes en el teclado y lo envía.

Igual que el servidor, delimita los mensajes con '\n' y usa un buffer
por líneas para manejar correctamente el stream TCP.
"""

import socket
import threading
import sys

# --- Configuración del cliente ---
# Cambia esto por la IP de Tailscale (100.x.y.z) del dispositivo servidor.
SERVER_IP = "100.98.108.54"
SERVER_PORT = 5050
ENCODING = "utf-8"


def recibir_mensajes(sock):
    """
    Hilo receptor: lee continuamente del socket y va imprimiendo cada
    línea completa que llega. Usa un buffer para rearmar los mensajes
    partidos o separar los que vengan pegados.
    """
    buffer = ""
    try:
        while True:
            datos = sock.recv(1024)
            if not datos:
                # recv vacío = el servidor cerró la conexión.
                print("\n[*] El servidor cerró la conexión.")
                break
            buffer += datos.decode(ENCODING, errors="replace")

            # Imprimimos todas las líneas completas disponibles.
            while "\n" in buffer:
                linea, buffer = buffer.split("\n", 1)
                linea = linea.rstrip("\r")
                if linea:
                    print(linea)
    except OSError:
        # El socket se cerró mientras leíamos: salimos en silencio.
        pass
    finally:
        # Forzamos la salida del programa cuando se pierde la conexión.
        print("[*] Pulsa Enter para salir.")


def main():
    # Creamos el socket y conectamos al servidor.
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((SERVER_IP, SERVER_PORT))
    except OSError as e:
        print(f"[!] No se pudo conectar a {SERVER_IP}:{SERVER_PORT} -> {e}")
        sys.exit(1)

    print(f"[*] Conectado a {SERVER_IP}:{SERVER_PORT}")

    # --- 1) Pedir el nombre y enviarlo como PRIMERA línea ---
    nombre = input("Escribe tu nombre: ").strip()
    if not nombre:
        nombre = "Anónimo"
    sock.sendall((nombre + "\n").encode(ENCODING))

    # --- 2) Lanzar el hilo receptor ---
    hilo = threading.Thread(target=recibir_mensajes, args=(sock,), daemon=True)
    hilo.start()

    print("[*] Ya puedes chatear. Escribe 'salir' para terminar.\n")

    # --- 3) Bucle principal: leer del teclado y enviar ---
    try:
        while True:
            try:
                texto = input()
            except EOFError:
                # Ctrl+D: terminamos.
                break

            if texto.strip().lower() == "salir":
                break

            if texto:
                # Enviamos el mensaje con su delimitador '\n'.
                sock.sendall((texto + "\n").encode(ENCODING))
    except KeyboardInterrupt:
        # Ctrl+C: salida limpia.
        pass
    finally:
        print("[*] Saliendo del chat...")
        sock.close()


if __name__ == "__main__":
    main()
