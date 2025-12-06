import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from collections import deque
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Proceso:
    """Clase que representa un proceso en el sistema"""
    pid: int
    tiempo_llegada: int
    ncpu_inicial: int
    num_es: int
    tiempos_es: List[int]
    ncpu_despues_es: List[int]

    # Atributos para el estado del proceso
    tiempo_restante: int = 0
    es_completadas: int = 0
    tiempo_inicio: Optional[int] = None
    tiempo_finalizacion: Optional[int] = None
    tiempo_en_cpu: int = 0
    tiempo_en_cola: int = 0
    tiempo_total_es: int = 0  # Nuevo: tiempo total en E/S
    bloqueado_hasta: Optional[int] = None

    def __post_init__(self):
        self.tiempo_restante = self.ncpu_inicial


@dataclass
class EventoGantt:
    """Representa un evento en el diagrama de Gantt"""
    proceso: str
    inicio: int
    fin: int


class SimuladorRoundRobin:
    """Simulador del algoritmo Round Robin"""

    def __init__(self, quantum: int, tiempo_intercambio: int):
        self.quantum = quantum
        self.tiempo_intercambio = tiempo_intercambio
        self.procesos: List[Proceso] = []
        self.cola_listos = deque()
        self.eventos_gantt: List[EventoGantt] = []
        self.tiempo_actual = 0

    def agregar_proceso(self, proceso: Proceso):
        """Agrega un proceso al simulador"""
        self.procesos.append(proceso)

    def ejecutar(self):
        """Ejecuta la simulación del algoritmo Round Robin"""
        print("\n" + "=" * 80)
        print("INICIO DE LA SIMULACIÓN ROUND ROBIN")
        print("=" * 80 + "\n")

        # Ordenar procesos por tiempo de llegada
        self.procesos.sort(key=lambda p: p.tiempo_llegada)

        procesos_pendientes = self.procesos.copy()
        procesos_bloqueados = []
        proceso_actual = None
        tiempo_quantum_usado = 0

        # Comenzar en el tiempo de llegada del primer proceso
        if procesos_pendientes:
            self.tiempo_actual = procesos_pendientes[0].tiempo_llegada

        while procesos_pendientes or self.cola_listos or proceso_actual or procesos_bloqueados:
            # Primero verificar llegadas de nuevos procesos
            llegados = [p for p in procesos_pendientes if p.tiempo_llegada <= self.tiempo_actual]
            for p in sorted(llegados, key=lambda x: x.tiempo_llegada):
                print(f"[t={self.tiempo_actual}ms] Proceso P{p.pid} llega al sistema")
                self.cola_listos.append(p)
                procesos_pendientes.remove(p)

            # Luego verificar procesos que regresan de E/S
            desbloqueados = [p for p in procesos_bloqueados if p.bloqueado_hasta <= self.tiempo_actual]
            for p in sorted(desbloqueados, key=lambda x: x.bloqueado_hasta):
                print(f"[t={self.tiempo_actual}ms] Proceso P{p.pid} regresa de E/S y se inserta en la cola de listos")
                self.cola_listos.append(p)
                procesos_bloqueados.remove(p)

            # Si no hay proceso ejecutándose, tomar uno de la cola
            if proceso_actual is None and self.cola_listos:
                proceso_actual = self.cola_listos.popleft()
                tiempo_quantum_usado = 0

                if proceso_actual.tiempo_inicio is None:
                    proceso_actual.tiempo_inicio = self.tiempo_actual

                print(f"[t={self.tiempo_actual}ms] Proceso P{proceso_actual.pid} entra a CPU "
                      f"(Tiempo restante: {proceso_actual.tiempo_restante}ms)")

            # Ejecutar proceso actual
            if proceso_actual:
                # Determinar tiempo de ejecución
                tiempo_ejecutar = min(
                    self.quantum - tiempo_quantum_usado,
                    proceso_actual.tiempo_restante
                )

                # Registrar en Gantt
                self.eventos_gantt.append(EventoGantt(
                    proceso=f"P{proceso_actual.pid}",
                    inicio=self.tiempo_actual,
                    fin=self.tiempo_actual + tiempo_ejecutar
                ))

                # Avanzar tiempo
                tiempo_anterior = self.tiempo_actual
                self.tiempo_actual += tiempo_ejecutar
                proceso_actual.tiempo_restante -= tiempo_ejecutar
                proceso_actual.tiempo_en_cpu += tiempo_ejecutar
                tiempo_quantum_usado += tiempo_ejecutar

                # Actualizar tiempo en cola para procesos en espera
                for p in self.cola_listos:
                    p.tiempo_en_cola += tiempo_ejecutar

                # Verificar si el proceso terminó su ráfaga actual
                if proceso_actual.tiempo_restante == 0:
                    # Verificar si tiene más E/S pendientes
                    if proceso_actual.es_completadas < proceso_actual.num_es:
                        # Proceso se bloquea por E/S
                        tiempo_es = proceso_actual.tiempos_es[proceso_actual.es_completadas]
                        ncpu_siguiente = proceso_actual.ncpu_despues_es[proceso_actual.es_completadas]

                        print(f"[t={self.tiempo_actual}ms] Proceso P{proceso_actual.pid} se bloquea "
                              f"por E/S (Duración: {tiempo_es}ms)")

                        proceso_actual.bloqueado_hasta = self.tiempo_actual + tiempo_es
                        proceso_actual.tiempo_restante = ncpu_siguiente
                        proceso_actual.tiempo_total_es += tiempo_es  # Acumular tiempo en E/S
                        proceso_actual.es_completadas += 1
                        procesos_bloqueados.append(proceso_actual)

                        # Agregar tiempo de intercambio
                        self.tiempo_actual += self.tiempo_intercambio

                        proceso_actual = None
                    else:
                        # Proceso finaliza completamente
                        proceso_actual.tiempo_finalizacion = self.tiempo_actual
                        print(f"[t={self.tiempo_actual}ms] Proceso P{proceso_actual.pid} FINALIZA")

                        # Agregar tiempo de intercambio si hay procesos en cola
                        if self.cola_listos:
                            self.tiempo_actual += self.tiempo_intercambio

                        proceso_actual = None

                # Verificar si agotó el quantum pero aún tiene trabajo
                elif tiempo_quantum_usado >= self.quantum:
                    print(f"[t={self.tiempo_actual}ms] Proceso P{proceso_actual.pid} agota quantum "
                          f"(Tiempo restante: {proceso_actual.tiempo_restante}ms)")

                    # Verificar si llegaron nuevos procesos o se desbloquearon durante la ejecución
                    # Estos deben insertarse ANTES de reinsertar el proceso actual
                    nuevos_llegados = [p for p in procesos_pendientes
                                       if tiempo_anterior < p.tiempo_llegada <= self.tiempo_actual]
                    for p in sorted(nuevos_llegados, key=lambda x: x.tiempo_llegada):
                        print(f"[t={self.tiempo_actual}ms] Proceso P{p.pid} llega al sistema (durante ejecución)")
                        self.cola_listos.append(p)
                        procesos_pendientes.remove(p)

                    nuevos_desbloqueados = [p for p in procesos_bloqueados
                                            if tiempo_anterior < p.bloqueado_hasta <= self.tiempo_actual]
                    for p in sorted(nuevos_desbloqueados, key=lambda x: x.bloqueado_hasta):
                        print(f"[t={self.tiempo_actual}ms] Proceso P{p.pid} regresa de E/S (durante ejecución)")
                        self.cola_listos.append(p)
                        procesos_bloqueados.remove(p)

                    # Ahora sí reinsertar el proceso actual al final de la cola
                    self.cola_listos.append(proceso_actual)

                    # Agregar tiempo de intercambio
                    if self.cola_listos:
                        self.tiempo_actual += self.tiempo_intercambio

                    proceso_actual = None
            else:
                # No hay procesos listos, avanzar al siguiente evento
                if procesos_bloqueados or procesos_pendientes:
                    siguiente_evento = float('inf')

                    if procesos_bloqueados:
                        siguiente_evento = min(siguiente_evento,
                                               min(p.bloqueado_hasta for p in procesos_bloqueados))

                    if procesos_pendientes:
                        siguiente_evento = min(siguiente_evento,
                                               min(p.tiempo_llegada for p in procesos_pendientes))

                    if siguiente_evento > self.tiempo_actual:
                        print(f"[t={self.tiempo_actual}ms] CPU en espera (idle) - avanzando a t={siguiente_evento}ms")
                        self.tiempo_actual = siguiente_evento
                else:
                    # No quedan procesos por ejecutar
                    break

        print("\n" + "=" * 80)
        print("FIN DE LA SIMULACIÓN")
        print("=" * 80 + "\n")

    def calcular_metricas(self):
        """Calcula y muestra las métricas de rendimiento"""
        print("\n" + "=" * 80)
        print("MÉTRICAS DE RENDIMIENTO")
        print("=" * 80 + "\n")

        suma_tv = 0
        suma_te = 0

        for p in self.procesos:
            # Tiempo de vuelta (TV) = Tiempo de finalización - Tiempo gastado en E/S - Tiempo de llegada
            tv = p.tiempo_finalizacion - p.tiempo_total_es - p.tiempo_llegada

            # Tiempo de espera (TE) = Tiempo en que se le asignó procesador por primera vez - Tiempo de llegada
            te = p.tiempo_inicio - p.tiempo_llegada

            suma_tv += tv
            suma_te += te

            print(f"Proceso P{p.pid}:")
            print(f"  - Tiempo de llegada: {p.tiempo_llegada}ms")
            print(f"  - Tiempo de primer asignación a CPU: {p.tiempo_inicio}ms")
            print(f"  - Tiempo de finalización: {p.tiempo_finalizacion}ms")
            print(f"  - Tiempo en CPU: {p.tiempo_en_cpu}ms")
            print(f"  - Tiempo total en E/S: {p.tiempo_total_es}ms")
            print(f"  - Tiempo de vuelta (TV): {tv}ms")
            print(f"  - Tiempo de espera (TE): {te}ms")
            print()

        # Promedios
        n = len(self.procesos)
        tv_medio = suma_tv / n
        te_medio = suma_te / n

        print(f"Tiempo de vuelta medio: {tv_medio:.2f}ms")
        print(f"Tiempo de espera medio: {te_medio:.2f}ms")
        print("=" * 80 + "\n")

    def generar_diagrama_gantt(self):
        """Genera el diagrama de Gantt usando matplotlib"""
        fig, ax = plt.subplots(figsize=(16, 6))

        # Colores para cada proceso
        colores = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8',
                   '#F7DC6F', '#BB8FCE', '#85C1E2', '#F8B739', '#52B788']

        procesos_unicos = sorted(set(e.proceso for e in self.eventos_gantt),
                                 key=lambda x: int(x[1:]))
        color_map = {proceso: colores[i % len(colores)]
                     for i, proceso in enumerate(procesos_unicos)}

        # Dibujar barras
        altura = 0.8
        y_pos = 1

        for evento in self.eventos_gantt:
            duracion = evento.fin - evento.inicio
            ax.barh(y_pos, duracion, left=evento.inicio, height=altura,
                    color=color_map[evento.proceso], edgecolor='black', linewidth=1.5)

            # Agregar etiqueta del proceso en el centro de la barra
            centro = evento.inicio + duracion / 2
            ax.text(centro, y_pos, evento.proceso, ha='center', va='center',
                    fontweight='bold', fontsize=10)

        # Configurar ejes
        ax.set_ylim(0.5, 1.5)
        ax.set_xlim(0, max(e.fin for e in self.eventos_gantt) + 10)
        ax.set_xlabel('Tiempo (ms)', fontsize=12, fontweight='bold')
        ax.set_ylabel('Cola de Listos', fontsize=12, fontweight='bold')
        ax.set_yticks([])

        # Agregar líneas verticales en los puntos de cambio
        tiempos_cambio = sorted(set([e.inicio for e in self.eventos_gantt] +
                                    [e.fin for e in self.eventos_gantt]))
        for t in tiempos_cambio:
            ax.axvline(x=t, color='gray', linestyle='--', linewidth=0.5, alpha=0.7)

        # Agregar marcas de tiempo
        ax.set_xticks(tiempos_cambio)
        ax.tick_params(axis='x', rotation=45)

        # Título
        ax.set_title(f'Diagrama de Gantt - Round Robin (Quantum={self.quantum}ms, '
                     f'T.Intercambio={self.tiempo_intercambio}ms)',
                     fontsize=14, fontweight='bold', pad=20)

        # Agregar cuadrícula
        ax.grid(axis='x', alpha=0.3, linestyle=':')

        plt.tight_layout()
        plt.show()


