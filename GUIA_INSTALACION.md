# 📦 Guía de Instalación del Sistema - JCEL / GROUP MZ

Esta guía contiene los pasos necesarios para instalar el sistema en una nueva computadora y dejarlo configurado para la sincronización en la nube.

## 1. Archivos Necesarios
Asegúrese de tener estos dos archivos:
*   `SistemaDashboard_Setup.exe` (El instalador)
*   `Autorizar_GROUP_MZ.cer` (El certificado de seguridad)

---

## 2. Paso 1: Autorizar el Programa (Certificado)
Para evitar que Windows bloquee la instalación por ser un "editor desconocido", instale el certificado:

1.  Haga **doble clic** en el archivo `Autorizar_GROUP_MZ.cer`.
2.  Haga clic en el botón **Instalar certificado...**
3.  Seleccione **Máquina local** y presione Siguiente. (Si Windows pide permiso de administrador, diga que Sí).
4.  Seleccione la segunda opción: **Colocar todos los certificados en el siguiente almacén**.
5.  Haga clic en **Examinar...** y seleccione la carpeta llamada **Entidades de certificación de raíz de confianza**.
6.  Presione Aceptar, luego Siguiente y finalmente **Finalizar**.
7.  Verá un mensaje de "La importación se completó correctamente".

---

## 3. Paso 2: Ejecutar el Instalador
1.  Abra `SistemaDashboard_Setup.exe`.
2.  Siga las instrucciones del asistente (Siguiente, Siguiente, Instalar).
3.  Al finalizar, marque la casilla **Ejecutar SistemaDashboard** y presione Finalizar.

---

## 4. Paso 3: Configuración de la Sincronización (Neon Cloud)
La primera vez que abra el programa, debe conectar la base de datos de la nube:

1.  En el menú lateral de la aplicación, haga clic en el icono de **Engranaje (Configuración)**.
2.  Busque el campo que dice: **URL de Conexión (Neon Database)**.
3.  Copie y pegue exactamente el siguiente enlace:
    ```text
     postgresql://USUARIO:CONTRASEÑA@HOST_NEON/neondb?sslmode=require&channel_binding=require
    ```
4.  Haga clic en el botón **Guardar Configuración**.
5.  El sistema mostrará un mensaje confirmando que la conexión es exitosa.
6.  **¡Listo!** El indicador de estado en la parte inferior debería cambiar a **"Sincronizado / En Línea"**.

---

## Notas Adicionales
*   **Vendedor:** En Configuración, también puede establecer el nombre de la sucursal o vendedor por defecto si lo desea.
*   **Internet:** Se requiere conexión a internet para la sincronización inicial y para que las ventas se reflejen en la nube. Si no hay internet, el sistema guardará todo localmente y sincronizará automáticamente cuando vuelva la conexión.
