# Tu Fluxus privado

Corre en tu PC, separado del entorno de desarrollo ([ADR-0021](adr/0021-uso-personal-y-demo-local.md)). No está en internet.

| | En la PC | En el celular (con Tailscale) |
|---|---|---|
| Fluxus | http://localhost:8090 | la dirección que muestra `celular` |
| Buzón con los códigos | http://localhost:8091 | la misma, terminada en `:8443` |

## Primera vez
1. `./scripts/personal.ps1 instalar`
2. Crear tu cuenta en http://localhost:8090 y activarla con el enlace que llega al buzón.
3. `./scripts/personal.ps1 cerrar-registro`
4. Guardar `clave-backups.txt` (en `C:\Users\<usuario>\Fluxus`) en un gestor de contraseñas. **Sin esa clave los backups no sirven.**
5. Instalar Tailscale en la PC y en el celular, con la misma cuenta. Después: `./scripts/personal.ps1 celular`. La primera vez Tailscale puede mostrar un enlace para habilitar HTTPS.

## Día a día
| Comando (`./scripts/personal.ps1 …`) | Qué hace |
|---|---|
| `estado` | Muestra si anda y cuál es el último backup |
| `encender` / `apagar` | Los datos no se borran |
| `actualizar` | Backup + versión nueva del código de esta carpeta. Si falla, vuelve atrás |
| `backup` / `probar-backup` | Backup ahora / comprobar que el último se puede leer |
| `restaurar -Archivo <nombre>` | Vuelve a un backup. La base actual queda guardada |

Docker arranca con Windows y Fluxus con Docker. El backup diario se hace a partir de las 3, o cuando se prende la PC.

## Seguridad
- Verificación en dos pasos en la cuenta de Tailscale. Si perdés el celular, sacalo de la red en https://login.tailscale.com/admin/machines.
- No usar `tailscale funnel`: publicaría Fluxus en internet.
- Copiar la carpeta `backups` fuera de la PC. Los archivos están cifrados.
