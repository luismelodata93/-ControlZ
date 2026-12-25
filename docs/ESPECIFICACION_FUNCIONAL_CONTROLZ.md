# CONTROLZ — Especificación funcional

## 1. Objetivo

ControlZ es una aplicación comercial de escritorio para administrar las operaciones del negocio, sus movimientos financieros, inventarios, empleados, jornadas, pagos y reportes.

Tecnologías:
- Python
- PySide6
- SQLite

## 2. Módulos

1. Inicio
2. Ventas
3. Productos
4. Inventario
5. Compras
6. Gastos
7. Caja y turnos
8. Terceros
9. Empleados
10. Nómina
11. Reportes
12. Configuración

## 3. Usuarios y permisos

Los usuarios operativos autorizados son:
- Auxiliar contable.
- Propietaria, como respaldo.

Los empleados no tendrán acceso al sistema.

Las operaciones de modificación, anulación, reapertura y ajustes deben conservar auditoría con usuario, fecha, hora, motivo y valores anteriores y nuevos cuando corresponda.

## 4. Centros de costos

Centros iniciales:
- Local.
- Bodega.

Un empleado puede trabajar en cualquiera de los dos centros, dependiendo de la jornada o actividad asignada.

El centro de costos se registra en cada movimiento o jornada, no como una propiedad permanente del empleado.

Los reportes permitirán consultar Local, Bodega o todos los centros.

Los inventarios ya contemplan Local y Bodega. Se incorporará la clasificación correspondiente en los demás módulos.

## 5. Separación operativa

### Local
- Tiene Caja y turnos.
- Registra ventas y gastos.
- Participa en cierres y liquidaciones.
- Gestiona responsables y faltantes de caja.

### Bodega
- Tiene empleados y jornadas independientes.
- Tiene tarifas, pagos y bonificaciones propios.
- No participa en la Caja del Local.
- No interviene en sus ventas ni cierres.
- Sus operaciones se mantienen separadas, aunque puedan consultarse en reportes consolidados.

## 6. Nómina: control de horas, pagos y bonificaciones

El módulo se denomina Nómina, pero su primera versión se orienta al control operativo de jornadas, horas, pagos y bonificaciones.

No se implementará inicialmente un sistema tradicional completo de nómina.

### 6.1 Asignación automática

Al abrir un turno se seleccionan los empleados responsables y el centro de costos correspondiente.

Los empleados asignados al Local aparecen automáticamente en Nómina asociados al turno.

Los empleados de Bodega se registran en jornadas independientes y no participan en la operación de Caja del Local.

Un empleado puede tener uno o varios turnos en un mismo día.

### 6.2 Asistencia

Cada jornada debe permitir registrar:
- Empleado.
- Centro de costos.
- Fecha.
- Hora de llegada.
- Hora de salida.
- Horas de descanso.
- Total de horas trabajadas.
- Tarifa por hora.
- Valor calculado.
- Bonificaciones.
- Deducciones.
- Observaciones.

Las horas de descanso tendrán valor predeterminado cero.

Cálculo:

Horas trabajadas = hora de salida - hora de llegada - horas de descanso.

### 6.3 Tarifas

Las tarifas serán configurables y editables.

Se conservará la tarifa aplicada históricamente para que los cambios futuros no alteren jornadas anteriores.

### 6.4 Redondeo

El valor calculado se redondeará siempre hacia arriba al siguiente múltiplo de $100.

Fórmula:

ceil((horas trabajadas × tarifa por hora) / 100) × 100

### 6.5 Bonificaciones

Se podrán registrar bonificaciones adicionales cuando la propietaria lo considere pertinente.

Se conservarán separadas del valor ordinario de la jornada.

### 6.6 Correcciones y auditoría

Se podrán corregir errores de digitación en:
- Empleado.
- Fecha.
- Hora de llegada y salida.
- Descanso.
- Tarifa.
- Valor final.
- Bonificación.
- Observaciones.

Toda modificación exige motivo y conserva usuario, fecha, hora, valores anteriores y nuevos.

### 6.7 Liquidación y pago

Las jornadas se liquidan y pagan al finalizar el turno correspondiente.

El pago se registra como movimiento financiero en la cuenta correspondiente.

Las jornadas de Bodega se liquidan independientemente de la Caja del Local.

### 6.8 Faltantes de Caja

Al cerrar un turno del Local se calcula el faltante o sobrante.

El faltante se distribuye entre los empleados responsables de ese turno.

Cuando la distribución no sea exacta, los pesos sobrantes se asignan al responsable principal registrado en Caja y turnos.

Se presenta una casilla de verificación por empleado:
- Seleccionada: se propone registrar la deducción, sujeta a las autorizaciones legalmente necesarias.
- No seleccionada: el valor queda como información y no afecta el pago.

El faltante se incorpora automáticamente a la liquidación al iniciar el cierre, antes de solicitar confirmación de las deducciones.