def solicitar_entero(mensaje: str, minimo: int = 0) -> int:
    """
    Solicita un número entero al usuario con validación.

    Args:
        mensaje: Mensaje a mostrar al usuario
        minimo: Valor mínimo aceptable (por defecto 0)

    Returns:
        El número entero ingresado por el usuario
    """
    while True:
        try:
            valor = input(mensaje)
            if valor.strip() == "":
                print(f"  ⚠️  Error: Debe ingresar un valor. Intente nuevamente.")
                continue

            valor_int = int(valor)

            if valor_int < minimo:
                print(f"  ⚠️  Error: El valor debe ser mayor o igual a {minimo}. Intente nuevamente.")
                continue

            return valor_int

        except ValueError:
            print(f"  ⚠️  Error: '{valor}' no es un número válido. Intente nuevamente.")


def solicitar_float(mensaje: str, minimo: float = 0) -> float:
    """
    Solicita un número decimal al usuario con validación.

    Args:
        mensaje: Mensaje a mostrar al usuario
        minimo: Valor mínimo aceptable (por defecto 0)

    Returns:
        El número decimal ingresado por el usuario
    """
    while True:
        try:
            valor = input(mensaje)
            if valor.strip() == "":
                print(f"  ⚠️  Error: Debe ingresar un valor. Intente nuevamente.")
                continue

            valor_float = float(valor)

            if valor_float < minimo:
                print(f"  ⚠️  Error: El valor debe ser mayor o igual a {minimo}. Intente nuevamente.")
                continue

            return valor_float

        except ValueError:
            print(f"  ⚠️  Error: '{valor}' no es un número válido. Intente nuevamente.")


