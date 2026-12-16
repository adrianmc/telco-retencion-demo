"""Devuelve el enlace para descargar en CSV o XLSX la lista de clientes de una campaña.

Herramienta de Agent Studio (Cloudera AI). Llama al Model 'retencion-api'.
El agente nunca calcula cifras: todas salen de los modelos ya entrenados.
"""
import argparse
import json
from typing import Any, List, Literal, Optional

import requests
from pydantic import BaseModel, Field


class UserParameters(BaseModel):
    """Configuración que el agente NO decide (se llena una vez en Agent Studio)."""
    model_url: str = Field(description="URL de la API de retención (Application retencion-api-app), ej. https://retencionapi.<dominio>/")
    access_key: str = Field(description="Access Key (solo si la API es un Model; con la Application, cualquier valor)")
    api_token: Optional[str] = Field(default=None, description="API key del workbench con audiencia Application (Bearer)")


def _llamar_api(config: UserParameters, request: dict) -> str:
    headers = {"Content-Type": "application/json"}
    if config.api_token:
        headers["Authorization"] = f"Bearer {config.api_token}"
    r = requests.post(config.model_url, json={"accessKey": config.access_key, "request": request},
                      headers=headers, timeout=60)
    r.raise_for_status()
    data = r.json()
    resp = data.get("response", data)  # el Model de Cloudera AI envuelve la salida en "response"
    return json.dumps(resp, ensure_ascii=False)


class ToolParameters(BaseModel):
    """Usar los MISMOS parámetros con que se llamó a optimizar_campana."""
    presupuesto_rd: float = Field(description="Presupuesto en pesos dominicanos, ej. 20000000")
    ofertas: Optional[List[Literal["bono", "descuento", "equipo"]]] = Field(default=None, description="Ofertas permitidas. Vacío = todas")
    linea: Optional[Literal["Pospago", "Prepago", "Todas"]] = Field(default="Todas", description="Tipo de línea")
    provincia: Optional[str] = Field(default=None, description="Provincia, si se filtró")


def run_tool(config: UserParameters, args: ToolParameters) -> Any:
    req = {"accion": "campana", "presupuesto": args.presupuesto_rd, "ofertas": args.ofertas,
           "linea": None if args.linea == "Todas" else args.linea, "provincia": args.provincia, "top_n": 0}
    data = json.loads(_llamar_api(config, req))
    res = data.get("resultado", {})
    return json.dumps({"ok": data.get("ok", False), "clientes": res.get("resumen", {}).get("clientes_objetivo"),
                       "url_descarga": res.get("url_descarga"),
                       "formato": "La página permite descargar CSV y XLSX"}, ensure_ascii=False)


OUTPUT_KEY = "tool_output"
"""Marca que Agent Studio usa para leer la salida de la herramienta."""

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-params", required=True, help="JSON con UserParameters")
    parser.add_argument("--tool-params", required=True, help="JSON con ToolParameters")
    args = parser.parse_args()
    config = UserParameters(**json.loads(args.user_params))
    params = ToolParameters(**json.loads(args.tool_params))
    output = run_tool(config, params)
    print(OUTPUT_KEY, output)
