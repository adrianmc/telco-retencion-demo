"""Plan B: la misma API de retencion_api.py servida como Application de Cloudera AI (no como Model).

Applications > New Application > Script: api/servidor_api.py
Acepta el mismo cuerpo que un Model ({"accessKey": ..., "request": {...}}) y responde igual
({"success": true, "response": {...}}), así las herramientas de Agent Studio no cambian: solo la URL.
Solo usa la librería estándar de Python más pandas/numpy.
"""
import importlib.util
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    _RAIZ = Path(__file__).resolve().parents[1]
except NameError:  # las Applications de Cloudera AI ejecutan el script en un kernel sin __file__
    _RAIZ = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw"))

_spec = importlib.util.spec_from_file_location("retencion_api", _RAIZ / "api" / "retencion_api.py")
_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_api)


class Manejador(BaseHTTPRequestHandler):
    def _responder(self, codigo, cuerpo):
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):  # prueba rápida desde el navegador
        self._responder(200, {"success": True, "response": _api.predecir({"accion": "ping"})})

    def do_POST(self):
        try:
            largo = int(self.headers.get("Content-Length", 0))
            cuerpo = json.loads(self.rfile.read(largo) or b"{}")
            pedido = cuerpo.get("request", cuerpo) if isinstance(cuerpo, dict) else cuerpo
            self._responder(200, {"success": True, "response": _api.predecir(pedido)})
        except Exception as e:
            self._responder(400, {"success": False, "error": f"{type(e).__name__}: {e}"})

    def log_message(self, formato, *args):
        print("[servidor-api]", formato % args, flush=True)


puerto = int(os.environ.get("CDSW_APP_PORT", "8100"))
print(f"[servidor-api] escuchando en 127.0.0.1:{puerto}", flush=True)
ThreadingHTTPServer(("127.0.0.1", puerto), Manejador).serve_forever()
