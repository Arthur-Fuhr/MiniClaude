# Caixa do MiniClaude

![Caixa](preview.png)

Tamanho: 38 × 59 × 45 mm. Modelo em `miniclaude-caixa.3dm` (Rhino 8), gerado por
`gerar_caixa.py`. Os STL saem de `exportar_stl.py` e ficam em `stl/`.

## Peças

| Arquivo | O que é | Como vai na mesa |
|---|---|---|
| `stl/miniclaude-capa.stl` | A caixa (aberta embaixo) | De cabeça pra baixo, com o teto na mesa (já vem assim) |
| `stl/miniclaude-base.stl` | O piso com os apoios do ESP32 | Deitada (já vem assim) |
| `stl/miniclaude-tecla.stl` | Capinha do botão | Com o topo na mesa (já vem assim) |

Nenhuma peça precisa de suporte.

## Configuração sugerida (bico de 0,4 mm)

- **Altura de camada:** 0,12 mm, pra deixar as curvas e a frente inclinada lisas.
- **Paredes:** 5 voltas. A parede tem 2 mm, então ela sai toda maciça, sem preenchimento.
- **Ordem das paredes:** de dentro pra fora ("Inner/Outer" ou "Interna/Externa"). A volta de fora é impressa por último, encostada nas de dentro, e dá o melhor acabamento.
- **Costura (seam):** atrás, pra não aparecer na frente.
- **Topo/fundo:** 5 camadas.
- **Material:** PLA ou PETG.

## Montagem

1. **Tela:** com a caixa de cabeça pra baixo, encaixe a placa nos dois trilhos da frente, com o vidro pra frente e os pinos pra cima. Deslize até bater no batente de cima.
2. **Botão:** empurre no bolso da lateral direita, com o pino pra fora, até as travinhas estalarem. Depois encaixe a capinha por fora.
3. **LED:** empurre no tubinho do teto até a aba encostar.
4. **ESP32:** de pinos pra cima, nos 4 apoios do piso, com o USB pra trás. Ligue os fios. O buzzer fica solto.
5. **Fechar:** desça a caixa sobre o piso até estalar nas laterais. O ESP32 segura a tela por baixo.

## Medidas ainda não conferidas na peça real

- Altura total do botão (usei 7,3 mm), altura do corpo (4 mm) e grossura do pino (7 mm).
- Posição da parte acesa da tela (usei a janela 2,5 mm acima do centro).
