"""API REST del gestor de recursos. Corre como demonio de systemd (ver systemd/ y scripts/).

Cada ruta llama a una funcion de gestor.py. Todas piden la cabecera X-Token.
"""
import hmac, os

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

import gestor

TOKEN = os.environ.get("GESTOR_TOKEN", "")                                          # clave de acceso
ORIGENES = os.environ.get("GESTOR_ORIGENES", "http://localhost:3005").split(",")    # paginas que pueden llamar a la API
cabecera = APIKeyHeader(name="X-Token", auto_error=False)


def auth(token: str = Depends(cabecera)):
    """Rechaza (401) si falta el token, es incorrecto o el servidor no tiene GESTOR_TOKEN."""
    if not TOKEN or not hmac.compare_digest(token or "", TOKEN):
        raise HTTPException(401, "token incorrecto o GESTOR_TOKEN sin definir")


app = FastAPI(title="API del gestor de recursos", dependencies=[Depends(auth)])
app.add_middleware(CORSMiddleware, allow_origins=ORIGENES, allow_methods=["*"], allow_headers=["*"])


class Limites(BaseModel):
    """Cuerpo de las peticiones que ponen limites."""
    cpu: int = Field(50, ge=1, le=10000, description="porcentaje de un nucleo")
    mem: int = Field(256, ge=6, description="memoria maxima en MB")
    pids: int = Field(100, ge=1, description="maximo de procesos")


class Proceso(Limites):
    nombre: str
    comando: str


class Contenedor(Limites):
    nombre: str
    imagen: str


def llamar(f, *args):
    """Ejecuta una funcion del gestor y convierte sus errores en errores HTTP."""
    try:
        r = f(*args)
    except FileNotFoundError:
        raise HTTPException(404, "no se encontro la unidad o su cgroup")
    except ValueError as e:
        raise HTTPException(400, str(e))
    if r.get("ok") is False:
        raise HTTPException(400, r["salida"])
    return r


@app.get("/unidades")
def listar():
    """Contenedores en ejecucion."""
    return llamar(gestor.listar)


@app.post("/procesos")
def crear(d: Proceso):
    """Lanza un proceso con limites."""
    return llamar(gestor.crear, d.nombre, d.comando, d.cpu, d.mem, d.pids)


@app.post("/contenedores")
def contenedor(d: Contenedor):
    """Lanza un contenedor con limites."""
    return llamar(gestor.contenedor, d.nombre, d.imagen, d.cpu, d.mem, d.pids)


@app.put("/limites/{nombre}")
def limites(nombre: str, d: Limites):
    """Cambia los limites en caliente."""
    return llamar(gestor.limites, nombre, d.cpu, d.mem, d.pids)


@app.get("/metricas/{nombre}")
def metricas(nombre: str):
    """Consumo real leido del cgroup."""
    return llamar(gestor.metricas, nombre)


@app.delete("/unidades/{nombre}")
def detener(nombre: str):
    """Detiene y elimina la unidad."""
    return llamar(gestor.detener, nombre)
