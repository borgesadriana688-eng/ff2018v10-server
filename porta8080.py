# Redireciona a porta 8080 (que o cliente pede) para a 3000 do servidor.
# Rode junto com o server.py:  python3 porta8080.py
import socket, threading
ORIGEM, DESTINO = 8080, 3000
def bombear(a, b):
    try:
        while True:
            d = a.recv(65536)
            if not d: break
            b.sendall(d)
    except Exception:
        pass
    finally:
        for s in (a, b):
            try: s.close()
            except Exception: pass
def atender(cli):
    try:
        srv = socket.create_connection(('127.0.0.1', DESTINO), timeout=10)
    except Exception:
        cli.close(); return
    threading.Thread(target=bombear, args=(cli, srv), daemon=True).start()
    threading.Thread(target=bombear, args=(srv, cli), daemon=True).start()
def main():
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(('0.0.0.0', ORIGEM)); s.listen(64)
    print(f'[8080] redirecionando 0.0.0.0:{ORIGEM} -> 127.0.0.1:{DESTINO}')
    while True:
        c, _ = s.accept(); threading.Thread(target=atender, args=(c,), daemon=True).start()
if __name__ == '__main__':
    main()
