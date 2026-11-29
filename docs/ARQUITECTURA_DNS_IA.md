# Arquitectura de GuardDNS: DNS principal e IA auxiliar

## Flujo de operación

1. El cliente envía una consulta al DNS Gateway.
2. El gateway verifica si el dominio aparece en su lista local de amenazas.
3. Si no existe coincidencia, consulta al servicio IA FastAPI para obtener una clasificación y un puntaje de riesgo.
4. El gateway aplica la decisión configurada y registra la consulta en la bitácora.
5. Si la IA no responde, el gateway no se detiene: continúa con la resolución upstream y registra el resultado como «Sin análisis».

## Componentes separados

| Componente | Función | ¿Puede funcionar sin el otro? |
|---|---|---|
| DNS Gateway | Resolver consultas, aplicar lista local y reenviar a upstream | Sí, puede resolver sin IA |
| Asistente IA | Analizar el dominio y devolver riesgo, clase y señales | Sí, puede atender pruebas manuales sin que el equipo use el gateway |
| Dashboard / MySQL | Visualizar y conservar registros | No participa en la resolución DNS |

## Aprendizaje supervisado

Las correcciones sobre análisis manuales se conservan en MySQL. Antes de utilizarlas, deben ser revisadas y exportadas a un CSV verificado. El entrenamiento se ejecuta bajo control del administrador. No existe aprendizaje automático instantáneo a partir de cada clic.