Los faltantes del Local no se distribuyen entre empleados de Bodega que no participaron en ese turno.

## 7. Caja y turnos

### 7.1 Apertura

Al abrir un turno se seleccionan:
- Responsables.
- Responsable principal.
- Centro de costos correspondiente.

Los empleados de Bodega no participan en los movimientos de Caja del Local.

### 7.2 Cierre

El cierre calcula los movimientos, el efectivo disponible, los faltantes y los sobrantes.

El orden operativo es:
1. Liquidar las jornadas.
2. Iniciar el cierre.
3. Calcular el faltante o sobrante.
4. Actualizar Nómina con el faltante.
5. Distribuir el faltante entre responsables.
6. Solicitar confirmación de las casillas de deducción.
7. Confirmar liquidación y cierre.

El proceso debe ser transaccional para evitar cierres o liquidaciones parciales.

### 7.3 Bloqueo por turno

Ventas, Gastos y Nómina solo permiten registrar movimientos cuando el turno correspondiente está abierto.

Con el turno cerrado:
- No se registran movimientos.
- No se editan ni anulan registros asociados.
- Las operaciones permanecen bloqueadas hasta una reapertura autorizada.

La validación debe existir tanto en la interfaz como en el backend.

### 7.4 Reapertura

La reapertura es una operación excepcional que exige usuario autorizado, motivo obligatorio, fecha y hora, y auditoría.

## 8. Fondo fijo de Caja del Local

El fondo fijo:
- Es exclusivamente efectivo físico.
- Tiene un valor configurable.
- No se traslada a Caja principal.
- Se reserva al calcular el dinero disponible para traslado.

Ejemplo:
- Efectivo disponible: $1.500.000.
- Fondo fijo: $150.000.
- Disponible para traslado: $1.350.000.

Si el efectivo físico es inferior al fondo fijo, se permite cerrar y se registra el faltante.

### 8.1 Reposición

Al abrir el siguiente turno se calcula cuánto falta para completar el fondo fijo.

La reposición se realiza desde Caja principal.

Si Caja principal no dispone del dinero suficiente:
- Se permite abrir el turno.
- Se realiza reposición parcial.
- Se conserva el saldo pendiente.
- El sistema muestra una advertencia, pero no bloquea el trabajo.
- Las reposiciones posteriores completan el saldo pendiente.

Las reposiciones son transferencias entre cuentas, no ingresos por ventas.

### 8.2 Traslado a Caja principal

Al cerrar el turno, ControlZ calcula el importe disponible para traslado después de reservar el fondo fijo.

Solicita confirmación antes de registrar la transferencia.

Si no se confirma, el dinero permanece en Caja del Local como saldo pendiente de traslado.

Cada transferencia debe quedar registrada y auditada, sin duplicar ingresos ni gastos.

## 9. Gastos

Clases iniciales:
- Local.
- Administrativo.

Los tipos de gasto serán configurables.

Cada gasto debe conservar fecha, clase, tipo, centro de costos cuando corresponda, cuenta de pago, usuario responsable y comprobante interno.

Las modificaciones y anulaciones requieren motivo y auditoría.

## 10. Compras

Las compras deben conservar proveedor, factura, fecha, condición de pago, descuentos, productos, cantidades y costes.

La confirmación de compra actualiza inventarios y registra los movimientos financieros correspondientes.

Las compras deben permitir clasificación por centro de costos.

## 11. Ventas

Se conserva el procedimiento operativo actual del cliente:
- La auxiliar contable registra las ventas consolidadas al día siguiente.
- No se exige registrar ventas individuales por cliente ni por unidad durante el día.
- Se mantienen liquidaciones por turnos de mañana y tarde.
- La liquidación alimenta Caja sin duplicar movimientos.

## 12. Reportes

Los reportes permitirán filtrar:
- Local.
- Bodega.
- Todos los centros.

Se aplicará a ventas, gastos, compras, nómina y demás informes pertinentes.

## 13. Auditoría y seguridad

La auditoría debe identificar:
- Usuario responsable.
- Fecha y hora.
- Operación.
- Motivo cuando sea obligatorio.
- Valores anteriores y nuevos.

Las validaciones críticas deben estar implementadas en backend y no depender exclusivamente de controles visuales.

## 14. Criterios de implementación

- No eliminar ni sobrescribir información histórica.
- Evitar movimientos financieros duplicados.
- Usar transacciones para operaciones críticas.
- Mantener compatibilidad con los datos existentes.
- Conservar trazabilidad de cambios.
- Validar cada modificación con pruebas automatizadas.
- No alterar el flujo operativo real del cliente sin autorización.

## 15. Consideración legal

El registro operativo de jornadas, pagos y deducciones no sustituye las obligaciones laborales, de seguridad social ni las normas colombianas aplicables. Las deducciones deben contar con la base legal o autorización válida correspondiente.
