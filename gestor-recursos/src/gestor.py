#!/usr/bin/env python3
"""Gestor de recursos con cgroups v2 y systemd. Ejecutar con sudo.

Pone limites de CPU, memoria y procesos a un proceso (systemd-run) o a un
contenedor (Docker), los cambia en caliente y mide el consumo leyendo los
archivos del cgroup que crea el kernel en /sys/fs/cgroup.
"""
import argparse, json, os, re, shlex, shutil, subprocess, time

CG = "/sys/fs/cgroup"                          # raiz de cgroups v2
NOMBRE = r"[A-Za-z0-9][A-Za-z0-9_.-]*"         # nombres permitidos (evita opciones como -rf)
IMAGEN = r"[A-Za-z0-9][A-Za-z0-9_.:/@-]*"      # nombres de imagen Docker


def check(valor, patron=NOMBRE):
    """Rechaza valores raros antes de pasarlos a otros comandos."""
    if not re.fullmatch(patron, valor):
        raise ValueError(f"valor no valido: {valor}")


def run(*cmd):
    """Ejecuta un comando (sin shell) y devuelve {ok, salida}."""
    r = subprocess.run(cmd, capture_output=True, text=True)
    return {"ok": r.returncode == 0, "salida": (r.stdout + r.stderr).strip()}


