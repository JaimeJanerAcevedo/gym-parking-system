# Mapa Visual de Arquitectura (Brújula del Proyecto)

Este documento es tu guía rápida para **no tener que memorizar** qué archivo llama a cuál. En proyectos profesionales siempre separamos el código en capas; aquí tienes el mapa completo de un vistazo.

---

## 1. ¿Cómo viaja una petición desde afuera hasta la base de datos?

Siempre sigue **el mismo camino de izquierda a derecha** (nunca al revés):

```mermaid
flowchart LR
    Client["Navegador / Kiosco / Cámara"] -->|"JSON HTTP"| API["1. app/api/<br/>(Recepcionista HTTP)"]
    API -->|"Valida formato"| Schemas["2. app/schemas/<br/>(Guardia Pydantic)"]
    API -->|"Llama regla"| Services["3. app/services/<br/>(Cerebro del Negocio)"]
    Services -->|"Lee / Guarda"| Models["4. app/models/<br/>(Tablas SQLAlchemy)"]
    Models -->|"SQL"| DB[("parking.db")]
```

### Regla de oro para orientarte en 5 segundos:
* Si tiene `@router.get` o `HTTPException` (`403`, `404`, `409`) → estás en **`app/api/`** (solo habla idioma internet/HTTP).
* Si tiene `BaseModel` o `@field_validator` (Regex de placas) → estás en **`app/schemas/`** (solo revisa que los datos vengan limpios).
* Si tiene cuentas de dinero, cupos, tiempo de gracia o antifraude → estás en **`app/services/`** (Python puro, las reglas de tu negocio).
* Si tiene `__tablename__` y `Mapped[...]` → estás en **`app/models/`** (las columnas de la base de datos).

---

## 2. Tabla Brújula: "¿Qué archivo abro si quiero ver...?"

| Quiero revisar o modificar... | Archivo exacto que debes abrir |
| :--- | :--- |
| El arranque del servidor y creación de tablas | `app/main.py` |
| La conexión a SQLite (`get_db`) y valores por defecto (`2000` COP, `200` cupos) | `app/core/database.py` y `app/core/config.py` |
| Las 3 tablas (`ParkingConfig`, `GymMember`, `ParkingTicket`) | `app/models/parking_config.py`, `gym_member.py`, `parking_ticket.py` |
| El filtro Regex de placas colombianas (carro `ABC123` / moto `MTX45G`) | `app/schemas/parking.py` |
| **Entrada de carros, Display LED de cupos y Barrera de Salida (15 min gracia)** | `app/services/parking_service.py` |
| **Cobro por "hora o fracción", 2h gratis del Gym y Antifraude (3 intentos)** | `app/services/payment_service.py` |
| Creación de códigos `GYM-XXXX` y activar/vencer mensualidad | `app/services/gym_service.py` |
| Las rutas HTTP (`/entry`, `/validate`, `/exit`, `/status`, `/gym-members`) | `app/api/parking.py` y `app/api/gym_members.py` |

---

## 3. Máquina de Estados de un Vehículo (`ParkingTicket`)

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: POST /entry (Resta 1 cupo)
    ACTIVE --> VALIDATED: POST /validate (Paga o valida $0 Gym en Kiosco)
    VALIDATED --> ACTIVE: POST /exit (> 15 min de gracia vencidos, debe pagar excedente)
    VALIDATED --> EXITED: POST /exit (<= 15 min, abre barrera y libera 1 cupo)
    EXITED --> [*]
```
