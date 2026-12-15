# ADR 001: Arquitectura por Capas, Estrategia en Dos Fases y Stack Tecnológico

* **Estado:** Aceptado
* **Fecha:** 2026-12-14

## 1. Contexto y Problema
En muchos parqueaderos asociados a comercios (como gimnasios), el sistema automático de barreras no está integrado con la base de datos de membresías del comercio. Como consecuencia, el personal debe registrar manualmente las placas de los clientes del gimnasio en formularios externos (ej. Google Forms) para aplicar el beneficio de horas gratis antes de la salida.

Queremos construir un sistema que automatice el flujo completo (**Entrada -> Validación/Pago en Kiosco -> Salida**), controlando un cupo total (ej. 200 espacios) y diferenciando entre:
1. **Miembros del Gimnasio:** Tienen **2 horas gratis**; a partir de las 2 horas pagan el excedente.
2. **Visitantes regulares:** Pagan tarifa estándar desde el ingreso.
3. **Regla de control universal:** **Todo vehículo** debe validar su ticket/placa en el punto de pago antes de salir, incluso si el monto a pagar es `$0`, cambiando su estado a autorizado para abrir la barrera de salida.

Adicionalmente, durante el desarrollo no contamos con cámaras IP físicas de lectura de placas (LPR/ANPR).

## 2. Decisiones Técnicas

### A. Desacoplamiento de la entrada (Estrategia en 2 Fases)
Una cámara con reconocimiento óptico (OCR) produce al final un dato primitivo: un string con la placa (ej. `"ABC123"`). Por ello, desacoplamos **cómo se captura la placa** de **las reglas del parqueadero**:
* **Fase 1 (Core + Web MVP):** API REST e interfaz web funcional donde la placa se ingresa como texto (simulando los 3 puntos: Entrada, Kiosco de Pago y Salida).
* **Fase 2 (Adaptador de Visión / OCR):** Módulo en `app/adapters/` que recibe una imagen subida por el usuario (simulando el disparo de la cámara), extrae el texto de la placa y reutiliza intacta toda la lógica de negocio de la Fase 1.

### B. Arquitectura en Capas
Organizamos el código bajo `app/` con responsabilidades estrictas:
* `api/`: Endpoints HTTP (FastAPI). No contienen cálculos de tarifas ni SQL directo.
* `schemas/`: Validación de entradas/salidas con Pydantic (ej. formato válido de placa).
* `services/`: Lógica de negocio pura (control de los 200 cupos, cálculo de las 2h gratis para Gym vs visitante, autorización de salida).
* `models/`: Persistencia y tablas con SQLAlchemy.
* `adapters/`: Conectores externos (lector OCR de imágenes en Fase 2).

### C. Stack y Calidad de Código
* **Lenguaje y Framework:** Python 3.11+ con **FastAPI** (tipado estático, alto rendimiento y documentación OpenAPI automática).
* **Base de Datos:** **SQLite** en desarrollo local gestionada mediante **SQLAlchemy 2.0** (permite migrar a PostgreSQL en producción cambiando solo la URL de conexión).
* **Estándares y Testing:** **Ruff** para garantizar cumplimiento estricto de **PEP 8** y orden de imports; **Pytest** para pruebas unitarias y de integración.

## 3. Consecuencias
* **Positivas:** Podemos probar al 100% las reglas de cobro y cupos sin depender de hardware físico ni del navegador; el código es modular y fácil de defender técnicamente.
* **Trade-offs (Compromisos):** Tener capas separadas (`api`, `services`, `models`, `schemas`) requiere escribir algunos archivos más al inicio que poner todo en un solo `main.py`, pero evita deuda técnica apenas crecen las reglas de cobro.
