# Configuração do motor neural

A prévia de câmera já funciona com Python 3.9+, FFmpeg e FFprobe no PATH. O motor neural é opcional e exige um ComfyUI local funcional, memória de GPU adequada e modelos. O script não instala pacotes nem baixa modelos.

## ComfyUI

1. Siga a [instalação oficial](https://docs.comfy.org/installation/manual_install) para o seu hardware. Confira a compatibilidade da GPU com o backend escolhido. O wrapper descreve picos de aproximadamente 17 GB para ToonCrafter em 512 × 320 na configuração testada pelo autor. O uso real varia.
2. Instale [ComfyUI-DynamiCrafterWrapper](https://github.com/kijai/ComfyUI-DynamiCrafterWrapper) em `ComfyUI/custom_nodes` e suas dependências no ambiente Python do próprio ComfyUI, conforme o README do wrapper. Reinicie o ComfyUI.
3. Obtenha os pesos conforme as condições de cada modelo. Os nomes e caminhos esperados relativos à pasta `ComfyUI/models` são

   - `checkpoints/dynamicrafter/tooncrafter_512_interp-pruned-fp16.safetensors` para dois ou mais quadros
   - `checkpoints/dynamicrafter/dynamicrafter_512_fp16_pruned.safetensors` para animar uma imagem por difusão
   - `clip/stable-diffusion-2-1-clip-fp16.safetensors` para o codificador de texto
   - `clip_vision/CLIP-ViT-H-fp16.safetensors` para o codificador visual

   Os dois primeiros estão no [repositório de pesos do wrapper](https://huggingface.co/Kijai/DynamiCrafter_pruned). O codificador visual está em [Kijai/CLIPVisionModelWithProjection_fp16](https://huggingface.co/Kijai/CLIPVisionModelWithProjection_fp16). O wrapper obtém o codificador de texto de `text_encoder/model.fp16.safetensors` em [stabilityai/stable-diffusion-2-1](https://huggingface.co/stabilityai/stable-diffusion-2-1). Salve-o com o nome indicado. O acesso pode exigir conta e aceite de termos. Confira as licenças dos pesos e componentes para o uso pretendido.

4. Inicie o servidor em `http://127.0.0.1:8188`. O diretório configurado abaixo deve ser o mesmo usado pelo servidor. A skill envia as imagens para esse servidor local e salva quadros na pasta de saída do ComfyUI. Os arquivos enviados também ficam na pasta de entrada do ComfyUI.
5. Na pasta da skill, execute no PowerShell

   ```powershell
   python .\scripts\studio.py configure --comfy-root "C:\caminho\para\ComfyUI"
   python .\scripts\studio.py check --mode toon
   python .\scripts\studio.py check --mode dynamic
   ```

   Para outra porta, acrescente `--url http://127.0.0.1:8189` ao comando `configure`. Instale apenas o peso do modo que pretende usar. O modo automático escolhe `toon` para duas ou mais imagens e `dynamic` para uma imagem quando há configuração.

## Uso e limites

```powershell
python .\scripts\studio.py render "C:\imagens\inicio.png" "C:\imagens\fim.png" --mode toon --prompt "hand-drawn animation, the character turns their head"
python .\scripts\studio.py render "C:\imagens\retrato.png" --mode dynamic --prompt "gentle wind moves the hair"
python .\scripts\studio.py render "C:\imagens\cena.png" --mode camera
```

Os modelos produzem 16 quadros por trecho em 512 × 320. A exportação usa 8 quadros gerados por segundo e repete quadros para atingir o FPS solicitado. A imagem é ajustada com bordas pretas quando a proporção difere. A exportação em 720p ou 4K amplia os quadros, sem criar detalhes nativos nessa resolução. O ToonCrafter pode alterar traços e anatomia entre os quadros. Use imagens com composição e personagem semelhantes e revise o vídeo.

O script consulta a API local descrita na [documentação do ComfyUI](https://docs.comfy.org/development/comfyui-server/comms_routes). Se uma versão futura do wrapper alterar os nós, a verificação pode indicar incompatibilidade. Se a tarefa ultrapassar o tempo de espera, confira a fila no ComfyUI antes de reenviar.
