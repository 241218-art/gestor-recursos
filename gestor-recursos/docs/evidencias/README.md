# Evidencias (capturas de la VM Ubuntu)

| Archivo | Qué demuestra |
|---|---|
| 01_estructura_carpetas | src/, systemd/ y scripts/ creados |
| 02_archivo_service | gestor-recursos.service (Restart=always, CPUQuota, MemoryMax, TasksMax) |
| 03_status_demonio | demonio active (running), enabled, con sus propios límites; peticiones 200 OK del panel |
| 04_enabled_y_respuesta_api | arranque automático y respuesta JSON de la API |
| 05_kill9_recuperacion | kill -9 y reinicio automático con otro PID |
| 06_demonio_cpu_antes_49pct / 07_demonio_cpu_despues_6pct | optimización del propio demonio |
| 08_azuracast_limites_antes_despues | límites en caliente sobre el contenedor de AzuraCast |
| 09_kernel_mysql_50_1000_200_y_diff | límite puesto desde el panel, leído en el kernel; archivos agregados a G5 |
| 10_panel_puerto_3005 / 11_panel_limites_aplicados / 24_panel_con_barra_de_g5 | panel Recursos dentro de la interfaz de G5 |
| 12_kernel_mysql_80_1500_300 | el botón del panel llegó al cgroup |
| 13 a 15 | latencia de la página de G5: normal, con proceso sin límite, con proceso limitado |
| 16 / 17 | CPU de un proceso descontrolado: 187.2 % sin límite, 19.9 % con límite |
| 18 a 20 | seguridad: 401 sin token, API solo en 127.0.0.1, token con permisos 600 |
| 21_firewall_ufw | reglas de ufw |
| 22 / 23 | arranque del demonio tras reiniciar y panel funcionando después |
