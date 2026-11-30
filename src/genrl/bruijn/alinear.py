"""Alinea lecturas largas contra el grafo de unitigs usando k-mers exactos como anclas.

No es un alineamiento base a base: busca k-mers de la lectura dentro de los
unitigs, agrupa los aciertos por unitig y arma el recorrido por el grafo.
Sirve con lecturas que tienen errores (sustituciones, inserciones, deleciones).
"""

import re
from collections import defaultdict

from genrl.bruijn.kmers import abrir_archivo, complemento_inverso

INVERSA = {"+": "-", "-": "+"}


def leer_fasta_con_nombres(ruta):
    nombre = None
    partes = []
    with abrir_archivo(ruta) as archivo:
        for linea in archivo:
            linea = linea.strip()
            if linea.startswith(">"):
                if nombre is not None:
                    yield nombre, "".join(partes).upper()
                palabras = linea[1:].split()
                nombre = palabras[0] if palabras else ""
                partes = []
            elif linea:
                partes.append(linea)
    if nombre is not None:
        yield nombre, "".join(partes).upper()


def construir_indice(grafo, ka, maximo_copias=4):
    indice = defaultdict(list)
    for nombre, segmento in grafo.segments.items():
        if segmento.sequence is None:
            raise ValueError(f"el segmento {nombre} no tiene secuencia")
        directa = segmento.sequence
        for orientacion, secuencia in (("+", directa), ("-", complemento_inverso(directa))):
            for posicion in range(len(secuencia) - ka + 1):
                indice[secuencia[posicion:posicion + ka]].append((nombre, orientacion, posicion))
    return {kmer: golpes for kmer, golpes in indice.items() if len(golpes) <= maximo_copias}


def construir_siguientes(grafo):
    siguientes = defaultdict(dict)
    for enlace in grafo.links:
        coincidencia = re.fullmatch(r"([0-9]+)M", enlace.overlap)
        if coincidencia is None:
            raise ValueError("solo se admiten solapamientos de la forma nM")
        solape = int(coincidencia.group(1))
        origen = (enlace.source, enlace.source_orientation)
        destino = (enlace.target, enlace.target_orientation)
        siguientes[origen][destino] = solape
        siguientes[(destino[0], INVERSA[destino[1]])][(origen[0], INVERSA[origen[1]])] = solape
    return siguientes


def formar_bloques(lectura, indice, siguientes, ka, deriva=30):
    bloques = []
    actual = None
    for q in range(len(lectura) - ka + 1):
        golpes = indice.get(lectura[q:q + ka])
        if not golpes:
            continue
        if actual is not None:
            esperada = actual["p_ult"] + (q - actual["q_ult"])
            consistentes = [g for g in golpes
                            if (g[0], g[1]) == (actual["seg"], actual["ori"]) and abs(g[2] - esperada) <= deriva]
            if consistentes:
                actual["cubierto"] += min(ka, q - actual["q_ult"])
                actual["q_ult"], actual["p_ult"] = q, consistentes[0][2]
                actual["n"] += 1
                continue
        candidatos = golpes
        if actual is not None:
            sucesores = [g for g in golpes if (g[0], g[1]) in siguientes[(actual["seg"], actual["ori"])]]
            if sucesores:
                candidatos = sucesores
        if len(candidatos) == 1:  # si es ambiguo, se espera a un k-mer que decida
            seg, ori, pos = candidatos[0]
            actual = {"seg": seg, "ori": ori, "q_ini": q, "q_ult": q, "p_ini": pos,
                      "p_ult": pos, "n": 1, "cubierto": ka}
            bloques.append(actual)
    return bloques


def buscar_puente(origen, destino, siguientes, grafo, maximo_pasos=4, largo_corto=100):
    caminos = []
    pila = [[origen]]
    while pila:
        camino = pila.pop()
        for vecino in siguientes.get(camino[-1], {}):
            if vecino == destino:
                caminos.append(camino[1:])
            elif (len(camino) <= maximo_pasos and vecino not in camino
                  and len(grafo.segments[vecino[0]].sequence) <= largo_corto):
                pila.append(camino + [vecino])
    return caminos[0] if len(caminos) == 1 else None


