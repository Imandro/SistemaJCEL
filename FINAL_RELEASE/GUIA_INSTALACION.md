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

## 4. Paso 3: Configuración de Red (Opcional - Para 2 o más PCs)
Si desea que varias computadoras compartan la misma información:

1.  En la PC principal, vaya a **Configuración**.
2.  Busque la sección **Datos Compartidos (Red / Nube)**.
3.  Haga clic en **Cambiar Carpeta de Datos** y elija una carpeta en red, Dropbox o Google Drive.
4.  Repita el proceso en las otras computadoras seleccionando la **misma carpeta**.
5.  **Importante:** Asegúrese de que la carpeta sea accesible por todas las computadoras.

---

## 5. Notas Importantes
*   **Modo Local:** El sistema ya no requiere internet para funcionar ni para configurarse. Toda la información se guarda en su computadora.
*   **Copias de Seguridad:** Se recomienda copiar ocasionalmente la carpeta `.sistemadashboard` de su usuario para tener un respaldo de sus datos.
*   **Vendedor:** Puede establecer el nombre del vendedor por defecto en la pantalla de Configuración.

---

## Notas Adicionales
*   **Vendedor:** En Configuración, también puede establecer el nombre de la sucursal o vendedor por defecto si lo desea.
*   **Internet:** Se requiere conexión a internet para la sincronización inicial y para que las ventas se reflejen en la nube. Si no hay internet, el sistema guardará todo localmente y sincronizará automáticamente cuando vuelva la conexión.
