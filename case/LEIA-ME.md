# Caixa do MiniClaude

![Caixa](preview.png)

Tamanho: 38 × 66,5 × 45 mm. Modelo em `miniclaude-caixa.3dm` (Rhino 8), gerado por
`gerar_caixa.py`. Os STL saem de `exportar_stl.py` e ficam em `stl/`.

## Peças

| Arquivo | O que é | Como vai na mesa |
|---|---|---|
| `stl/miniclaude-capa.stl` | A caixa (aberta embaixo) | De cabeça pra baixo, com o teto na mesa (já vem assim) |
| `stl/miniclaude-base.stl` | O piso com os apoios do ESP32 e o suporte do LED | Deitada (já vem assim) |
| `stl/miniclaude-tecla.stl` | Capinha redonda do botão, de ponta arredondada (vai por cima do pino preto) | Em pé, com o furo na mesa e a ponta pra cima (já vem assim) |

Nenhuma peça precisa de suporte. Conferido com `python checar_suporte.py stl/<peça>.stl`,
que lista toda parte virada pra baixo com mais de 45°:

- As partes que ficariam penduradas (moldura do botão e ponta dos trilhos da tela) ganharam rampas de 45° até a parede.
- As quinas do teto têm arredondamento de 1 mm, porque elas ficam na mesa.
- O resto são pontes curtas (até 23 mm, apoiadas nas duas pontas: janela da tela, furo do USB, fendas do som e fundo do bolso do botão) e detalhes de menos de 1 mm. Tudo imprime sem suporte.

Se o fatiador sugerir suporte, deixe desligado. No máximo, use "só tocando a mesa".

## Configuração sugerida (bico de 0,4 mm)

Preset pronto pro Creality Print (Ender-3 V3 KE): `preset/MiniClaude caixa 0.12.json`. Ele vai na pasta `%APPDATA%\Creality\Creality Print\7.0\user\<id>\process` e aparece como **MiniClaude caixa 0.12** depois de reabrir o programa.

- **Altura de camada:** 0,12 mm, pra deixar as curvas e a frente inclinada lisas.
- **Paredes:** 5 voltas. A parede tem 2 mm, então ela sai toda maciça, sem preenchimento.
- **Ordem das paredes:** de dentro pra fora ("Inner/Outer" ou "Interna/Externa"). A volta de fora é impressa por último, encostada nas de dentro, e dá o melhor acabamento.
- **Costura (seam):** atrás, pra não aparecer na frente.
- **Topo/fundo:** 5 camadas.
- **Material:** PLA ou PETG.

## Montagem

1. **Tela:** com a caixa de cabeça pra baixo, encaixe a placa nos dois trilhos da frente, com o vidro pra frente e os pinos pra cima. Deslize até bater no batente de cima.
2. **Botão:** empurre no bolso da lateral direita, com o pino preto pra fora, até as travinhas estalarem. Depois encaixe a capinha redonda no pino, por fora.
3. **LED:** empurre pelo furo do suporte da base, de trás pra frente, até a aba encostar. A cabecinha fica 1,5 mm pra fora.
4. **ESP32:** de pinos pra cima, nos 4 apoios do piso, com o USB pra trás. Ligue os fios. O buzzer fica solto.
5. **Fechar:** desça a caixa sobre a base até estalar nas laterais. O LED passa pela fenda da frente, e a pecinha da base fecha a fenda embaixo dele. O suporte do LED fica logo embaixo da tela e não deixa ela cair.

## Medidas usadas

- **Botão:** corpo de 12 × 12 com 3,8 de altura, pino de 3,4 de grossura subindo 3,7 (medidos).
- **LED:** corpo de 4,8 de grossura, 8,8 de altura total (medidos). Aba de 5,6 (não medida).
- **Tela:** a parte acesa ficou na janela 2,5 mm acima do centro (não medida).
- **Folga do ESP32:** 0,2 mm de cada lado (0,4 no total da largura) e 0,2 atrás (`ESP_FOLGA` no script).