def main():
    """Función principal del programa"""
    print("\n" + "=" * 80)
    print("SIMULADOR DE PLANIFICACIÓN ROUND ROBIN")
    print("=" * 80 + "\n")

    # Solicitar parámetros del algoritmo
    quantum = solicitar_entero("Ingrese el quantum (en ms): ", minimo=1)
    tiempo_intercambio = solicitar_entero("Ingrese el tiempo de intercambio de proceso (en ms): ", minimo=0)

    # Crear simulador
    simulador = SimuladorRoundRobin(quantum, tiempo_intercambio)

    # Solicitar número de procesos
    num_procesos = solicitar_entero("\nIngrese el número de procesos: ", minimo=1)

    # Solicitar datos de cada proceso
    for i in range(num_procesos):
        print(f"\n{'-' * 40}")
        print(f"Proceso P{i}")
        print(f"{'-' * 40}")

        tiempo_llegada = solicitar_entero(f"  Tiempo de llegada (ms): ", minimo=0)

        # Solicitar NCPU en quantums y convertir a ms
        ncpu_quantums = solicitar_float(f"  NCPU inicial (en quantums): ", minimo=0.01)
        ncpu_inicial = int(ncpu_quantums * quantum)
        print(f"    → NCPU inicial en ms: {ncpu_inicial}ms")

        num_es = solicitar_entero(f"  Número de operaciones E/S: ", minimo=0)

        tiempos_es = []
        ncpu_despues_es = []

        if num_es > 0:
            print(f"\n  Configuración de las {num_es} operaciones E/S:")
            for j in range(num_es):
                print(f"\n  [E/S #{j + 1}]")

                # Solicitar tiempo de E/S en quantums y convertir a ms
                tiempo_es_quantums = solicitar_float(f"    Tiempo de E/S (en quantums): ", minimo=0.01)
                tiempo_es_ms = int(tiempo_es_quantums * quantum)
                print(f"      → Tiempo de E/S en ms: {tiempo_es_ms}ms")

                # Solicitar NCPU después de E/S en quantums y convertir a ms
                ncpu_quantums_nuevo = solicitar_float(f"    NCPU después de E/S (en quantums): ", minimo=0.01)
                ncpu_nuevo_ms = int(ncpu_quantums_nuevo * quantum)
                print(f"      → NCPU después de E/S en ms: {ncpu_nuevo_ms}ms")

                tiempos_es.append(tiempo_es_ms)
                ncpu_despues_es.append(ncpu_nuevo_ms)

        proceso = Proceso(
            pid=i,
            tiempo_llegada=tiempo_llegada,
            ncpu_inicial=ncpu_inicial,
            num_es=num_es,
            tiempos_es=tiempos_es,
            ncpu_despues_es=ncpu_despues_es
        )

        simulador.agregar_proceso(proceso)
        print(f"  ✓ Proceso P{i} agregado correctamente")

    # Ejecutar simulación
    simulador.ejecutar()

    # Calcular y mostrar métricas
    simulador.calcular_metricas()

    # Generar diagrama de Gantt
    print("Generando diagrama de Gantt...")
    simulador.generar_diagrama_gantt()


if __name__ == "__main__":
    main()
