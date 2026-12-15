# Gym Parking System

Sistema web y API REST en Python para la automatización de un parqueadero comercial integrado con membresías de gimnasio.

## El Problema que Resuelve
En muchos parqueaderos de centros comerciales o gimnasios, la barrera automática no reconoce qué vehículos pertenecen a afiliados del gimnasio. Esto obliga al personal a registrar placas manualmente en hojas o formularios externos (como Google Forms) para otorgar horas de cortesía.

Este proyecto resuelve ese cuello de botella automatizando todo el ciclo:
1. **Entrada y Control de Aforo:** Registra la placa al ingresar, emite un ticket con hora exacta y descuenta un espacio del cupo total (**200 estacionamientos**).
2. **Tarifa Diferencial Automática:**
   - **Afiliados activos del Gimnasio:** Cuentan con **2 horas gratis**; solo pagan si superan ese tiempo.
   - **Visitantes generales:** Pagan tarifa regular desde el ingreso.
3. **Validación Universal en Kiosco de Pago:** Antes de salir, **todo conductor** valida su placa/recibo en el punto de pago. Si el saldo es `$0` (ej. afiliado del Gym con menos de 2 horas), el sistema valida el ticket sin cobro y habilita la salida.
4. **Salida Automatizada:** Verifica por placa si el ticket fue validado/pagado. Si está al día, abre la barrera y libera el cupo; de lo contrario, deniega la salida e indica pasar al punto de pago.

---

## Arquitectura del Proyecto

El sistema sigue una **arquitectura en capas** que separa la captura de la placa (texto manual en Fase 1, imagen/OCR en Fase 2) de las reglas del negocio. Ver guía visual en [Mapa de Arquitectura](docs/mapa-arquitectura.md), detalle en [ADR-001](docs/adr/001-arquitectura-y-stack.md) y avance en [Roadmap](docs/roadmap.md).

```text
.
├── app/
│   ├── api/        # Endpoints HTTP (FastAPI)
│   ├── schemas/    # Validación y contratos de datos (Pydantic)
│   ├── services/   # Reglas de negocio (cupos, cálculo Gym vs Visitante, pagos)
│   ├── models/     # Tablas y entidades ORM (SQLAlchemy)
│   ├── adapters/   # Conectores externos (ej. lector OCR de imágenes en Fase 2)
│   ├── core/       # Configuración general y sesión de base de datos
│   └── main.py     # Punto de entrada de la aplicación
├── docs/
│   ├── adr/        # Architecture Decision Records (justificación de decisiones)
│   └── roadmap.md  # Plan de construcción incremental por bloques
├── tests/          # Pruebas automatizadas con Pytest
└── pyproject.toml  # Dependencias y configuración de calidad (Ruff / PEP 8)
```

---

## Requisitos y Configuración Local

* **Python:** 3.11 o superior

### 1. Crear y activar el entorno virtual
En Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Instalar dependencias (incluyendo herramientas de testing y PEP 8)
```powershell
pip install -e ".[dev]"
```

### 3. Ejecutar el servidor de desarrollo
```powershell
uvicorn app.main:app --reload
```
* Documentación interactiva (Swagger UI): `http://127.0.0.1:8000/docs`
* Health check: `http://127.0.0.1:8000/health`

### Endpoints disponibles hasta ahora
| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/health` | Verifica que el proceso de la API esté activo |
| `GET` | `/api/v1/parking/status` | Consulta cupos totales, ocupados, disponibles y tarifa (Display LED) |
| `PUT` | `/api/v1/parking/config` | Actualiza tarifa por hora, cupos y horas gratis del negocio |
| `POST` | `/api/v1/parking/entry` | Registra el ingreso de un vehículo (carro o moto) y emite recibo |
| `POST` | `/api/v1/parking/validate` | Liquida y valida el ticket en el kiosco (aplica 2h Gym y antifraude) |
| `POST` | `/api/v1/parking/exit` | Verifica validación y ventana de gracia (15 min), abre barrera y libera cupo |
| `POST` | `/api/v1/gym-members` | Registra un afiliado del gimnasio (autogenera código `GYM-XXXX` opcional) |
| `GET` | `/api/v1/gym-members` | Lista los afiliados registrados en el gimnasio |
| `PATCH` | `/api/v1/gym-members/{code}/status` | Activa o suspende la mensualidad de un afiliado |

---

## Calidad de Código y Pruebas

Este proyecto aplica **PEP 8** y análisis estático mediante `ruff`, además de pruebas automatizadas con `pytest`:

```powershell
# Verificar estilo PEP 8, imports y buenas prácticas
ruff check .

# Ejecutar la suite de pruebas
pytest -v
```
