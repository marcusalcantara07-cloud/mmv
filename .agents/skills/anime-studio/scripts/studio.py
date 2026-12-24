"""Render local image animations with FFmpeg or a configured ComfyUI."""

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

CONFIG = Path(__file__).resolve().parents[1] / "config.json"
MODELS = {
    "toon": ("checkpoints/dynamicrafter/tooncrafter_512_interp-pruned-fp16.safetensors",
             "tooncrafter_512_interp-pruned-fp16.safetensors"),
    "dynamic": ("checkpoints/dynamicrafter/dynamicrafter_512_fp16_pruned.safetensors",
                "dynamicrafter_512_fp16_pruned.safetensors"),
    "clip": ("clip/stable-diffusion-2-1-clip-fp16.safetensors",
             "stable-diffusion-2-1-clip-fp16.safetensors"),
    "vision": ("clip_vision/CLIP-ViT-H-fp16.safetensors", "CLIP-ViT-H-fp16.safetensors"),
}
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


class StudioError(Exception):
    pass


def run(command, timeout=1800, cwd=None):
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=timeout, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise StudioError(f"Falha ao executar {command[0]}: {exc}") from exc
    if result.returncode:
        raise StudioError(f"{command[0]} falhou: {result.stderr[-3000:].strip()}")
    return result.stdout


def ffmpeg(*args):
    return run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                "-filter_threads", "2", *map(str, args)])


def load_config():
    if not CONFIG.exists():
        return None
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StudioError(f"Configuração inválida em {CONFIG}: {exc}") from exc


def local_url(value):
    parsed = urllib.parse.urlsplit(value)
    try:
        port = parsed.port
    except ValueError as exc:
        raise StudioError("Porta inválida.") from exc
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment or port is None):
        raise StudioError("Use um endereço HTTP local com porta, como http://127.0.0.1:8188.")
    return value.rstrip("/")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise StudioError("O servidor local redirecionou a requisição.")


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)


def request(base, path, data=None, content_type=None):
    headers = {"Content-Type": content_type} if content_type else {}
    req = urllib.request.Request(local_url(base) + path, data=data, headers=headers)
    try:
        with OPENER.open(req, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1500]
        raise StudioError(f"ComfyUI respondeu HTTP {exc.code}: {detail}") from exc
    except (OSError, urllib.error.URLError) as exc:
        raise StudioError(f"ComfyUI local indisponível em {base}: {exc}") from exc


