# Lista de Verificación y Evidencias para Informe Académico

Este documento detalla en orden las capturas de pantalla y evidencias técnicas requeridas para sustentar el proyecto **“Gestión segura y escalable de imágenes de perfil de usuarios en AWS”**.

---

## 📸 Tabla de Evidencias

| # | Elemento de Evidencia | Ubicación / Servicio AWS | Descripción / Qué debe mostrar la captura |
|---|---|---|---|
| **1** | **Bucket S3 Creado** | Consola AWS > Amazon S3 > Buckets | Vista general del bucket con su nombre único y región asignada. |
| **2** | **Bloqueo de Acceso Público** | Consola AWS > S3 > [Tu Bucket] > Pestaña *Permisos* | Opción *Bloquear todo el acceso público* activada (**On** / Verde). |
| **3** | **Cifrado del Bucket S3** | Consola AWS > S3 > [Tu Bucket] > Pestaña *Propiedades* | Sección *Cifrado predeterminado* mostrando SSE-S3 (`AES256`) activo. |
| **4** | **Políticas y Roles IAM** | Consola AWS > IAM > Roles / Políticas | Rol creado con la política de mínimo privilegio asociada (`app-policy` o `admin-policy`). |
| **5** | **Tabla DynamoDB Creada** | Consola AWS > DynamoDB > Tablas | Estructura de la tabla mostrando Partition Key (`userId`) y Sort Key (`imageId`). |
| **6** | **Aplicación Funcionando** | Navegador Web (`http://localhost:5000`) | Página principal con usuario autenticado (`user_maria`) y mensaje de estado del sistema. |
| **7** | **Imagen Cargada Exitosamente** | Navegador Web > Galería | Notificación de éxito ("¡Imagen cargada y registrada exitosamente!") y previsualización en la galería. |
| **8** | **Objeto Almacenado en S3** | Consola AWS > S3 > [Tu Bucket] | Estructura de prefijos `usuarios/<userId>/<imageId>-nombre.ext`. |
| **9** | **Metadatos en DynamoDB** | Consola AWS > DynamoDB > Explorar elementos | Registro en la tabla con los atributos `userId`, `imageId`, `fileName`, `fileSize`, `contentType`, `s3Key`, `uploadDate`. |
| **10** | **Prueba de Acceso Permitido** | Navegador Web / Consola | Acceso exitoso a la visualización de la imagen mediante la URL prefirmada temporal generada. |
| **11** | **Prueba de Acceso Rechazado (Seguridad)** | Navegador Web / Terminal | Intento de abrir la URL pública directa de S3 (sin prefirmar) arrojando `403 Forbidden` (Acceso denegado). |
| **12** | **Aislamiento de Usuarios** | Navegador Web | Cambio de usuario a `user_carlos` demostrando que solo visualiza sus propias imágenes y no las de `user_maria`. |
| **13** | **Panel de Administrador** | Navegador Web (`/admin`) con `admin_aws` | Visualización centralizada de todas las imágenes de todos los usuarios del sistema. |
| **14** | **Prueba de Rollback (Opcional)** | Terminal / Logs de Flask | Log donde se evidencia la eliminación en S3 tras un fallo provocado en DynamoDB. |

---

## 📝 Guía para Capturar las Pruebas de Acceso

### Prueba de Acceso Rechazado (URL Directa de S3):
1. Copia la URL pública directa del objeto en S3:
   `https://<S3_BUCKET_NAME>.s3.<AWS_REGION>.amazonaws.com/usuarios/<userId>/<imageId>-foto.png`
2. Pégala en una ventana de incógnito en tu navegador.
3. Toma captura de la respuesta XML de AWS que indica:
   ```xml
   <Error>
       <Code>AccessDenied</Code>
       <Message>Access Denied</Message>
   </Error>
   ```

### Prueba de Acceso Permitido (URL Prefirmada):
1. En la aplicación web, haz clic en el botón **"Ver en S3"**.
2. Toma captura de la barra de direcciones mostrando los parámetros temporales de autorización (`AWSAccessKeyId`, `Signature`, `Expires`) y la imagen visualizada correctamente.
