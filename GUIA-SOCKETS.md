# Guía para aprender Sockets en Python 🐍🔌

Una guía práctica basada en el chat TCP que construimos (`server.py` y `client.py`),
pensada para entender **qué es un socket** y **cómo funciona cada parte del código**.

---

## Índice

1. [¿Qué es un socket?](#1-qué-es-un-socket)
2. [Tipos de conexiones](#2-tipos-de-conexiones)
3. [El modelo Cliente–Servidor](#3-el-modelo-clienteservidor)
4. [El ciclo de vida de un socket](#4-el-ciclo-de-vida-de-un-socket)
5. [El problema del "stream" en TCP](#5-el-problema-del-stream-en-tcp)
6. [Explicación del `server.py`](#6-explicación-del-serverpy)
7. [Explicación del `client.py`](#7-explicación-del-clientpy)
8. [Concurrencia: por qué usamos hilos (threading)](#8-concurrencia-por-qué-usamos-hilos-threading)
9. [Glosario rápido](#9-glosario-rápido)
10. [Ejercicios para seguir aprendiendo](#10-ejercicios-para-seguir-aprendiendo)

---

## 1. ¿Qué es un socket?

Un **socket** (en español, "enchufe" o "zócalo") es un **punto de comunicación** que
permite que dos programas se envíen datos a través de una red. Es la interfaz que te
da el sistema operativo para usar la red, igual que un archivo es la interfaz para
usar el disco.

La analogía clásica es el **teléfono**:

- Cada teléfono es un **socket**.
- El **número de teléfono** es la combinación de **IP + puerto**.
- Para hablar, alguien **llama** (cliente) y alguien **contesta** (servidor).
- Mientras dura la llamada, ambos pueden **hablar y escuchar** (enviar y recibir).

Un socket se identifica con dos datos:

| Dato | Qué es | Ejemplo |
|------|--------|---------|
| **IP** | La dirección del dispositivo en la red | `100.98.108.54` (tu Mac en Tailscale) |
| **Puerto** | Un "canal" numérico dentro del dispositivo (0–65535) | `5050` (el que usamos) |

> 💡 Por eso el puerto 5000 nos dio error: el AirPlay de macOS ya lo estaba usando.
> Dos programas no pueden "escuchar" en el mismo puerto al mismo tiempo, igual que
> dos personas no pueden tener el mismo número de teléfono.

---

## 2. Tipos de conexiones

### 2.1. Por el protocolo de transporte: TCP vs UDP

Esta es la distinción más importante.

| | **TCP** (el que usamos) | **UDP** |
|---|---|---|
| Tipo | Orientado a **conexión** | Sin conexión |
| Fiabilidad | Garantiza que los datos lleguen y **en orden** | No garantiza nada (se pueden perder/desordenar) |
| Analogía | Una **llamada telefónica** | Echar **cartas al buzón** |
| Velocidad | Más lento (verifica todo) | Más rápido (no verifica) |
| Uso típico | Chat, web, correo, archivos | Videojuegos, streaming, llamadas en vivo |
| En código | `socket.SOCK_STREAM` | `socket.SOCK_DGRAM` |

Para un **chat** queremos que **todos los mensajes lleguen y en orden**, así que TCP
es la elección correcta. Por eso en el código verás `socket.SOCK_STREAM`.

### 2.2. Por la familia de direcciones: IPv4 vs IPv6

- **IPv4** → direcciones tipo `100.98.108.54`. En código: `socket.AF_INET`. **(la que usamos)**
- **IPv6** → direcciones más largas tipo `2806:105e:10::1`. En código: `socket.AF_INET6`.

### 2.3. Resumen de nuestro socket

Cuando escribimos:

```python
socket.socket(socket.AF_INET, socket.SOCK_STREAM)
```

Estamos diciendo: *"créame un socket de **IPv4** (`AF_INET`) que use **TCP** (`SOCK_STREAM`)"*.

---

## 3. El modelo Cliente–Servidor

Casi toda comunicación por sockets sigue este modelo:

- **Servidor:** es pasivo. Se queda **esperando** ("escuchando") a que alguien se
  conecte. Tiene una IP y un puerto **fijos y conocidos**.
- **Cliente:** es activo. **Inicia** la conexión hacia la IP y puerto del servidor.

En nuestro chat:

```
        TU MAC                                    WINDOWS
 ┌──────────────────────┐
 │  server.py (servidor)│◄───────── red Tailscale ──────── client.py (cliente)
 │   escucha en :5050   │                                   "ch3lino"
 │          ▲           │
 │          │           │
 │  client.py (cliente) │   ← tú también te conectas como cliente
 │     "Alejandro"      │
 └──────────────────────┘
```

El **servidor no participa en la charla**: solo **recibe** los mensajes y los
**reparte** (broadcast) a los demás. Por eso, para chatear tú también corres un cliente.

---

## 4. El ciclo de vida de un socket

Los pasos son siempre los mismos. Vale la pena memorizarlos:

### En el SERVIDOR:

```
socket()  →  bind()  →  listen()  →  accept()  →  recv()/send()  →  close()
```

1. **`socket()`** — crea el socket.
2. **`bind()`** — le asigna una IP y un puerto ("reservo el número de teléfono").
3. **`listen()`** — lo pone a escuchar conexiones entrantes.
4. **`accept()`** — espera y **acepta** una conexión; devuelve un socket NUEVO para
   hablar con ese cliente en concreto.
5. **`recv()` / `send()`** — recibe y envía datos.
6. **`close()`** — cierra.

### En el CLIENTE:

```
socket()  →  connect()  →  send()/recv()  →  close()
```

1. **`socket()`** — crea el socket.
2. **`connect()`** — se conecta a la IP y puerto del servidor.
3. **`send()` / `recv()`** — envía y recibe.
4. **`close()`** — cierra.

> 🔑 Detalle clave: el `accept()` del servidor devuelve **un socket nuevo por cada
> cliente**. El socket original sigue escuchando para aceptar más clientes. Por eso
> un servidor puede atender a muchos a la vez.

---

## 5. El problema del "stream" en TCP

Este es el concepto que más confunde al principio, y nuestro código lo resuelve.

TCP es un **stream** (flujo continuo) de bytes. **NO respeta "mensajes".** Esto
significa que si el cliente envía:

```
"Hola"
"¿Cómo estás?"
```

El servidor, al hacer `recv()`, podría recibir cualquiera de estas cosas:

- `"Hola¿Cómo estás?"`  ← los dos mensajes **pegados**
- `"Ho"` y luego `"la¿Cómo es"` y luego `"tás?"`  ← mensajes **partidos**

TCP solo garantiza que los **bytes lleguen en orden**, pero no te dice "dónde termina
un mensaje y empieza el otro".

### La solución: un delimitador + un buffer

Nosotros acordamos que **cada mensaje termina con un salto de línea `\n`**. Y al recibir,
vamos **acumulando** todo en un `buffer` y lo **cortamos por cada `\n`**:

```python
buffer += datos.decode("utf-8")      # acumulamos lo que llega
while "\n" in buffer:                  # mientras haya un mensaje completo...
    linea, buffer = buffer.split("\n", 1)  # cortamos la primera línea
    # 'linea' es un mensaje completo; 'buffer' guarda lo que sobró
```

Así:
- Si llega un mensaje **partido**, el `while` no entra hasta que llegue el `\n` que falta.
- Si llegan dos mensajes **pegados**, el `while` los separa uno por uno.

Este patrón está tanto en el servidor como en el cliente. **Es el corazón del programa.**

---

## 6. Explicación del `server.py`

### 6.1. La lista de clientes y el `lock`

```python
clientes = []
clientes_lock = threading.Lock()
```

`clientes` es la lista de todos los conectados. Como **varios hilos** la tocan a la
vez (uno por cliente), usamos un **`Lock`** (candado) para que no la modifiquen dos
hilos al mismo tiempo y se corrompa. Esto se llama **exclusión mutua**.

```python
with clientes_lock:      # adquiere el candado
    clientes.append(...) # solo un hilo a la vez puede estar aquí
# al salir del 'with', el candado se libera automáticamente
```

> Sin el lock, dos hilos podrían intentar modificar la lista a la vez y provocar
> errores aleatorios y difíciles de reproducir (*race conditions*).

### 6.2. La función `broadcast()` — repartir mensajes

```python
def broadcast(mensaje, emisor_sock=None):
    datos = (mensaje + "\n").encode("utf-8")   # añadimos el delimitador y pasamos a bytes
    with clientes_lock:
        for sock, nombre in clientes:
            if sock is emisor_sock:
                continue                        # no se lo reenviamos a quien lo mandó
            try:
                sock.sendall(datos)
            except OSError:
                muertos.append((sock, nombre))  # si falla, está desconectado
```

Puntos importantes:
- **`.encode("utf-8")`**: los sockets envían **bytes**, no texto. Hay que convertir
  el `str` a `bytes`. UTF-8 permite enviar acentos, ñ, emojis, etc.
- **`sendall()`**: garantiza que se envíen **todos** los bytes (a diferencia de
  `send()`, que podría enviar solo una parte).
- **`emisor_sock`**: así no te reenvías tu propio mensaje a ti mismo.
- **`try/except`**: si un cliente se cayó, no truena el servidor; lo marcamos como
  muerto y lo quitamos.

### 6.3. La función `manejar_cliente()` — un hilo por cliente

Esta función se ejecuta **en un hilo independiente para cada cliente**. Hace dos cosas:

**a) Recibe el nombre (la primera línea):**

```python
while "\n" not in buffer:
    datos = sock.recv(1024)          # lee hasta 1024 bytes
    if not datos:                    # recv vacío = el cliente cerró
        return
    buffer += datos.decode("utf-8")
nombre, buffer = buffer.split("\n", 1)   # la 1ª línea es el nombre
```

**b) Bucle de mensajes:** usa el patrón buffer + `\n` que vimos, y por cada línea
completa hace `broadcast()`.

**c) El bloque `finally` — limpieza:**

```python
finally:
    nombre_final = quitar_cliente(sock)   # lo saca de la lista
    sock.close()                          # cierra el socket
    broadcast(f"*** {nombre_final} ha salido del chat ***")
```

El `finally` se ejecuta **pase lo que pase** (desconexión normal, error, etc.). Así
el servidor **nunca truena** cuando un cliente se va: simplemente lo limpia y avisa
a los demás. Esto cumple el requisito de "manejar desconexiones sin que truene".

### 6.4. El `main()` — montar el servidor

```python
servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
servidor.bind((HOST, PORT))     # HOST = "0.0.0.0", PORT = 5050
servidor.listen()

while True:
    sock, direccion = servidor.accept()         # espera un cliente
    hilo = threading.Thread(target=manejar_cliente,
                            args=(sock, direccion), daemon=True)
    hilo.start()                                 # lo atiende en su propio hilo
```

- **`"0.0.0.0"`**: significa "escucha en **todas** las interfaces de red", incluida la
  de Tailscale. Si pusiéramos `"127.0.0.1"`, solo aceptaría conexiones de la propia
  máquina y el Windows **nunca** podría entrar.
- **`SO_REUSEADDR`**: permite reiniciar el servidor y volver a usar el puerto de
  inmediato, sin esperar el tiempo de espera del sistema (`TIME_WAIT`).
- **`accept()` en un `while True`**: acepta clientes infinitamente, uno tras otro.

---

## 7. Explicación del `client.py`

### 7.1. Conectarse

```python
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((SERVER_IP, SERVER_PORT))    # "100.98.108.54", 5050
```

`connect()` inicia la conexión al servidor. Si el servidor no está corriendo o la
IP/puerto no coinciden, aquí salta `ConnectionRefusedError` (lo que veías como
"No se pudo conectar").

### 7.2. Enviar el nombre como primera línea

```python
nombre = input("Escribe tu nombre: ").strip()
sock.sendall((nombre + "\n").encode("utf-8"))
```

Coincide con lo que el servidor espera leer primero. El `\n` es clave: marca el fin
del nombre.

### 7.3. Dos tareas a la vez: el hilo receptor

Un chat necesita hacer **dos cosas al mismo tiempo**:
- **Escuchar** mensajes que llegan (en cualquier momento).
- **Enviar** lo que tú escribes.

Si lo hiciéramos en un solo flujo, al quedarte esperando en `input()` no podrías
recibir mensajes. La solución: un **hilo aparte** solo para recibir.

```python
hilo = threading.Thread(target=recibir_mensajes, args=(sock,), daemon=True)
hilo.start()        # corre en paralelo
```

El **hilo principal** se queda en el bucle de enviar:

```python
while True:
    texto = input()                 # espera que escribas
    if texto.strip().lower() == "salir":
        break
    sock.sendall((texto + "\n").encode("utf-8"))
```

Y el **hilo receptor** usa el mismo patrón buffer + `\n` para imprimir lo que llega:

```python
def recibir_mensajes(sock):
    buffer = ""
    while True:
        datos = sock.recv(1024)
        if not datos:               # el servidor cerró
            break
        buffer += datos.decode("utf-8")
        while "\n" in buffer:
            linea, buffer = buffer.split("\n", 1)
            print(linea)
```

> **`daemon=True`**: hace que el hilo muera automáticamente cuando el programa
> principal termina. Sin esto, el programa podría quedarse "colgado" al salir.

---

## 8. Concurrencia: por qué usamos hilos (threading)

Un **hilo** (thread) es una línea de ejecución dentro de un programa. Permite hacer
varias cosas "a la vez".

Lo usamos en **dos lugares**:

1. **En el servidor:** un hilo por cada cliente. Así el servidor puede atender a
   muchos clientes simultáneamente sin que uno bloquee a los demás.
2. **En el cliente:** un hilo para recibir + el hilo principal para enviar.

El precio de la concurrencia es que hay que **proteger los datos compartidos** (por
eso el `Lock` en el servidor para la lista de clientes).

---

## 9. Glosario rápido

| Término | Significado |
|---------|-------------|
| **Socket** | Punto de comunicación de red (IP + puerto) |
| **TCP** | Protocolo fiable y ordenado, orientado a conexión |
| **UDP** | Protocolo rápido sin garantías |
| **IP** | Dirección de un dispositivo en la red |
| **Puerto** | Canal numérico (0–65535) dentro de un dispositivo |
| **`bind()`** | Asignar IP+puerto a un socket servidor |
| **`listen()`** | Poner el servidor a esperar conexiones |
| **`accept()`** | Aceptar una conexión entrante (da un socket nuevo) |
| **`connect()`** | El cliente inicia conexión al servidor |
| **`recv()` / `send()`** | Recibir / enviar bytes |
| **`sendall()`** | Enviar **todos** los bytes garantizado |
| **Buffer** | Memoria donde acumulamos bytes hasta tener un mensaje completo |
| **Broadcast** | Reenviar un mensaje a todos los clientes |
| **Stream** | Flujo continuo de bytes sin separación de "mensajes" |
| **Thread (hilo)** | Línea de ejecución paralela |
| **Lock** | Candado que evita que dos hilos toquen un dato a la vez |
| **`encode()` / `decode()`** | Convertir texto ⇄ bytes |
| **`0.0.0.0`** | "Escucha en todas las interfaces de red" |

---

## 10. Ejercicios para seguir aprendiendo

Pequeñas mejoras para practicar, de menor a mayor dificultad:

1. **Eco propio:** haz que tu propio mensaje también te aparezca a ti (pista: quita el
   filtro `emisor_sock` o imprime localmente lo que envías).
2. **Hora en cada mensaje:** añade la hora `[14:35]` antes de cada mensaje con el
   módulo `datetime`.
3. **Comando `/usuarios`:** que el cliente pueda escribir `/usuarios` y el servidor
   le responda la lista de conectados.
4. **Mensajes privados:** un comando `/privado <nombre> <texto>` que envíe solo a esa
   persona.
5. **Historial:** que el servidor guarde los últimos 10 mensajes en un archivo y se
   los mande a quien acaba de entrar.
6. **Reto grande:** reescribe el servidor usando `asyncio` en vez de `threading` (otra
   forma de manejar concurrencia, sin hilos).

---

> 📚 **Para profundizar:**
> - Documentación oficial de Python: https://docs.python.org/es/3/library/socket.html
> - Tutorial de Real Python sobre sockets: https://realpython.com/python-sockets/
> - "Beej's Guide to Network Programming" (en inglés, una biblia clásica): https://beej.us/guide/bgnet/
