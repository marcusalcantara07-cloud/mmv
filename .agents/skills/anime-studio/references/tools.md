# Ferramentas e limites

O fluxo principal usa FFmpeg e, se configurado, a API local do ComfyUI com o wrapper do ToonCrafter ou DynamiCrafter. As demais ferramentas abaixo são opções para trabalhos específicos. Instalar uma delas exige conferir seus requisitos, licenças de código e pesos e interfaces atuais.

| Ferramenta | Uso |
| --- | --- |
| [ToonCrafter](https://github.com/Doubiiu/ToonCrafter) | Interpolação generativa entre dois quadros. Integrado pelo wrapper ComfyUI. |
| [FramePack](https://github.com/lllyasviel/FramePack) | Geração de vídeo por difusão. Verifique a configuração e a memória necessárias para cada modelo. |
| [AnimateDiff](https://github.com/guoyww/AnimateDiff) | Módulo de movimento para modelos de difusão. |
| [OpenToonz](https://github.com/opentoonz/opentoonz) | Edição e composição 2D. A skill pode renderizar cenas `.tnz` existentes com `tcomposer`. |
| [Tahoma2D](https://github.com/tahoma2d/tahoma2d) | Alternativa de edição baseada no OpenToonz. |
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | Servidor e interface de fluxos por nós. A integração neural usa o [wrapper](https://github.com/kijai/ComfyUI-DynamiCrafterWrapper). |
| [ControlNet](https://github.com/lllyasviel/ControlNet) | Condiciona a geração com entradas como bordas e poses. A fidelidade exige revisão. |
| [Style2Paints](https://github.com/lllyasviel/style2paints) | Colorização orientada de esboços. |
| [IC-Light](https://github.com/lllyasviel/IC-Light) | Reiluminação de imagens. |
| [StoryDiffusion](https://github.com/HVision-NKU/StoryDiffusion) | Geração de sequências com mecanismos de consistência visual. |
| [LivePortrait](https://github.com/KlingAIResearch/LivePortrait) | Animação de retratos guiada por movimento. O resultado depende do retrato. |
| [LatentSync](https://github.com/bytedance/LatentSync) | Sincronia labial guiada por áudio. Teste em desenhos antes de adotar. |
| [Talking Head Anime 3](https://github.com/pkhungurn/talking-head-anime-3-demo) | Demonstrações de animação de retratos desenhados. |
| [Anime4K](https://github.com/bloc97/Anime4K) | Shaders de restauração e ampliação. A skill inclui dois shaders MIT e usa FFmpeg com libplacebo e Vulkan. |
| [RIFE](https://github.com/hzwer/ECCV2022-RIFE) | Interpolação temporal de quadros existentes. Pode produzir artefatos. |
| [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) | Ampliação de imagens, com modelos voltados a anime. |
| [Video2X](https://github.com/k4yt3x/video2x) | Processamento de vídeo com motores de ampliação e interpolação. |
| [ACE-Step](https://github.com/ACE-Music/ACE-Step) | Geração de música com modelos de áudio. |
| [MMAudio](https://github.com/hkchengrex/MMAudio) | Geração de áudio a partir de vídeo. |
| [Style-Bert-VITS2](https://github.com/litagin02/Style-Bert-VITS2) | Síntese de fala com controle de estilo. Confira os termos do modelo de voz. |

## OpenToonz e Anime4K

Para editar desenhos, abra o OpenToonz, importe os níveis e monte a exposição na Xsheet. Salve a cena no projeto com seus níveis e demais recursos. A renderização por linha de comando exige `tcomposer` instalado e acesso aos recursos do projeto.

```powershell
python .\scripts\studio.py render-scene "C:\projeto\cenas\cena.tnz" --tcomposer "C:\OpenToonz\tcomposer.exe" --fps 24 --output "C:\projeto\cena.mp4"
python .\scripts\studio.py upscale "C:\projeto\cena.mp4" --width 3840 --height 2160 --output "C:\projeto\cena-4k.mp4"
```

O comando `upscale` usa os shaders Anime4K incluídos com FFmpeg compilado com libplacebo e um dispositivo Vulkan funcional. Sem largura e altura, a saída dobra cada dimensão. Com dimensões explícitas, o resultado é ajustado ao quadro com bordas quando necessário. O aumento de resolução não cria quadros intermediários.