def docker_id(nombre):
    """Devuelve el ID largo del contenedor, o None si no es un contenedor."""
    if not shutil.which("docker"):
        return None
    r = subprocess.run(["docker", "inspect", "-f", "{{.Id}}", nombre], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def ruta(nombre):
    """Carpeta del cgroup de la unidad: contenedor Docker o servicio de systemd."""
    id = docker_id(nombre)
    if id:
        for p in (f"{CG}/system.slice/docker-{id}.scope", f"{CG}/docker/{id}"):
            if os.path.isdir(p):
                return p
    return f"{CG}/system.slice/{nombre}.service"


def leer(base, archivo):
    """Lee un archivo del cgroup (cpu.max, memory.current, pids.max...)."""
    with open(f"{base}/{archivo}") as f:
        return f.read()


def usec(base):
    """Microsegundos de CPU usados hasta ahora (primer campo de cpu.stat)."""
    return int(leer(base, "cpu.stat").split()[1])


def crear(nombre, comando, cpu=50, mem=256, pids=100):
    """Lanza un proceso como unidad de systemd con limites (CPUQuota, MemoryMax, TasksMax)."""
    check(nombre)
    return run("systemd-run", f"--unit={nombre}", "-p", f"CPUQuota={cpu}%", "-p", f"MemoryMax={mem}M",
               "-p", "MemorySwapMax=0", "-p", f"TasksMax={pids}", *shlex.split(comando))


def contenedor(nombre, imagen, cpu=50, mem=256, pids=100):
    """Lanza un contenedor Docker con los mismos tres limites."""
    check(nombre)
    check(imagen, IMAGEN)
    return run("docker", "run", "-d", "--name", nombre, f"--cpus={cpu / 100}", f"--memory={mem}m",
               f"--memory-swap={mem}m", f"--pids-limit={pids}", imagen)


def limites(nombre, cpu=50, mem=256, pids=100):
    """Cambia los limites sin reiniciar: docker update o systemctl set-property."""
    check(nombre)
    if docker_id(nombre):
        return run("docker", "update", f"--cpus={cpu / 100}", f"--memory={mem}m",
                   f"--memory-swap={mem}m", f"--pids-limit={pids}", nombre)
    return run("systemctl", "set-property", f"{nombre}.service", f"CPUQuota={cpu}%",
               f"MemoryMax={mem}M", f"TasksMax={pids}")


def metricas(nombre):
    """Mide el consumo real leyendo el cgroup. La ruta se busca una sola vez (1 docker inspect)."""
    check(nombre)
    b = ruta(nombre)
    # CPU %: diferencia de usage_usec en 1 segundo, sobre el tiempo transcurrido
    c0, t0 = usec(b), time.time()
    time.sleep(1)
    cpu = (usec(b) - c0) / ((time.time() - t0) * 1e6) * 100
    ev = dict(l.split() for l in leer(b, "memory.events").splitlines())   # incluye oom_kill
    return {"nombre": nombre, "cgroup": b, "cpu_uso": round(cpu, 1),
            "cpu_max": leer(b, "cpu.max").strip(),
            "memoria_mb": round(int(leer(b, "memory.current")) / 1048576, 1),
            "memoria_max": leer(b, "memory.max").strip(),
            "procesos": int(leer(b, "pids.current")), "pids_max": leer(b, "pids.max").strip(),
            "oom_kill": int(ev["oom_kill"])}


def listar():
    """Nombres de los contenedores en ejecucion."""
    r = run("docker", "ps", "--format", "{{.Names}}") if shutil.which("docker") else {"ok": False}
    return {"contenedores": r["salida"].split() if r["ok"] else []}


def detener(nombre):
    """Detiene y elimina un contenedor o una unidad de systemd."""
    check(nombre)
    if docker_id(nombre):
        return run("docker", "rm", "-f", nombre)
    r = run("systemctl", "stop", f"{nombre}.service")
    subprocess.run(["systemctl", "reset-failed", f"{nombre}.service"], capture_output=True)
    return r


def imprimir(r):
    """Muestra el resultado en texto legible (sin --json)."""
    if "salida" in r:
        print(r["salida"])
    elif "cpu_uso" in r:
        print(f"cgroup:        {r['cgroup']}")
        print(f"cpu_uso:       {r['cpu_uso']:.1f} %   (cpu.max = {r['cpu_max']})")
        print(f"memoria_uso:   {r['memoria_mb']:.1f} MB   (memory.max = {r['memoria_max']})")
        print(f"procesos:      {r['procesos']}   (pids.max = {r['pids_max']})")
        print(f"eventos_oom:   {r['oom_kill']}")
    else:
        print("\n".join(r["contenedores"]))


def con_limites(q):
    """Opciones --cpu, --mem y --pids compartidas por varios comandos."""
    q.add_argument("--cpu", type=int, default=50, help="porcentaje de un nucleo")
    q.add_argument("--mem", type=int, default=256, help="memoria maxima en MB")
    q.add_argument("--pids", type=int, default=100, help="maximo de procesos")


def principal():
    """Interfaz de terminal: un subcomando por accion."""
    p = argparse.ArgumentParser(description="Gestor de recursos con cgroups v2 y systemd")
    p.add_argument("--json", action="store_true", help="muestra el resultado en JSON")
    s = p.add_subparsers(dest="cmd", required=True)

    q = s.add_parser("crear", help="proceso con limites (systemd-run)")
    q.add_argument("nombre"); q.add_argument("comando"); con_limites(q)
    q.set_defaults(f=lambda a: crear(a.nombre, a.comando, a.cpu, a.mem, a.pids))

    q = s.add_parser("contenedor", help="contenedor Docker con limites")
    q.add_argument("nombre"); q.add_argument("imagen"); con_limites(q)
    q.set_defaults(f=lambda a: contenedor(a.nombre, a.imagen, a.cpu, a.mem, a.pids))

    q = s.add_parser("limites", help="cambia los limites en caliente")
    q.add_argument("nombre"); con_limites(q)
    q.set_defaults(f=lambda a: limites(a.nombre, a.cpu, a.mem, a.pids))

    q = s.add_parser("metricas", help="muestra el consumo leyendo el cgroup")
    q.add_argument("nombre"); q.set_defaults(f=lambda a: metricas(a.nombre))

    q = s.add_parser("listar", help="lista los contenedores en ejecucion")
    q.set_defaults(f=lambda a: listar())

    q = s.add_parser("detener", help="detiene y elimina")
    q.add_argument("nombre"); q.set_defaults(f=lambda a: detener(a.nombre))

    a = p.parse_args()
    try:
        r = a.f(a)
    except FileNotFoundError:
        r = {"ok": False, "salida": "No se encontro la unidad o su cgroup (puede haber terminado, por ejemplo por un OOM)."}
    except ValueError as e:
        r = {"ok": False, "salida": str(e)}
    print(json.dumps(r, ensure_ascii=False, indent=2)) if a.json else imprimir(r)


if __name__ == "__main__":
    principal()