def armar_recorrido(bloques, siguientes, grafo, minimo_anclas=3):
    utiles = [b for b in bloques if b["n"] >= minimo_anclas]
    fusionados = []
    for bloque in utiles:
        if fusionados and (fusionados[-1]["seg"], fusionados[-1]["ori"]) == (bloque["seg"], bloque["ori"]):
            ultimo = fusionados[-1]
            ultimo["q_ult"], ultimo["p_ult"] = bloque["q_ult"], bloque["p_ult"]
            ultimo["n"] += bloque["n"]
            ultimo["cubierto"] += bloque["cubierto"]
        else:
            fusionados.append(dict(bloque))
    mejor, tramo, anclas_tramo, mejores_anclas = [], [], 0, -1
    for bloque in fusionados:
        puente = None
        if tramo:
            ultimo = (tramo[-1]["seg"], tramo[-1]["ori"])
            clave = (bloque["seg"], bloque["ori"])
            if clave in siguientes.get(ultimo, {}):
                puente = []
            else:
                camino = buscar_puente(ultimo, clave, siguientes, grafo)
                if camino is not None:
                    puente = [{"seg": s, "ori": o, "n": 0, "cubierto": 0} for s, o in camino]
        if puente is not None:
            tramo.extend(puente)
            tramo.append(bloque)
            anclas_tramo += bloque["n"]
        else:
            tramo, anclas_tramo = [bloque], bloque["n"]
        if anclas_tramo > mejores_anclas:
            mejor, mejores_anclas = list(tramo), anclas_tramo
    return mejor


def alinear_lectura(nombre, lectura, grafo, indice, siguientes, ka, minimo_anclas=3, minimo_total=10):
    recorrido = armar_recorrido(formar_bloques(lectura, indice, siguientes, ka), siguientes, grafo, minimo_anclas)
    if not recorrido or sum(b["n"] for b in recorrido) < minimo_total:
        return None
    segmentos = [(b["seg"], b["ori"]) for b in recorrido]
    largos = [len(grafo.segments[s].sequence) for s, _ in segmentos]
    desplazamientos = [0]
    for i in range(1, len(segmentos)):
        solape = siguientes[segmentos[i - 1]][segmentos[i]]
        desplazamientos.append(desplazamientos[-1] + largos[i - 1] - solape)
    largo_camino = desplazamientos[-1] + largos[-1]
    inicio_camino = desplazamientos[0] + recorrido[0]["p_ini"]
    fin_camino = min(desplazamientos[-1] + recorrido[-1]["p_ult"] + ka, largo_camino)
    inicio_lectura = recorrido[0]["q_ini"]
    fin_lectura = recorrido[-1]["q_ult"] + ka
    bloque = max(fin_lectura - inicio_lectura, fin_camino - inicio_camino)
    coincidencias = min(sum(b["cubierto"] for b in recorrido), bloque)
    hebra = "+"
    if sum(orientacion == "-" for _, orientacion in segmentos) > len(segmentos) / 2:
        segmentos = [(s, INVERSA[o]) for s, o in reversed(segmentos)]
        inicio_camino, fin_camino = largo_camino - fin_camino, largo_camino - inicio_camino
        hebra = "-"
    return {"nombre": nombre, "largo_lectura": len(lectura), "inicio_lectura": inicio_lectura,
            "fin_lectura": fin_lectura, "hebra": hebra, "recorrido": segmentos,
            "largo_camino": largo_camino, "inicio_camino": inicio_camino,
            "fin_camino": fin_camino, "coincidencias": coincidencias, "bloque": bloque,
            "calidad": 60}


def linea_gaf(alineamiento):
    camino = "".join((">" if orientacion == "+" else "<") + segmento
                     for segmento, orientacion in alineamiento["recorrido"])
    campos = [alineamiento["nombre"], alineamiento["largo_lectura"], alineamiento["inicio_lectura"],
              alineamiento["fin_lectura"], alineamiento["hebra"], camino, alineamiento["largo_camino"],
              alineamiento["inicio_camino"], alineamiento["fin_camino"], alineamiento["coincidencias"],
              alineamiento["bloque"], alineamiento["calidad"]]
    return "\t".join(str(campo) for campo in campos)