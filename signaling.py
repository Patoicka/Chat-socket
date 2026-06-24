"""
signaling.py — Servidor de SEÑALIZACIÓN para WebRTC.

¿Qué hace? WebRTC envía el video/audio/chat DIRECTAMENTE entre los dos
navegadores (peer-to-peer). Pero antes, los navegadores tienen que ponerse
de acuerdo: intercambiar su "oferta/respuesta" (SDP) y sus rutas de red
(candidatos ICE). Ese intercambio inicial es lo que reenvía este servidor.

Es, básicamente, el mismo "broadcast" de tu chat de texto: recibe un mensaje
de un navegador y lo reenvía al otro. La diferencia es que ahora hablamos por
WebSockets (que es lo que los navegadores saben usar), no por sockets TCP crudos.

Requiere:  pip3 install websockets
Se ejecuta en el MAC:  python3 signaling.py
"""

import asyncio
import websockets

HOST = "0.0.0.0"   # Escucha en todas las interfaces (incluida la de Tailscale)
PORT = 6060

# Conjunto de navegadores conectados (para este demo, 2 personas).
peers = set()


async def manejar(websocket, *_):
    """
    Atiende a un navegador conectado.
    Todo lo que reciba de uno, lo reenvía al/los OTRO(S). Igualito que el
    broadcast del chat de texto, pero aquí los "mensajes" son datos de
    conexión WebRTC (offer, answer, candidatos ICE).

    El '*_' al final hace que funcione con varias versiones de la librería
    websockets (algunas pasan un segundo argumento 'path' y otras no).
    """
    peers.add(websocket)
    print(f"[+] Navegador conectado. Total: {len(peers)}")

    # Avisamos a este peer cuántos hay (para saber si ya puede llamar).
    try:
        if len(peers) >= 2:
            # Notificamos a TODOS que ya hay 2 -> se puede iniciar la llamada.
            await broadcast_estado()

        async for mensaje in websocket:
            # Reenviamos el mensaje a todos los demás navegadores.
            for otro in list(peers):
                if otro is not websocket:
                    try:
                        await otro.send(mensaje)
                    except websockets.ConnectionClosed:
                        pass
    except websockets.ConnectionClosed:
        pass
    finally:
        peers.discard(websocket)
        print(f"[-] Navegador desconectado. Total: {len(peers)}")
        await broadcast_estado()


async def broadcast_estado():
    """Informa a todos cuántos peers hay conectados."""
    aviso = '{"type":"estado","peers":%d}' % len(peers)
    for p in list(peers):
        try:
            await p.send(aviso)
        except websockets.ConnectionClosed:
            pass


async def main():
    print(f"[*] Servidor de señalización en ws://{HOST}:{PORT}")
    print("[*] Abre index.html en cada dispositivo (Ctrl+C para detener)...")
    async with websockets.serve(manejar, HOST, PORT):
        await asyncio.Future()  # corre para siempre


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] Servidor detenido.")
