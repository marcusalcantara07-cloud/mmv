---
name: anime-studio
description: Anime imagens, desenhos e quadros de mangá em clipes curtos. Use quando o usuário pedir animação de arte enviada ou ativar a skill com imagens.
---

# Anime Studio

Crie os clipes pedidos e entregue os resultados confirmados. Preserve a ordem, a aparência e a ação das imagens.

## Geração com Higgsfield

Quando o plugin Higgsfield estiver disponível, use o fluxo Anime Studio do plugin para criar os clipes.

1. Leia as instruções atuais do Higgsfield e resolva o preset `/anime-studio`. Use as referências indicadas por ele para imagens, direção e vídeo. Não reutilize nomes de modelo, configurações, IDs de sessão ou preços antigos.
2. Examine todas as imagens e defina a função de cada uma. Preserve a ordem enviada. Se uma página tiver vários quadros e o pedido não disser quais animar, use os quadros principais e informe a seleção.
3. Para cada clipe, siga a rota de imagem inicial descrita no preset. Envie uma imagem ao serviço somente quando o fluxo precisar de uma referência carregada. Mantenha cada imagem na cena certa.
4. Consulte a cotação atual para a quantidade e as configurações planejadas. Respeite os limites definidos pelo usuário e qualquer confirmação solicitada pela ferramenta. Não aumente custo, qualidade ou quantidade sem autorização. Se os créditos forem insuficientes, informe o saldo disponível, o total cotado e o que conseguiu concluir. Não troque de modelo para contornar uma recusa.
5. Envie somente as cenas pedidas. Aguarde o estado terminal de cada trabalho. Não reenvie uma geração pendente ou incerta. Se um trabalho falhar, informe o resultado e siga as regras de recuperação da ferramenta.
6. Confira os clipes gerados e, quando solicitado, monte um vídeo na ordem original. Preserve as imagens originais. Informe o que foi gerado, duração, resolução e limitações visíveis. Não prometa fidelidade perfeita de texto ou traços.

Não crie projeto de série, elenco, cenas extras, trilha sonora ou voz sem necessidade para o pedido.

## Direção dos planos e continuidade

Antes de gerar, monte um plano curto por imagem ou painel: ordem, duração alvo, enquadramento, uma ação principal e o que deve permanecer estável. Descreva a ação como pose inicial, movimento e acomodação. Use somente o movimento necessário para a cena.

Se uma página tiver vários painéis, trate cada painel como plano separado e monte os clipes na ordem de leitura. Não interpole nem gere movimento atravessando a borda entre painéis. Para personagens recorrentes, reutilize as referências fornecidas e preserve os traços, roupa e cores que aparecem nelas; não invente detalhes ausentes.

Ao revisar, compare o começo, o fim e alguns quadros durante a ação com a imagem enviada. Procure deriva no rosto e na roupa, mãos deformadas, linhas tremendo, fundo mudando e texto ou balões alterados. Se usar interpolação local, processe cada plano separadamente e suavize só movimentos que se beneficiem disso; preserve rostos, mãos e poses de impacto. Confira uma sequência de quadros antes e depois da interpolação.

## Fluxo local

Se o usuário pedir especificamente uma alternativa local, use `scripts/studio.py`. Para uma prévia imediata, o comando `render` com `--mode camera` cria movimento de câmera usando FFmpeg. Isso movimenta o enquadramento e não anima personagens. Exemplo de sintaxe

```powershell
python .\scripts\studio.py render "C:\imagens\painel.png" --mode camera
```

O modo `toon` requer ComfyUI e os pesos do ToonCrafter. O modo `dynamic` requer ComfyUI e DynamiCrafter. Consulte [references/setup.md](references/setup.md) antes de configurar. Não baixe modelos nem instale dependências grandes sem o pedido do usuário.

Para uma cena OpenToonz existente, use `render-scene`. Para aumentar a resolução de um vídeo, use `upscale`. As ferramentas opcionais e exemplos estão em [references/tools.md](references/tools.md).
