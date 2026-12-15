# ADR 003: Motor de Cobro por "Hora o Fracción" y Protección Antifraude en Kiosco

* **Estado:** Aceptado
* **Fecha:** 2026-12-15

## 1. Contexto
En el kiosco de validación/pago confluyen dos riesgos operativos:
1. **Disputas de cobro:** Definir cómo se liquidan los minutos parciales tanto para visitantes regulares como para afiliados del gimnasio que superan sus 2 horas de cortesía.
2. **Vector de fraude por fuerza bruta:** Un visitante regular podría intentar adivinar códigos de gimnasio (`GYM-001`, `GYM-002`, etc.) en la pantalla del kiosco para obtener 2 horas gratis indebidamente.

## 2. Decisiones Técnicas

### A. Regla de cobro por "Hora o Fracción" (`math.ceil`)
Separamos el cálculo matemático puro en la función `calculate_fee_breakdown` (`app/services/payment_service.py`) sin dependencias de base de datos ni de FastAPI:
* `billed_hours = max(1, math.ceil(elapsed_seconds / 3600))`
* Todo ingreso consume al menos `1` hora facturable; cualquier fracción por encima de una hora exacta redondea a la siguiente hora completa.
* Si presenta membresía activa del gimnasio, se descuentan hasta `gym_free_hours` (`2` horas por defecto). Si `amount_cop == 0`, el ticket igualmente transiciona a `VALIDATED` (verificación universal de recibo).

### B. Bloqueo Antifraude por Ticket (`MAX_GYM_CODE_ATTEMPTS = 3`)
Agregamos el contador `failed_gym_attempts` en `ParkingTicket`:
* Cada código inexistente incrementa `failed_gym_attempts` y persiste el intento antes de responder `HTTP 400`.
* Al alcanzar 3 fallos sobre el mismo ticket, cualquier intento posterior con código recibe `HTTP 429 Too Many Requests` (incluso si en el 4to intento ingresara un código válido), pero **se mantiene habilitado el pago regular sin código** para no dejar el vehículo atrapado dentro del parqueadero.

### C. Distinción semántica para membresía vencida (`HTTP 403 Forbidden`)
Si el código existe pero `is_active == False`, no se penaliza como adivinación inválida (`400`), sino que se informa explícitamente (`HTTP 403`) que la mensualidad del gimnasio no se encuentra activa.

## 3. Consecuencias
* **Positivas:** Función de cobro 100% determinista y testeable en menos de 1 milisegundo sin levantar base de datos; mitigación efectiva contra adivinación de códigos en kioscos desatendidos.
