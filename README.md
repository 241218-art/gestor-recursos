# Gestor de recursos con cgroups v2 y systemd

Proyecto 9 · Sistemas Operativos · UNAMBA · Escuela de Informática y Sistemas
Integrantes: Hugo zuniga candenas, Josué Atauje hurtado
Integrado con: G5 (Control Radial y Soporte Servidor), puerto **3005**

## Qué hace

En un servidor Linux, un programa que se descontrola puede gastar toda la CPU o toda la memoria y tumbar a los demás.
Este gestor usa los **cgroups v2** del kernel para ponerle un tope a cada servicio:

- Lanza un proceso (`systemd-run`) o un contenedor (Docker) con límites de CPU, memoria y procesos.
- Cambia esos límites **en caliente**, sin reiniciar.
- Mide el consumo real leyendo `/sys/fs/cgroup` (`cpu.stat`, `memory.current`, `pids.current`, `memory.events`).
- Corre como **demonio de systemd** con una API REST, y un panel dentro de la interfaz de G5 lo usa.

```
Navegador ──► Interfaz de G5 (Astro, :3005) ──► puente en su servidor ──► API del gestor (FastAPI, 127.0.0.1:8600) ──► gestor.py ──► cgroups v2
                                                  (guarda el token)          demonio gestor-recursos.service           docker update / systemctl set-property
```

## Estructura

```
src/                  código (gestor.py, api.py) y la integración con G5
  integracion-g5/     panel "Recursos", puente a la API y parche del botón
systemd/              gestor-recursos.service
scripts/              setup.sh (instala el demonio, con firewall opcional)
docs/                 informe y evidencias (capturas)
slides/               diapositivas
```

## Requisitos

Ubuntu con cgroups v2 y systemd, Python 3, Docker y `sudo`. Probado en Ubuntu 26.04.1 LTS (VM de 2 núcleos).
Funciona solo en Linux, porque los cgroups son del kernel de Linux.

## 1. Instalar el demonio

```bash
git clone https://github.com/241218-art/gestor-recursos
cd gestor-recursos
sudo GESTOR_TOKEN=TU_TOKEN_LARGO bash scripts/setup.sh
```

Para activar también el firewall (ufw): `sudo GESTOR_TOKEN=TU_TOKEN_LARGO bash scripts/setup.sh --firewall`.
Si no pones `GESTOR_TOKEN`, se genera uno al azar y se guarda en `/etc/gestor-recursos.env` (permisos 600).

El script copia el código a `/opt/gestor-recursos`, crea el entorno de Python (sin usar `apt`), instala el servicio, lo habilita para que arranque solo y lo enciende.

Comprobar:

```bash
sudo systemctl status gestor-recursos --no-pager
sudo systemctl is-enabled gestor-recursos
curl -H "X-Token: TU_TOKEN_LARGO" http://localhost:8600/metricas/azuracast
curl -i http://localhost:8600/metricas/azuracast        # sin token: 401
```

La API escucha solo en `127.0.0.1:8600`. No uses un puerto entre 8000 y 8499 si tienes AzuraCast, porque lo reserva para sus emisoras.

## 2. Usar el gestor por terminal

```bash
sudo python3 src/gestor.py crear NOMBRE "stress-ng --cpu 2 --timeout 40s" --cpu 20 --mem 256 --pids 100
sudo python3 src/gestor.py contenedor NOMBRE nginx --cpu 50 --mem 128
sudo python3 src/gestor.py limites NOMBRE --cpu 80 --mem 1500 --pids 300
sudo python3 src/gestor.py metricas NOMBRE
sudo python3 src/gestor.py listar
sudo python3 src/gestor.py detener NOMBRE
sudo python3 src/gestor.py --json metricas NOMBRE
```

`--cpu` es el porcentaje de un núcleo (150 = un núcleo y medio), `--mem` va en MB.

## 3. API REST

Todas las rutas piden la cabecera `X-Token`. Documentación interactiva: `http://localhost:8600/docs`.

| Método | Ruta | Acción |
|---|---|---|
| GET | `/unidades` | contenedores en ejecución |
| POST | `/procesos` | lanza un proceso con límites |
| POST | `/contenedores` | lanza un contenedor con límites |
| PUT | `/limites/{nombre}` | cambia los límites en caliente |
| GET | `/metricas/{nombre}` | consumo real del cgroup |
| DELETE | `/unidades/{nombre}` | detiene y elimina |

## 4. Integración con la interfaz de G5

