# Hoja de Ruta del Proyecto (Roadmap por Bloques)

Construimos el sistema de forma incremental, probando y documentando cada bloque antes de avanzar al siguiente.

- [x] **Bloque 1: Cimientos, Arquitectura y Calidad (PEP 8 + Smoke Test)**
  - Estructura en capas (`app/`), entorno virtual, configuración de `ruff` y `pytest`, `ADR-001` y endpoint `/health`.
- [x] **Bloque 2: Modelado de Datos y Conexión a Base de Datos**
  - Configuración de SQLAlchemy 2.0 (`SQLite`), `ParkingConfig` (tarifa editable de 2000 COP/h y cupos), `GymMember` (código único) y `ParkingTicket` (estados `ACTIVE` -> `VALIDATED` -> `EXITED`) + `ADR-002` y tests en memoria.
- [x] **Bloque 3: Lógica de Entrada y Control de Cupos (200 espacios)**
  - Normalización y validación de placas colombianas (carro `ABC123` y moto `ABC12D`), prevención de doble ingreso activo, endpoint de estado/display LED (`GET /api/v1/parking/status`) y registro de entrada (`POST /api/v1/parking/entry`) + tests.
- [ ] **Bloque 4: Motor de Tarifas y Kiosco de Pago / Validación**
  - Regla diferencial: **Miembro Gym (2h gratis)** vs **Visitante (paga desde el inicio)**. Liquidación y validación obligatoria del recibo (incluso cuando el total es `$0`) + tests de casos borde.
- [ ] **Bloque 5: Control de Barrera de Salida**
  - Verificación de estado validado/pagado, ventana de gracia para salir tras validar, liberación del cupo y bloqueo si no pasó por el punto de pago + tests.
- [ ] **Bloque 6: Interfaz Web Interactiva (Las 3 Estaciones)**
  - Interfaz web conectada a la API simulando: Pantalla de Entrada, Kiosco de Pago/Validación, Barrera de Salida y Tablero de Cupos en vivo.
- [ ] **Bloque 7 (Fase 2): Adaptador de Reconocimiento de Placas por Imagen (OCR)**
  - Subida de foto de vehículo para simular la cámara en Entrada y Salida sin modificar el motor de negocio.
