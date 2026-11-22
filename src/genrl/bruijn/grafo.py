from collections import defaultdict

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
    