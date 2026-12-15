# Hoja de Ruta del Proyecto (Roadmap por Bloques)

Construimos el sistema de forma incremental, probando y documentando cada bloque antes de avanzar al siguiente.

- [x] **Bloque 1: Cimientos, Arquitectura y Calidad (PEP 8 + Smoke Test)**
  - Estructura en capas (`app/`), entorno virtual, configuración de `ruff` y `pytest`, `ADR-001` y endpoint `/health`.
- [x] **Bloque 2: Modelado de Datos y Conexión a Base de Datos**
  - Configuración de SQLAlchemy 2.0 (`SQLite`), `ParkingConfig` (tarifa editable de 2000 COP/h y cupos), `GymMember` (código único) y `ParkingTicket` (estados `ACTIVE` -> `VALIDATED` -> `EXITED`) + `ADR-002` y tests en memoria.
- [x] **Bloque 3: Lógica de Entrada y Control de Cupos (200 espacios)**
  - Normalización y validación de placas colombianas (carro `ABC123` y moto `ABC12D`), prevención de doble ingreso activo, endpoint de estado/display LED (`GET /api/v1/parking/status`) y registro de entrada (`POST /api/v1/parking/entry`) + tests.
- [x] **Bloque 4: Motor de Tarifas, Afiliados del Gym y Kiosco de Pago / Validación**
  - Gestión de afiliados (`GYM-XXXX`), tarifa editable por negocio, liquidación por **hora o fracción** (Miembro Gym 2h gratis vs Visitante), bloqueo antifraude tras 3 intentos fallidos (`ADR-003`) y validación universal (incluso en `$0`) + tests.
- [x] **Bloque 5: Control de Barrera de Salida y Mapa Visual de Arquitectura**
  - Endpoint `POST /api/v1/parking/exit`, verificación de ticket `VALIDATED`, ventana de gracia de 15 minutos con recálculo de excedente (sin doble cobro), liberación de cupo, `docs/mapa-arquitectura.md` y tests de ciclo completo.
- [ ] **Bloque 6: Interfaz Web Interactiva (Las 3 Estaciones)**
  - Interfaz web conectada a la API simulando: Pantalla de Entrada, Kiosco de Pago/Validación, Barrera de Salida y Tablero de Cupos en vivo.
- [ ] **Bloque 7 (Fase 2): Adaptador de Reconocimiento de Placas por Imagen (OCR)**
  - Subida de foto de vehículo para simular la cámara en Entrada y Salida sin modificar el motor de negocio.
