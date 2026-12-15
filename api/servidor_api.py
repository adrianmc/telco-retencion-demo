"""Plan B: la misma API de retencion_api.py servida como Application de Cloudera AI (no como Model).

Applications > New Application > Script: api/servidor_api.py
Acepta el mismo cuerpo que un Model ({"accessKey": ..., "request": {...}}) y responde igual
({"success": true, "response": {...}}), así las herramientas de Agent Studio no cambian: solo la URL.
Solo usa la librería estándar de Python más pandas/numpy.
"""
import importlib.util
import json
import os
from urllib.parse import parse_qs, urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "servidor-api v3"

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

    def _pedido_de_url(self):
        # Alternativa al cuerpo: ?request={"accion":"cliente","nombre":"Laura"}
        q = parse_qs(urlparse(self.path).query).get("request")
        return json.loads(q[0]) if q else None

    def do_GET(self):  # prueba desde el navegador; sin ?request= responde ping
        pedido = self._pedido_de_url() or {"accion": "ping"}
        self._responder(200, {"success": True, "version": VERSION, "response": _api.predecir(pedido)})

    def _leer_cuerpo(self):
        # El gateway de CAI (istio-envoy) reenvía el cuerpo en bloques (chunked), sin Content-Length
        if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
            partes = []
            while True:
                tam = int(self.rfile.readline().split(b";")[0].strip() or b"0", 16)
                if tam == 0:
                    self.rfile.readline()  # línea vacía final
                    break
                partes.append(self.rfile.read(tam))
                self.rfile.readline()  # CRLF al final de cada bloque
            return b"".join(partes)
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))

    def do_POST(self):
        try:
            crudo = self._leer_cuerpo()
            cuerpo = json.loads(crudo or b"{}")
            pedido = cuerpo.get("request", cuerpo) if isinstance(cuerpo, dict) else cuerpo
            pedido = pedido or self._pedido_de_url() or {}
            salida = {"success": True, "version": VERSION, "response": _api.predecir(pedido)}
            if not pedido:  # diagnóstico: qué llegó realmente desde el gateway
                salida["diagnostico"] = {"bytes_cuerpo": len(crudo), "ruta": self.path,
                                         "encabezados": {k: v for k, v in self.headers.items()
                                                         if k.lower() not in ("authorization", "cookie")}}
            self._responder(200, salida)
        except Exception as e:
            self._responder(400, {"success": False, "error": f"{type(e).__name__}: {e}"})

    def log_message(self, formato, *args):
        print("[servidor-api]", formato % args, flush=True)


puerto = int(os.environ.get("CDSW_APP_PORT", "8100"))
print(f"[servidor-api] escuchando en 127.0.0.1:{puerto}", flush=True)
ThreadingHTTPServer(("127.0.0.1", puerto), Manejador).serve_forever()