def json_request(base, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    raw = request(base, path, data, "application/json" if data is not None else None)
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise StudioError("Resposta JSON inválida do ComfyUI.") from exc


def make_graph(mode, start, end, prompt, seed):
    def node(name, **inputs):
        return {"class_type": name, "inputs": inputs}

    graph = {
        "1": node("DownloadAndLoadDynamiCrafterModel", model=MODELS[mode][1],
                  dtype="auto", fp8_unet=False),
        "2": node("DownloadAndLoadCLIPModel", model=MODELS["clip"][1]),
        "3": node("DownloadAndLoadCLIPVisionModel", model=MODELS["vision"][1]),
        "4": node("CLIPTextEncode", clip=["2", 0], text=prompt),
        "5": node("CLIPTextEncode", clip=["2", 0], text="flicker, distorted anatomy, text, watermark"),
        "6": node("LoadImage", image=start),
    }
    common = dict(model=["1", 0], clip_vision=["3", 0], positive=["4", 0],
                  negative=["5", 0], steps=20, cfg=7.0, eta=1.0, frames=16,
                  seed=seed, fs=10, vae_dtype="auto")
    if mode == "toon":
        graph["7"] = node("LoadImage", image=end)
        graph["8"] = node("ImageBatch", image1=["6", 0], image2=["7", 0])
        graph["9"] = node("ToonCrafterInterpolation", images=["8", 0], **common)
        graph["10"] = node("ToonCrafterDecode", model=["1", 0], latent=["9", 0],
                           vae_dtype="auto", prune_last_frame=False)
        image_output = ["10", 0]
    else:
        graph["9"] = node("DynamiCrafterI2V", image=["6", 0], keep_model_loaded=True, **common)
        image_output = ["9", 0]
    graph["11"] = node("SaveImage", images=image_output,
                       filename_prefix="codex-anime-studio/" + uuid.uuid4().hex)
    return graph


def preflight(config, mode):
    if not config:
        raise StudioError("ComfyUI não configurado. Consulte references/setup.md ou use --mode camera.")
    try:
        root = Path(config["comfy_root"])
        base = local_url(config["url"])
    except (KeyError, TypeError) as exc:
        raise StudioError("Configuração ComfyUI incompleta.") from exc
    missing = [str(root / "models" / MODELS[key][0])
               for key in (mode, "clip", "vision")
               if not (root / "models" / MODELS[key][0]).is_file()]
    if missing:
        raise StudioError("Modelos ausentes:\n" + "\n".join(missing))
    graph = make_graph(mode, "placeholder.png", "placeholder.png", "anime", 0)
    for item in {v["class_type"] for v in graph.values()}:
        info = json_request(base, "/object_info/" + urllib.parse.quote(item, safe=""))
        if item not in info:
            raise StudioError(f"Nó ausente no ComfyUI: {item}. Consulte references/setup.md.")
        required = set(info[item].get("input", {}).get("required", {}))
        for value in graph.values():
            if value["class_type"] == item and required - set(value["inputs"]):
                raise StudioError(f"Versão incompatível de {item}, campos ausentes no fluxo: "
                                  + ", ".join(sorted(required - set(value["inputs"]))))
            if value["class_type"] == item and "model" in value["inputs"]:
                spec = info[item].get("input", {}).get("required", {}).get("model", [])
                choices = spec[0] if spec else None
                if isinstance(choices, list) and choices and value["inputs"]["model"] not in choices:
                    raise StudioError(f"Modelo não aceito pelo nó {item}: {value['inputs']['model']}")
    return base


def upload(base, image, folder):
    boundary = "----CodexAnime" + uuid.uuid4().hex
    parts = []
    for key, value in (("type", "input"), ("subfolder", folder), ("overwrite", "false")):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n"
                     f"{value}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; "
                 f"filename=\"{image.name}\"\r\nContent-Type: image/png\r\n\r\n".encode())
    parts.extend([image.read_bytes(), f"\r\n--{boundary}--\r\n".encode()])
    raw = request(base, "/upload/image", b"".join(parts),
                  "multipart/form-data; boundary=" + boundary)
    try:
        info = json.loads(raw)
        return "/".join(part for part in (info.get("subfolder"), info["name"]) if part)
    except (ValueError, KeyError, TypeError) as exc:
        raise StudioError("Resposta de upload inválida.") from exc


def infer(base, mode, start, end, prompt, seed, dest, timeout):
    graph = make_graph(mode, start, end, prompt, seed)
    queued = json_request(base, "/prompt", {"prompt": graph, "client_id": uuid.uuid4().hex})
    if not queued.get("prompt_id"):
        raise StudioError("ComfyUI não aceitou o fluxo: " + str(queued)[:1800])
    prompt_id = queued["prompt_id"]
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        history = json_request(base, "/history/" + urllib.parse.quote(prompt_id, safe=""))
        entry = history.get(prompt_id)
        if entry:
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise StudioError("Falha na geração neural: " + str(status.get("messages", ""))[:1800])
            images = entry.get("outputs", {}).get("11", {}).get("images")
            if images:
                if len(images) != 16:
                    raise StudioError(f"Esperados 16 quadros, recebidos {len(images)}.")
                for index, image in enumerate(images):
                    query = urllib.parse.urlencode({k: image[k] for k in
                                                    ("filename", "subfolder", "type") if k in image})
                    (dest / f"{index:06d}.png").write_bytes(request(base, "/view?" + query))
                return
            if status.get("completed"):
                raise StudioError("O fluxo terminou sem os quadros esperados.")
        time.sleep(2)
    raise StudioError(f"Tempo de espera esgotado. A tarefa {prompt_id} pode continuar no ComfyUI.")