Se hace sobre una **copia** de su repositorio (https://github.com/emilio2025/radio-epiis-unamba). El original no se toca.

```bash
git clone https://github.com/emilio2025/radio-epiis-unamba.git radio-epiis-integrado
bash src/integracion-g5/integrar.sh radio-epiis-integrado
cd radio-epiis-integrado
cp .env.example .env      # completar DB_PASSWORD, AZURACAST_URL, AZURACAST_ESTACION, AZURACAST_KEY
cat >> .env <<'EOF'
PORT=3005
AVISAR_TUNEL=no
GESTOR_URL=http://127.0.0.1:8600
GESTOR_TOKEN=TU_TOKEN_LARGO
GESTOR_UNIDADES=azuracast,mysql-radio
EOF
npm install && npm run db:instalar && npm run build && npm start
```

Abrir `http://localhost:3005/login` (administrador de prueba del repositorio de G5) y entrar a **Recursos**.
Se agregaron tres cosas: la página `recursos.astro`, el puente `api/recursos/[...ruta].ts` y el botón de la barra superior (`Navbar.patch`).
El puente guarda el token en el servidor, deja ver el consumo a cualquier usuario con sesión y solo deja cambiar límites al administrador.
Solo acepta las unidades de `GESTOR_UNIDADES`.

## 5. Pruebas

**Recuperación (`kill -9`):**

```bash
sudo systemctl show -p MainPID --value gestor-recursos
sudo kill -9 $(sudo systemctl show -p MainPID --value gestor-recursos)
sleep 4
sudo systemctl status gestor-recursos --no-pager
sudo systemctl show -p MainPID --value gestor-recursos
```

El número de proceso cambia y el servicio sigue en `active (running)` (`Restart=always`, `RestartSec=2`).

**Arranque automático:** `sudo systemctl reboot -i`, y después `systemctl status gestor-recursos`.

**Un proceso descontrolado, sin límite y con límite:**

```bash
stress-ng --cpu 2 --timeout 30s > /dev/null 2>&1 &
sleep 6
ps -eo pcpu,comm | awk '/stress-ng/ {s+=$1} END {print "CPU total de stress-ng:", s, "%"}'
wait
sudo python3 src/gestor.py crear estres "stress-ng --cpu 2 --timeout 30s" --cpu 20 --mem 256 --pids 100
sleep 6
ps -eo pcpu,comm | awk '/stress-ng/ {s+=$1} END {print "CPU total de stress-ng:", s, "%"}'
sudo python3 src/gestor.py metricas estres
```

## 6. Resultados medidos

| Prueba | Antes | Después |
|---|---|---|
| CPU de un proceso descontrolado (2 hilos) | 187.2 % | 19.9 % (`cpu.max = 20000 100000`) |
| CPU del propio demonio, con el panel abierto | 49.7 % | 6.6 % (se evitó repetir `docker inspect` en cada lectura) |
| Latencia de la página de G5 (promedio de 10 peticiones) | 5 ms normal, 6 ms con el proceso sin límite | 6 ms con el proceso limitado |
| Recuperación tras `kill -9` | | vuelve en unos 2 s con otro PID |
| Arranque tras reiniciar la VM | | el demonio está activo sin intervención |

La latencia de una página liviana casi no cambia, porque el planificador de Linux reparte la CPU de forma justa.
Lo que cambia es cuánta CPU puede tomar cada servicio.
Las capturas están en `docs/evidencias/`.

## Seguridad

- La API pide `X-Token` en todas las rutas (401 si falta) y escucha solo en `127.0.0.1`.
- El token está en `/etc/gestor-recursos.env` con permisos 600, y no se guarda en este repositorio.
- El servicio tiene sus propios límites: `CPUQuota=50%`, `MemoryMax=256M`, `TasksMax=100`.
- Los nombres se validan con una expresión regular antes de pasarlos a otros comandos, y no se usa shell.
- El firewall (`ufw`) deja entrar solo 22, 80, 443, 3005 y 8000-8499. Docker publica sus propios puertos y se salta ufw.

## Limitaciones

- Solo funciona en Linux con cgroups v2. En Windows o Mac, Docker corre dentro de una máquina virtual y estos cgroups no se ven.
- No mide servicios que corren en plataformas como Railway, porque ahí no hay acceso a los cgroups del servidor.
- Los límites de memoria bajos pueden hacer que el kernel mate procesos (OOM). Con AzuraCast se usaron límites altos (150 %, 3000 MB, 1000 procesos).
- `mysql-radio` no arrancaba solo tras reiniciar; se corrigió con `docker update --restart unless-stopped mysql-radio`.
