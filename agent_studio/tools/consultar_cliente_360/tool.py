"""Consulta la vista Cliente 360: resumen de la base, clientes de mayor valor en riesgo o la ficha de un cliente.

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
    """Lo que el agente decide en cada llamada."""
    modo: Literal["resumen", "top_riesgo", "cliente"] = Field(
        description="'resumen' = totales, valor en riesgo y segmentos; 'top_riesgo' = clientes con más valor en riesgo; "
                    "'cliente' = ficha y explicación de un cliente (requiere cliente_id o nombre)")
    linea: Optional[Literal["Pospago", "Prepago", "Todas"]] = Field(default="Todas", description="Filtrar por tipo de línea")
    cliente_id: Optional[str] = Field(default=None, description="ID del cliente, ej. C0000002")
    nombre: Optional[str] = Field(default=None, description="Nombre del cliente, ej. Gabo")
    n: Optional[int] = Field(default=10, description="Cantidad de clientes para top_riesgo (máximo 25)")


def run_tool(config: UserParameters, args: ToolParameters) -> Any:
    req = {"accion": args.modo, "linea": args.linea}
    if args.modo == "cliente":
        req.update({"cliente_id": args.cliente_id, "nombre": args.nombre})
    if args.modo == "top_riesgo":
        req["n"] = min(int(args.n or 10), 25)
    return _llamar_api(config, req)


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
