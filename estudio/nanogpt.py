"""Cliente mínimo de NanoGPT (API compatible con OpenAI). Copia del de piloto/, con los datos en estudio/datos."""

from __future__ import annotations

import json
import os
import time
from datetime import date
from functools import lru_cache
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
DATOS = AQUI / "datos"
DATOS.mkdir(exist_ok=True)
BASE_URL = "https://nano-gpt.com/api/v1"
_sesion = requests.Session()


def _leer_env(ruta: Path) -> dict:
    out = {}
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                k, v = linea.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


@lru_cache(maxsize=1)
def clave() -> str:
    """La key sale de la variable NANOGPT_API_KEY, del archivo que indique NANOGPT_ENV_FILE o del .env del repo."""
    if os.environ.get("NANOGPT_API_KEY"):
        return os.environ["NANOGPT_API_KEY"]
    rutas = [AQUI.parent / ".env", AQUI / ".env"]
    if os.environ.get("NANOGPT_ENV_FILE"):
        rutas.insert(0, Path(os.environ["NANOGPT_ENV_FILE"]))
    for ruta in rutas:
        v = _leer_env(ruta).get("NANOGPT_API_KEY")
        if v:
            return v
    raise SystemExit("Falta NANOGPT_API_KEY (variable de entorno, NANOGPT_ENV_FILE o .env en la raíz del repo)")


@lru_cache(maxsize=1)
def modelos() -> dict[str, dict]:
    """Lista de modelos con precios y opciones. Se guarda una copia por día en datos/ (para saber qué había)."""
    DATOS.mkdir(exist_ok=True)
    copia = DATOS / f"modelos_nanogpt_{date.today().isoformat()}.json"
    if copia.exists():
        datos = json.loads(copia.read_text(encoding="utf-8"))
    else:
        r = _sesion.get(f"{BASE_URL}/models", params={"detailed": "true"}, timeout=60,
                        headers={"Authorization": f"Bearer {clave()}"})
        r.raise_for_status()
        datos = r.json()
        copia.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return {m["id"]: m for m in datos.get("data", [])}


def costo(modelo: str, uso: dict | None) -> float:
    """US$ de una llamada según los precios de /models (los tokens de razonamiento vienen dentro de completion)."""
    p = (modelos().get(modelo) or {}).get("pricing") or {}
    uso = uso or {}
    return ((uso.get("prompt_tokens") or 0) * float(p.get("prompt") or 0)
            + (uso.get("completion_tokens") or 0) * float(p.get("completion") or 0)) / 1e6


def tokens_razonamiento(uso: dict | None) -> int | None:
    uso = uso or {}
    v = uso.get("reasoning_tokens")
    if v is None:
        v = (uso.get("completion_tokens_details") or {}).get("reasoning_tokens")
    return v


def llamar(cuerpo: dict, *, intentos: int = 5, timeout: int = 300) -> dict:
    """Una llamada a /chat/completions. Reintenta errores pasajeros. Si el modelo rechaza temperature o el parámetro
    de razonamiento, lo saca y reintenta, y deja anotado qué se envió de verdad.

    Devuelve {status, enviado, respuesta (json completo) o error (texto), seg, ajustes}."""
    cuerpo = dict(cuerpo)
    ajustes = []
    t0 = time.time()
    ultimo = {"status": None, "error": "sin intentos"}
    for i in range(intentos):
        try:
            r = _sesion.post(f"{BASE_URL}/chat/completions", json=cuerpo, timeout=timeout,
                             headers={"Authorization": f"Bearer {clave()}"})
        except requests.RequestException as e:
            ultimo = {"status": None, "error": str(e)}
            time.sleep(2 ** i * 2)
            continue
        if r.status_code == 200:
            try:
                j = r.json()
            except ValueError:
                ultimo = {"status": 200, "error": "json inválido: " + r.text[:2000]}
                time.sleep(2 ** i * 2)
                continue
            return {"status": 200, "enviado": cuerpo, "respuesta": j, "seg": round(time.time() - t0, 2),
                    "ajustes": ajustes}
        texto = r.text[:4000]
        ultimo = {"status": r.status_code, "error": texto}
        baja = texto.lower()
        if r.status_code == 400 and "temperature" in cuerpo and "temperature" in baja:
            cuerpo.pop("temperature")
            ajustes.append("sin_temperature")
            continue
        if r.status_code == 400 and "reasoning_effort" in cuerpo and "reasoning" in baja:
            ajustes.append(f"sin_reasoning_effort({cuerpo.pop('reasoning_effort')})")
            continue
        if r.status_code == 402:
            raise SystemExit(f"NanoGPT sin saldo: {texto[:300]}")
        if r.status_code in (408, 409, 425, 429, 500, 502, 503, 504, 529):
            time.sleep(2 ** i * 3)
            continue
        break
    return {**ultimo, "enviado": cuerpo, "seg": round(time.time() - t0, 2), "ajustes": ajustes}
