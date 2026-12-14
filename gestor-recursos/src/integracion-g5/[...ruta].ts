// Puente hacia el gestor de recursos (cgroups v2, Proyecto 9 de Sistemas Operativos).
// El token del gestor se queda en el servidor: el navegador solo habla con /api/recursos/*.
//  · GET  metricas/NOMBRE  → consumo de CPU, memoria y procesos del contenedor
//  · PUT  limites/NOMBRE   → cambia los límites en caliente (solo administrador)
import { seguro, json, error, cuerpo } from '../../../lib/http';

const URL_GESTOR = (process.env.GESTOR_URL ?? 'http://127.0.0.1:8600').replace(/\/$/, '');
const TOKEN = process.env.GESTOR_TOKEN ?? '';
const PERMITIDAS = (process.env.GESTOR_UNIDADES ?? 'azuracast,mysql-radio').split(',').map((s) => s.trim());

async function gestor(ruta: string, metodo = 'GET', datos?: unknown) {
  if (!TOKEN) return error(409, 'Falta GESTOR_TOKEN en el archivo .env');
  let r: Response;
  try {
    r = await fetch(`${URL_GESTOR}/${ruta}`, {
      method: metodo,
      headers: { 'X-Token': TOKEN, 'Content-Type': 'application/json' },
      body: datos ? JSON.stringify(datos) : undefined,
      signal: AbortSignal.timeout(8000),
    });
  } catch {
    return error(503, 'El gestor de recursos no responde', 'Enciende la API del gestor (puerto 8600).');
  }
  const d: any = await r.json().catch(() => ({}));
  if (!r.ok) return error(r.status, typeof d.detail === 'string' ? d.detail : 'El gestor rechazó la petición');
  return json(d);
}

const partes = (ctx: any) => String(ctx.params.ruta ?? '').split('/');

export const GET = seguro(async (ctx) => {
  const [accion, nombre] = partes(ctx);
  if (accion === 'metricas' && PERMITIDAS.includes(nombre)) return gestor(`metricas/${nombre}`);
  return error(404, 'Ruta no válida');
});

export const PUT = seguro(async (ctx) => {
  if (ctx.locals.usuario?.rol !== 'administrador')
    return error(403, 'Esta acción es solo para administradores', 'Pídele a un administrador que cambie los límites.');
  const [accion, nombre] = partes(ctx);
  if (accion !== 'limites' || !PERMITIDAS.includes(nombre)) return error(404, 'Ruta no válida');
  const d: any = await cuerpo(ctx.request);
  const [cpu, mem, pids] = [Number(d.cpu), Number(d.mem), Number(d.pids)];
  if (![cpu, mem, pids].every((n) => Number.isInteger(n) && n > 0)) return error(400, 'Escribe números enteros mayores que cero');
  return gestor(`limites/${nombre}`, 'PUT', { cpu, mem, pids });
});
