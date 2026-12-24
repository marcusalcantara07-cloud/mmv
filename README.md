# Anime Studio

Uma skill do Codex para animar imagens, ilustrações e quadros de mangá.

## Usar no Codex

Clone este repositório ou copie `.agents/skills/anime-studio` para o seu projeto. Abra o projeto no Codex e use a skill com imagens anexadas:

```text
$anime-studio Anime estes quadros em ordem.
```

## Geração de vídeo

Com o plugin Higgsfield conectado, a skill usa o fluxo Anime Studio para criar clipes, estimar o custo e entregar os resultados. A geração consome créditos. O fluxo acompanha os limites e as confirmações pedidos pelo usuário.

Para uma prévia local com movimento de câmera, use FFmpeg:

```powershell
python .\.agents\skills\anime-studio\scripts\studio.py render "C:\imagens\painel.png" --mode camera
```

Esse modo movimenta o enquadramento. Para geração local de quadros, os modos ToonCrafter e DynamiCrafter precisam de ComfyUI, GPU e pesos próprios. Consulte `references/setup.md`.

O aumento com Anime4K usa shaders licenciados por MIT, incluídos com a licença e os créditos em `scripts/anime4k`.
