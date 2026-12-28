"""Guion por diapositiva: (quién, segundos, texto). Lo usan las notas del .pptx."""
K, P = "Kevin", "Piero"
GUION = [
 (K, 30, "Buenos días, miembros del jurado. Somos Kevin Huaripata y Piero Nuñez, y con César Caqui desarrollamos VitalCore. "
         "Es un programa que ayuda a decidir a qué paciente revisar primero en una sala de observación, sin llenar al personal de falsas alarmas. "
         "Todo lo que verán es una simulación: no es un equipo médico."),
 (K, 15, "Este es el equipo. Los tres somos estudiantes de Ingeniería de Telecomunicaciones. "
         "Hoy exponemos Piero y yo. El trabajo es de los tres."),
 (K, 45, "En los hospitales peruanos, muchos pacientes esperan horas en observación. En cinco hospitales de EsSalud, el 60 % pasa ahí 12 horas o más. "
         "Además, en una supervisión nacional, el personal de enfermería no alcanzaba en el 60,7 % de los casos. "
         "Poner monitores no basta. En un estudio de cuidados intensivos de Estados Unidos, casi 9 de cada 10 alarmas de arritmia revisadas eran falsas. "
         "Cuando todo suena, el personal puede dejar de responder. Eso se llama fatiga de alarmas."),
 (K, 45, "Revisamos qué existe. El puntaje NEWS, muy usado en el Reino Unido, predice bien el deterioro, pero mira un solo instante. "
         "El reto PhysioNet de 2015 redujo falsas alarmas, pero de un paciente a la vez. "
         "En el Perú encontramos un prototipo en Trujillo que mide los signos, sin alarmas, y una tesis de la Universidad Continental que detecta anomalías. "
         "No encontramos uno que ordene a varios pacientes a la vez y lo compare con una referencia. Ese es nuestro espacio."),
 (K, 35, "El problema es la excesiva generación de alertas que no llevan a ninguna acción. "
         "Nuestro objetivo es reducir las falsas alertas y medir qué pasa con la detección y el retraso, porque callar alarmas es fácil: lo difícil es no perder casos. "
         "Tenemos cinco objetivos: simular, revisar la calidad de los datos, detectar, ordenar con motivos y comparar. "
         "Piero les explica cómo lo hicimos."),
 (P, 40, "Gracias, Kevin. VitalCore tiene cuatro pasos. Primero revisa si la lectura es confiable: descarta valores imposibles, repetidos o saltos bruscos. "
         "Segundo, compara al paciente con su propio valor habitual. Tercero, espera a que el cambio se mantenga: al menos 4 de 5 lecturas. "
         "Y cuarto, ordena a los pacientes y dice por qué. "
         "Si se pierde la señal, da un aviso técnico aparte: no tener datos no significa que el paciente esté bien."),
 (P, 35, "Como no podemos provocar emergencias, construimos un simulador. Cada signo es la suma de cuatro partes: el valor normal del paciente, un ruido, el efecto de moverse y el evento que nosotros insertamos. "
         "Como sabemos cuándo ocurre cada evento, podemos contar aciertos y errores. "
         "Usamos Python para el cálculo y Next.js para el tablero. Todo corre en una laptop y está publicado en GitHub."),
 (P, 45, "La alerta sale por tres reglas. Una: un valor crítico que se mantiene. Dos: el oxígeno cambia junto con otro signo. "
         "Tres: el pulso y la respiración cambian juntos por más tiempo, 9 de 10 lecturas, y el paciente no está en actividad. Basta una de las tres. "
         "Luego, un puntaje ordena la lista: pesa más el signo más grave y suma si hay varios signos afectados. "
         "Son reglas que se pueden leer y revisar, no una caja negra."),
 (P, 50, "Para ser justos, fijamos los criterios antes de probar. Calibramos con 30 escenarios y probamos con otros 60 que el programa nunca había visto: 300 eventos en total. "
         "Comparamos con dos referencias basadas en NEWS2. R1 suena con un solo valor crítico. R2 suma los tres signos. Son parciales, porque no incluyen presión ni temperatura. "
         "Exigimos tres cosas a la vez: menos falsas alertas, no más de 5 minutos de retraso, y no perder más de 10 puntos de detección. "
         "Kevin les muestra el sistema."),
 (K, 120, "[DEMO EN VIVO] Aquí hay 20 pacientes simulados y son las 13:21. La lista muestra 5 pacientes en orden de prioridad. "
          "En el primero, cama 6, el pulso y la respiración llevan largo tiempo alterados: su pulso habitual es 73 y ahora está en 93. "
          "A la derecha, la cama 13 perdió la señal: es un aviso técnico, no una alerta médica. "
          "Hasta esta hora, VitalCore emitió 5 episodios; R1 emitió 108. "
          "Si pulso Atender, queda registrado. Y si entro a un paciente, veo su evolución y el motivo. Piero sigue con los resultados."),
 (P, 50, "Estos son los resultados en los 60 escenarios de prueba. A la izquierda, los eventos detectados: VitalCore 99,3 % y R1 94,3 %. "
         "A la derecha, las falsas alertas por paciente y por día: R1 da casi 20 y VitalCore, 0,57. "
         "Es decir, menos ruido sin perder detección, con 8 minutos de retraso típico frente a 7 de R1. "
         "Nuestra primera versión perdía más casos: en esta misma prueba detecta el 89 %. El jurado observó esa pérdida y por eso rediseñamos las reglas."),
 (P, 25, "Aquí está cada objetivo con su medida y su dictamen. Las 60 simulaciones se repiten exactamente. Todas las alertas tienen motivo. "
         "Una segunda implementación de las reglas coincidió en 180 de 180 casos. "
         "Y frente a R1 y a R2 se cumplen los tres criterios que fijamos antes."),
 (P, 45, "También buscamos dónde falla. Usamos 38 registros reales y públicos de cuidados intensivos. VitalCore emitió 44 % menos alertas que R1, pero todavía casi 25 por paciente y por día. "
         "Es mucho más que en la simulación. Son pacientes muy graves y los registros no dicen qué alertas eran correctas. "
         "Por eso no afirmamos que esto funcione igual en un hospital. "
         "Además, los sensores mal puestos por varios minutos y el doble de ruido siguen siendo un problema."),
 (K, 30, "En resumen, este es el alcance. Sí: un prototipo reproducible, probado en simulación, que explica cada alerta. "
         "No: no es un equipo médico, no diagnostica y no está validado con pacientes. "
         "Le falta incluir la presión: en otro conjunto de datos, 242 momentos de alerta tenían la presión en nivel crítico."),
 (K, 35, "Concluimos tres cosas. En simulación, VitalCore baja las falsas alertas de 0,83 a 0,024 por paciente y por hora, sin perder detección. "
         "Cada alerta se puede explicar y revisar. Y con señales reales aún hay demasiadas alertas. "
         "Recomendamos sumar la presión, ajustar límites por paciente y trabajar con un hospital y su comité de ética, primero midiendo, sin intervenir en la atención."),
 (K, 15, "Agradecemos a la Unidad de Calidad y Acreditación, al doctor Dinau y al jurado, cuyas observaciones mejoraron este trabajo. "
         "Quedamos atentos a sus preguntas."),
 (K, 0, "Lámina de respaldo. No se expone; queda en pantalla si preguntan por las fuentes."),
]
if __name__ == "__main__":
    for i, (q, s, t) in enumerate(GUION, 1):
        w = len(t.split())
        print(f"{i:2d} {q:6s} {s:4d}s {w:4d} palabras  {60 * w / s if s else 0:4.0f} ppm")
    print({q: sum(s for a, s, _ in GUION if a == q) / 60 for q in (K, P)}, sum(s for _, s, _ in GUION) / 60, "min")
