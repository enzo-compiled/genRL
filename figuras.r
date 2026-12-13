library(ggplot2)
library(tidyverse)
library(readr)
library(dplyr)
ranking_episodios <- read_csv("Desktop/genRL_local/resultados/experimento-200k/ranking_episodios.csv")
piloto_volumenes <- read_csv("Desktop/genRL_local/resultados/experimento-200k/piloto_volumenes.csv")
puentes_estados <- read_csv("Desktop/genRL_local/resultados/experimento-200k/puentes_estados.csv")
puentes_episodios <- read_csv("Desktop/genRL_local/resultados/experimento-200k/puentes_episodios.csv")
puentes_resumen <- read_csv("Desktop/genRL_local/resultados/experimento-200k/puentes_resumen.csv")
detector_topologico <- read_csv("Desktop/genRL_local/resultados/experimento-200k/detector_topologico.csv")

# glimpse(piloto_volumenes)
# glimpse(ranking_episodios)
# glimpse(puentes_episodios)
pal_politicas <- c("DQN" = "#1b9e77", "Regla directa" = "#7570b3", "Azar" = "#999999")

resumir <- function(df, y_var) {
  df |>
    mutate(politica = recode(politica, dqn = "DQN", producto = "Regla directa", azar = "Azar"),
           politica = factor(politica, levels = names(pal_politicas)),
           genoma = factor(semilla)) |>
    group_by(genoma, politica) |>
    summarise(valor = mean(.data[[y_var]]), .groups = "drop")
}

tema <- theme_minimal(base_size = 13) +
  theme(plot.caption = element_text(hjust = 0, size = 9, color = "grey30"),
        legend.position = "top",
        panel.grid.major.x = element_blank())

barras <- function(df) {
  ggplot(df, aes(genoma, valor, fill = politica)) +
    geom_col(position = position_dodge(width = 0.8), width = 0.7) +
    scale_fill_manual(values = pal_politicas, name = NULL) +
    scale_y_continuous(expand = expansion(mult = c(0, 0.05))) +
    tema
}

caption_regla <- "Regla = entradas × salidas"

# 2. Ranking
g2 <- barras(resumir(ranking_episodios, "producto_medio_prefijo")) +
  labs(x = "Grafo", y = "Producto topológico medio", caption = caption_regla)

# 3. Puentes
g3 <- barras(resumir(puentes_episodios, "con_puente_consistente_origen")) +
  labs(x = "Grafo", y = "Zonas con propuesta consistente", caption = caption_regla)

g2; g3
