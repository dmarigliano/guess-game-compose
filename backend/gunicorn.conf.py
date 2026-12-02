from psycopg2 import InterfaceError, OperationalError

bind = "0.0.0.0:5000"
workers = 1
worker_class = "sync"


def pre_request(worker, req):
    # O jogo conserva uma conexão por processo. A sonda verifica essa mesma sessão.
    if req.path != "/health":
        return
    try:
        with worker.wsgi.db.conn as connection, connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except (InterfaceError, OperationalError):
        worker.log.warning("Conexão com o Postgres perdida. Reiniciando o worker.")
        worker.alive = False
        raise
