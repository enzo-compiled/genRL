from collections import defaultdict
from genrl.bruijn.kmers import complemento_inverso

def construir_grafo(conteo, minimo=2):
    salidas = defaultdict(list)
    for kmer, veces in conteo.items():
        if veces >= minimo:
            salidas[kmer[:-1]].append(kmer[1:])
    return dict(salidas)

def _contar_entradas(salidas):
    entradas = defaultdict(int)
    for destinos in salidas.values():
        for destino in destinos:
            entradas[destino] += 1
    return entradas

def compactar_unitigs(salidas, k):
    entradas = _contar_entradas(salidas)

    def es_interior(nodo):
        return entradas[nodo] == 1 and len(salidas.get(nodo, [])) == 1

    secuencias = []
    nodo_inicial = []  #primer nodo de cada unitig
    nodo_final = []  #ultimo nodo de cada unitig
    visitadas = set()  #aristas ya usadas

    def recorrer(origen, destino):
        secuencia = origen + destino[-1]
        visitadas.add((origen, destino))
        actual = destino
        while es_interior(actual):
            siguiente = salidas[actual][0]      
            if (actual, siguiente) in visitadas:
                break
            visitadas.add((actual, siguiente))
            secuencia += siguiente[-1]
            actual = siguiente
        secuencias.append(secuencia)
        nodo_inicial.append(origen)
        nodo_final.append(actual)

    for origen, destinos in salidas.items():
        if not es_interior(origen):
            for destino in destinos:
                recorrer(origen, destino)

    for origen, destinos in salidas.items():
        for destino in destinos:
            if (origen, destino) not in visitadas:
                recorrer(origen, destino)

    empiezan_en = defaultdict(list)
    for i, nodo in enumerate(nodo_inicial):
        empiezan_en[nodo].append(i)
    enlaces = []
    for i, nodo in enumerate(nodo_final):
        for j in empiezan_en.get(nodo, []):
            enlaces.append((i, j))
    return secuencias, enlaces

def plegar_hebras(secuencias, enlaces):
    """Junta cada unitig con su gemelo (el mismo tramo leido desde la otra hebra).

    Sirve cuando el grafo se construyo con ambas hebras: ahi cada tramo
    aparece dos veces, una por hebra. Devuelve (secuencias, enlaces) donde
    los enlaces son (i, orientacion_i, j, orientacion_j) con "+" o "-".
    Se orienta cada unitig para que la mayoria de los enlaces queden "+ +";
    solo quedan "-" donde el genoma tiene repeticiones invertidas.
    """
    posicion = {secuencia: i for i, secuencia in enumerate(secuencias)}
    gemelo = [posicion.get(complemento_inverso(s), i) for i, s in enumerate(secuencias)]
    representante = [min(i, gemelo[i]) for i in range(len(secuencias))]

    def orientacion(i):  # 0 = "+", 1 = "-"
        return 0 if i == representante[i] else 1

    # enlaces entre representantes, con su versión espejo
    orientados = set()
    for i, j in enlaces:
        a, oa = representante[i], orientacion(i)
        b, ob = representante[j], orientacion(j)
        orientados.add((a, oa, b, ob))
        orientados.add((b, 1 - ob, a, 1 - oa))

    vecinos = defaultdict(list)
    for a, oa, b, ob in orientados:
        vecinos[a].append((b, oa, ob))
        vecinos[b].append((a, ob, oa))

    # giro[c] = 1 significa que se usa la secuencia inversa del representante
    giro = {}
    for inicio in sorted(set(representante)):
        if inicio in giro:
            continue
        giro[inicio] = 0
        pendientes = [inicio]
        while pendientes:
            actual = pendientes.pop()
            for vecino, o_actual, o_vecino in vecinos[actual]:
                if vecino not in giro:
                    giro[vecino] = o_actual ^ giro[actual] ^ o_vecino
                    pendientes.append(vecino)

    clases = sorted(set(representante))
    nuevo_indice = {c: n for n, c in enumerate(clases)}
    segmentos = [secuencias[c] if giro[c] == 0 else complemento_inverso(secuencias[c])
                 for c in clases]

    resultado = set()
    for a, oa, b, ob in orientados:
        ea, eb = oa ^ giro[a], ob ^ giro[b]
        if ea == 1 and eb == 1:
            a, ea, b, eb = b, 0, a, 0
        elif ea != eb and (b, 1 - eb, a, 1 - ea) < (a, ea, b, eb):
            a, ea, b, eb = b, 1 - eb, a, 1 - ea
        resultado.add((nuevo_indice[a], ea, nuevo_indice[b], eb))
    enlaces_finales = sorted((i, "+-"[oi], j, "+-"[oj]) for i, oi, j, oj in resultado)
    return segmentos, enlaces_finales
    