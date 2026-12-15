# ADR 002: Modelo de Datos, Máquina de Estados del Ticket y Tarifa Configurable

* **Estado:** Aceptado
* **Fecha:** 2026-12-15

## 1. Contexto
Para soportar la operación del parqueadero e integrarla con los afiliados del gimnasio sin valores fijos ("magic numbers") quemados en el código, necesitamos definir las tablas principales en base de datos, cómo representar dinero en pesos colombianos (COP) y cómo controlar el ciclo de vida de un vehículo desde que entra hasta que sale.

## 2. Decisiones Técnicas

### A. Parámetros comerciales en base de datos (`ParkingConfig`)
En lugar de quemar `2000` COP/hora o `200` cupos en condicionales de Python, creamos la entidad `ParkingConfig`.
* **Por qué:** Permite adaptar o comercializar el sistema a distintos parqueaderos o gimnasios cambiando la tarifa por hora (`hourly_rate_cop`), el total de cupos (`total_spaces`) o las horas gratis (`gym_free_hours`) en caliente, sin redesplegar código.

### B. Dinero representado como entero (`Integer`), nunca `float`
El campo `hourly_rate_cop` y `amount_paid_cop` usan `int` (ej. `2000`).
* **Por qué:** En punto flotante binario (`float`), operaciones como `0.1 + 0.2` producen `0.30000000000000004`. En software financiero o de cobros, siempre se usan enteros en la unidad mínima (pesos/centavos) o `Decimal`.

### C. Identificación de afiliados mediante código único (`GymMember`)
Cada miembro del gimnasio tiene un `member_code` con restricción `UNIQUE` e índice en base de datos, más una bandera `is_active`.
* **Por qué:** Permite validar en milisegundos en el kiosco de pago si quien presenta el código tiene membresía vigente para otorgarle las 2 horas gratis, incluso si ese día asistió en un vehículo distinto al habitual.

### D. Máquina de estados explícita en `ParkingTicket` (`TicketStatus`)
Usamos un `StrEnum` con tres estados estrictos:
1. `ACTIVE`: El vehículo ingresó y ocupa un cupo. No puede abrir la barrera de salida.
2. `VALIDATED`: Pasó por el kiosco de pago y liquidó su tarifa (incluso si fue `$0` por beneficio del Gym). Autorizado para salir.
3. `EXITED`: Cruzó la barrera de salida. El cupo vuelve a estar disponible y el registro queda como histórico.

### E. Estilo moderno SQLAlchemy 2.0 (`Mapped` y `mapped_column`)
Usamos `DeclarativeBase` y anotaciones `Mapped[...]` en lugar de la sintaxis antigua `Column(...)` de SQLAlchemy 1.x, aprovechando verificación de tipos estáticos en Python 3.11+.

## 3. Consecuencias
* **Positivas:** La base de datos protege la integridad (no hay códigos de miembro duplicados), los estados del ticket impiden que alguien salga sin pasar por el kiosco, y las pruebas unitarias corren en milisegundos usando `sqlite:///:memory:`.
