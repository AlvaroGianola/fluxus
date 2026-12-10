# Guía de despliegue

Decisiones en el [ADR-0020](adr/0020-despliegue.md). Las claves se cargan **directo** en el servidor o en GitHub: nunca en el repo ni por chat.

## 1. Lo que hay que tener
| Qué | Para qué |
|---|---|
| VM de Oracle Cloud: Ubuntu 24.04, `VM.Standard.A1.Flex` (Always Free), 1 o 2 OCPU y 6 GB o más | Producción |
| Dominio, con un registro A hacia la IP de la VM | HTTPS |
| Proveedor de correo transaccional, con SPF, DKIM y DMARC cargados en el DNS | Códigos y avisos sin caer en spam |
| Almacenamiento S3 compatible, privado (p. ej. Cloudflare R2 o Backblaze B2) | Copia externa de los backups |
| Opcional: un servicio de «sigo vivo» (p. ej. healthchecks.io), período 10 min y gracia 30 min | Enterarse si se cae el servidor entero |

En la *Security List* de Oracle: 80 y 443 TCP (y 443 UDP) abiertos a todos; 22, solo lo necesario. **Nunca el 5432.**

## 2. Preparar la VM (una vez)
```bash
curl -fsSLO https://raw.githubusercontent.com/AlvaroGianola/fluxus/main/infra/oracle/setup-vm.sh
less setup-vm.sh            # revisarlo antes de correrlo
sudo bash setup-vm.sh
exit                        # y volver a entrar, para usar docker
```

## 3. Clave de los backups (una vez, en tu PC)
```powershell
docker run --rm --entrypoint age-keygen ghcr.io/alvarogianola/fluxus/backup:<sha> | Out-File -Encoding ascii clave-fluxus.txt
```
La línea `public key: age1...` va en el servidor. El archivo entero es la **clave privada**: guardalo en un gestor de contraseñas y en otro lugar más. Sin esa clave los backups no sirven.

## 4. Configuración del servidor (una vez)
```bash
cd /opt/fluxus
scripts/nuevo-entorno.sh oracle   # genera los secretos
nano .env.oracle                  # completar lo marcado con COMPLETAR
```

## 5. GitHub (una vez)
1. Después del primer *Release*, en *Packages*, poner públicos `fluxus/backend`, `fluxus/web` y `fluxus/backup`. No tienen secretos.
2. Crear una clave SSH solo para el despliegue (`ssh-keygen -t ed25519`). La pública va en `~/.ssh/authorized_keys` de la VM, así:
   ```
   command="/opt/fluxus/scripts/deploy-ssh.sh",restrict ssh-ed25519 AAAA... github-actions
   ```
3. *Settings → Environments → `produccion`*, restringido a `main`, con los secretos `SSH_HOST`, `SSH_USER`, `SSH_KEY` (la privada) y `SSH_KNOWN_HOSTS` (salida de `ssh-keyscan -t ed25519 <ip>`, comparando la huella con la de la consola de Oracle).

## 6. Desplegar
- **Desde GitHub:** *Actions → Deploy → Run workflow*. Vacío = el último commit de `main`. Esperar a que termine *Release*.
- **A mano:** `scripts/deploy.sh oracle <sha>`.

Hace backup, baja las imágenes, arranca y controla la salud. Si falla, vuelve solo a la versión anterior. Para volver a propósito, se despliega el SHA viejo.

**Primera vez:**
1. El registro arranca cerrado. Poner `REGISTRO_ABIERTO=true` en `.env.oracle` y desplegar.
2. Crear tu cuenta y promoverla: `scripts/crear-admin.sh tu-correo oracle`.
3. Volver a `REGISTRO_ABIERTO=false` y desplegar de nuevo.

## 7. Backups
```bash
scripts/backup.sh oracle            # uno ahora
scripts/backup.sh oracle listar
# Desde tu PC (Git Bash), para que la clave privada no quede en el servidor:
ssh vm 'cd /opt/fluxus && scripts/restaurar.sh oracle <archivo> --probar' < clave-fluxus.txt   # prueba
ssh vm 'cd /opt/fluxus && scripts/restaurar.sh oracle <archivo>'          < clave-fluxus.txt   # de verdad
```
Al restaurar, la base actual queda guardada con otro nombre y las cuentas eliminadas se vuelven a borrar.

**Servidor perdido:** VM nueva (pasos 2 y 4), desplegar, copiar el último `.dump.age` **y `bajas.txt`** del almacenamiento externo al volumen, y restaurar:
```bash
# con los dos archivos en la carpeta actual:
docker run --rm -v fluxus-oracle_backups:/backups -v "$PWD:/origen:ro" alpine \
  sh -c 'cp /origen/fluxus-*.dump.age /origen/bajas.txt /backups/ && chown 70:70 /backups/*'
```

## 8. Respaldo en casa (Cloudflare Tunnel)
Crear el túnel en el panel de Cloudflare, con destino `http://web:8080`, y copiar el token. Después, desde Git Bash:
```bash
scripts/nuevo-entorno.sh home     # completar, incluido TUNNEL_TOKEN
scripts/deploy.sh home <sha>      # en un clon aparte: cambia de commit el directorio
```
No abre ningún puerto. En Cloudflare dejar apagados *Rocket Loader* y *Email Obfuscation*: inyectan scripts que la CSP bloquea.

## 9. Antes de abrir el registro
- [ ] Textos legales revisados y `CONTACTO_PRIVACIDAD` completo (`frontend/src/legal/textos.ts`).
- [ ] Llegan los correos a Gmail y Outlook, sin caer en spam.
- [ ] `restaurar.sh --probar` con un backup bajado de la copia externa.
- [ ] Rollback probado en el servidor.
- [ ] Prueba de carga en el servidor (`scripts/carga.sh`).
- [ ] El aviso del monitor llega (por ejemplo, con `MONITOR_DISCO_PCT=1` un rato).
- [ ] Los logs y la auditoría muestran la IP real, no la de Caddy.