def fit_filter(width, height):
    return (f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1")


def camera_clip(image, output, width, height, fps, seconds, reverse):
    frames = max(2, round(fps * seconds))
    factor = 2 if width <= 1920 and height <= 1080 else 1
    fit = fit_filter(width * factor, height * factor)
    ramp = f"0.045*on/{frames - 1}"
    zoom = f"1.045-{ramp}" if reverse else f"1+{ramp}"
    filt = (f"{fit},zoompan=z='{zoom}':x='iw/2-iw/zoom/2':"
            f"y='ih/2-ih/zoom/2':d={frames}:s={width}x{height}:fps={fps},setsar=1")
    ffmpeg("-i", image, "-vf", filt, "-frames:v", frames, "-an", "-c:v", "libx264",
           "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "2", output)


def neural_clip(frames, output, width, height, fps):
    ffmpeg("-framerate", "8", "-start_number", "0", "-i", frames / "%06d.png",
           "-vf", fit_filter(width, height) + f",tpad=stop_mode=clone:stop_duration=0.125,fps={fps}", "-an", "-c:v", "libx264",
           "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "2", output)


def new_video_path(value):
    output = Path(value).expanduser().resolve()
    if output.suffix.lower() != ".mp4":
        raise StudioError("A saída deve ter extensão .mp4.")
    if output.exists():
        raise StudioError(f"A saída já existe: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    return output


def check_video(path):
    probe = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                            "-of", "json", str(path)]))
    video = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video or float(probe.get("format", {}).get("duration", 0)) <= 0:
        raise StudioError("O MP4 gerado não passou na verificação.")
    return video, probe


def upscale(args):
    source = Path(args.video).expanduser().resolve()
    if not source.is_file():
        raise StudioError(f"Vídeo ausente: {source}")
    if (args.width is None) != (args.height is None):
        raise StudioError("Informe largura e altura juntas.")
    if args.width is not None and (args.width < 2 or args.height < 2 or args.width % 2 or args.height % 2):
        raise StudioError("Largura e altura devem ser números pares positivos.")
    output = new_video_path(args.output)
    shaders = Path(__file__).resolve().parent / "anime4k"
    with tempfile.TemporaryDirectory(prefix="anime4k-", dir=output.parent) as tmp:
        temp = Path(tmp)
        for name in ("restore.glsl", "upscale.glsl"):
            shutil.copyfile(shaders / name, temp / name)
        filt = ("format=yuv420p,hwupload,libplacebo=custom_shader_path=restore.glsl,"
                "libplacebo=w=iw*2:h=ih*2:custom_shader_path=upscale.glsl,"
                "hwdownload,format=yuv420p")
        if args.width is not None:
            filt += "," + fit_filter(args.width, args.height)
        finished = temp / "finished.mp4"
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
             "-init_hw_device", "vulkan=vk", "-filter_hw_device", "vk", "-i", str(source),
             "-vf", filt, "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "2",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(finished)], cwd=temp)
        video, _ = check_video(finished)
        os.replace(finished, output)
    print(json.dumps({"output": str(output), "mode": "anime4k", "width": video["width"],
                      "height": video["height"]}, ensure_ascii=False, indent=2))


def render_scene(args):
    scene = Path(args.scene).expanduser().resolve()
    if not scene.is_file() or scene.suffix.lower() != ".tnz":
        raise StudioError(f"Cena OpenToonz inválida: {scene}")
    executable = shutil.which(args.tcomposer)
    if not executable:
        raise StudioError("tcomposer não encontrado. Informe o caminho com --tcomposer.")
    executable = str(Path(executable).resolve())
    if not 1 <= args.fps <= 60 or args.timeout <= 0:
        raise StudioError("Use FPS de 1 a 60 e timeout positivo.")
    output = new_video_path(args.output)
    with tempfile.TemporaryDirectory(prefix="opentoonz-", dir=output.parent) as tmp:
        temp = Path(tmp)
        raw, sequence = temp / "render", temp / "sequence"
        raw.mkdir()
        sequence.mkdir()
        run([executable, str(scene), "-o", str(raw / "frame..png")], timeout=args.timeout)
        def natural(path):
            return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", path.name)]
        frames = sorted(raw.glob("*.png"), key=natural)
        if not frames:
            raise StudioError("tcomposer terminou sem produzir quadros PNG.")
        for i, frame in enumerate(frames):
            shutil.copyfile(frame, sequence / f"{i:06d}.png")
        finished = temp / "finished.mp4"
        ffmpeg("-framerate", args.fps, "-start_number", "0", "-i", sequence / "%06d.png",
               "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,setsar=1", "-an", "-c:v", "libx264",
               "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "2",
               "-movflags", "+faststart", finished)
        video, _ = check_video(finished)
        os.replace(finished, output)
    print(json.dumps({"output": str(output), "mode": "opentoonz", "frames": len(frames),
                      "width": video["width"], "height": video["height"]}, ensure_ascii=False, indent=2))


def render(args):
    images = [Path(p).expanduser().resolve() for p in args.images]
    for image in images:
        if not image.is_file() or image.suffix.lower() not in EXTENSIONS:
            raise StudioError(f"Imagem inválida ou ausente: {image}")
    audio = Path(args.audio).expanduser().resolve() if args.audio else None
    if audio and not audio.is_file():
        raise StudioError(f"Áudio ausente: {audio}")
    if audio:
        streams = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "a",
                                  "-show_streams", "-of", "json", str(audio)]))
        if not streams.get("streams"):
            raise StudioError(f"O arquivo não contém áudio: {audio}")
    if args.width < 2 or args.height < 2 or args.width % 2 or args.height % 2:
        raise StudioError("Largura e altura devem ser números pares positivos.")
    if not 1 <= args.fps <= 60 or not 0.25 <= args.seconds <= 60 or args.timeout <= 0:
        raise StudioError("Use FPS de 1 a 60, duração de 0,25 a 60 s e timeout positivo.")
    config = load_config() if args.mode != "camera" else None
    mode = args.mode
    if mode == "auto":
        mode = ("toon" if len(images) > 1 else "dynamic") if config else "camera"
    if mode == "toon" and len(images) < 2:
        raise StudioError("ToonCrafter precisa de pelo menos dois quadros.")
    base = preflight(config, mode) if mode in {"toon", "dynamic"} else None
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    output = (Path(args.output).expanduser() if args.output else
              Path.cwd() / "outputs" / "anime-studio" / f"anime-{stamp}.mp4").resolve()
    manifest = output.with_suffix(".json")
    if output.suffix.lower() != ".mp4":
        raise StudioError("O arquivo de saída deve ter extensão .mp4.")
    if output.exists() or manifest.exists():
        raise StudioError(f"A saída já existe: {output} ou {manifest}")
    output.parent.mkdir(parents=True, exist_ok=True)
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise StudioError(f"{tool} não encontrado no PATH.")
    with tempfile.TemporaryDirectory(prefix="anime-studio-", dir=output.parent) as tmp:
        temp = Path(tmp)
        clips = []
        if mode == "camera":
            for i, image in enumerate(images):
                clip = temp / f"clip-{i:04d}.mp4"
                camera_clip(image, clip, args.width, args.height, args.fps, args.seconds, i % 2 == 1)
                clips.append(clip)
        else:
            folder = "codex-anime-studio/" + uuid.uuid4().hex
            normalized, uploaded = [], []
            for i, image in enumerate(images):
                frame = temp / f"input-{i:04d}.png"
                ffmpeg("-i", image, "-vf", fit_filter(512, 320), "-frames:v", "1",
                       "-threads", "1", "-update", "1", frame)
                normalized.append(frame)
                uploaded.append(upload(base, frame, folder))
            count = len(images) - 1 if mode == "toon" else len(images)
            for i in range(count):
                frame_dir = temp / f"frames-{i:04d}"
                frame_dir.mkdir()
                infer(base, mode, uploaded[i], uploaded[i + 1] if mode == "toon" else None,
                      args.prompt, args.seed + i, frame_dir, args.timeout)
                shutil.copyfile(normalized[i], frame_dir / "000000.png")
                if mode == "toon":
                    shutil.copyfile(normalized[i + 1], frame_dir / "000015.png")
                clip = temp / f"clip-{i:04d}.mp4"
                neural_clip(frame_dir, clip, args.width, args.height, args.fps)
                clips.append(clip)
        finished = temp / "finished.mp4"
        if len(clips) == 1:
            shutil.copyfile(clips[0], finished)
        else:
            listing = temp / "clips.txt"
            listing.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
            ffmpeg("-f", "concat", "-safe", "1", "-i", listing, "-c", "copy",
                   "-movflags", "+faststart", finished)
        if audio:
            with_audio = temp / "with-audio.mp4"
            ffmpeg("-i", finished, "-i", audio, "-map", "0:v:0", "-map", "1:a:0",
                   "-c:v", "copy", "-af", "apad", "-c:a", "aac", "-b:a", "192k",
                   "-shortest", "-movflags", "+faststart", with_audio)
            finished = with_audio
        video, probe = check_video(finished)
        details = {"mode": mode, "images": [str(p) for p in images], "width": args.width,
                   "height": args.height, "fps": args.fps,
                   "duration_seconds": float(probe["format"]["duration"])}
        if mode == "camera":
            details["seconds_per_shot"] = args.seconds
        else:
            details.update(prompt=args.prompt, seed=args.seed, generation_fps=8)
        if audio:
            details["audio"] = str(audio)
        sidecar = temp / "manifest.json"
        sidecar.write_text(json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8")
        if output.exists() or manifest.exists():
            raise StudioError(f"A saída foi criada durante a renderização: {output} ou {manifest}")
        os.replace(finished, output)
        os.replace(sidecar, manifest)
    print(json.dumps({"output": str(output), "manifest": str(manifest), **details},
                     ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="Verifica ferramentas e configuração")
    check.add_argument("--mode", choices=("toon", "dynamic"), default="toon")
    configure = sub.add_parser("configure", help="Configura ComfyUI local")
    configure.add_argument("--comfy-root", required=True)
    configure.add_argument("--url", default="http://127.0.0.1:8188")
    render_parser = sub.add_parser("render", help="Gera um MP4")
    render_parser.add_argument("images", nargs="+")
    render_parser.add_argument("--mode", choices=("auto", "camera", "toon", "dynamic"), default="auto")
    render_parser.add_argument("--output")
    render_parser.add_argument("--audio", help="Faixa de áudio local opcional")
    render_parser.add_argument("--width", type=int, default=1280)
    render_parser.add_argument("--height", type=int, default=720)
    render_parser.add_argument("--fps", type=int, default=24)
    render_parser.add_argument("--seconds", type=float, default=3.0)
    render_parser.add_argument("--prompt", default="hand-drawn anime scene, gentle natural movement, consistent line art")
    render_parser.add_argument("--seed", type=int, default=0)
    render_parser.add_argument("--timeout", type=float, default=1800)
    upscale_parser = sub.add_parser("upscale", help="Amplia vídeo com Anime4K")
    upscale_parser.add_argument("video")
    upscale_parser.add_argument("--output", required=True)
    upscale_parser.add_argument("--width", type=int)
    upscale_parser.add_argument("--height", type=int)
    scene_parser = sub.add_parser("render-scene", help="Renderiza uma cena OpenToonz existente")
    scene_parser.add_argument("scene")
    scene_parser.add_argument("--output", required=True)
    scene_parser.add_argument("--tcomposer", default="tcomposer")
    scene_parser.add_argument("--fps", type=int, default=24)
    scene_parser.add_argument("--timeout", type=float, default=1800)
    args = parser.parse_args()
    try:
        if args.command == "configure":
            root = Path(args.comfy_root).expanduser().resolve()
            if not (root / "models").is_dir():
                raise StudioError(f"Diretório models não encontrado em {root}.")
            config = {"comfy_root": str(root), "url": local_url(args.url)}
            CONFIG.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Configuração salva em {CONFIG}")
        elif args.command == "check":
            tools = {name: shutil.which(name) for name in ("ffmpeg", "ffprobe")}
            print(json.dumps({"tools": tools, "config": str(CONFIG) if CONFIG.exists() else None},
                             ensure_ascii=False, indent=2))
            if not all(tools.values()):
                raise StudioError("Instale FFmpeg e FFprobe e adicione-os ao PATH.")
            config = load_config()
            if config:
                print("ComfyUI verificado:", preflight(config, args.mode))
            else:
                print("Modo câmera disponível. ComfyUI não configurado.")
        elif args.command == "upscale":
            upscale(args)
        elif args.command == "render-scene":
            render_scene(args)
        else:
            if args.seed < 0 or args.seed > 0xffffffffffffffff - len(args.images):
                raise StudioError("Seed fora do intervalo permitido.")
            render(args)
    except (StudioError, OSError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
