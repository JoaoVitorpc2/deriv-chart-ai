import base64
import hmac
import os
import re
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque

import httpx
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
APP_ACCESS_TOKEN = os.getenv("APP_ACCESS_TOKEN", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.6-terra").strip()
MAX_IMAGE_BYTES = 8 * 1024 * 1024
OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"

app = FastAPI(title="Deriv Chart AI", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Simple per-process safeguard. For a public multi-user deployment, add a proper
# shared rate limiter at the hosting/proxy layer as well.
recent_requests: dict[str, Deque[float]] = defaultdict(deque)
RATE_LIMIT = 18
RATE_WINDOW_SECONDS = 60 * 60


@app.get("/")
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health():
    return {"status": "ok", "configured": bool(OPENAI_API_KEY and APP_ACCESS_TOKEN)}


def _check_rate_limit(ip: str) -> None:
    now = time.time()
    queue = recent_requests[ip]
    while queue and now - queue[0] > RATE_WINDOW_SECONDS:
        queue.popleft()
    if len(queue) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Limite temporário de análises atingido. Tente novamente mais tarde.")
    queue.append(now)


def _extract_output_text(payload: dict) -> str:
    # The Responses API returns message content blocks; this also supports the
    # convenient output_text field if it is present in the response.
    direct = payload.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    chunks = []
    for item in payload.get("output", []):
        if item.get("type") != "message":
            continue
        for block in item.get("content", []):
            if block.get("type") in ("output_text", "text") and isinstance(block.get("text"), str):
                chunks.append(block["text"])
    return "\n".join(chunks).strip()


def _extract_direction(text: str) -> str:
    # Conservative fail-closed behavior: if the model fails to return the
    # required explicit first-line tag, the UI displays WAIT rather than a guess.
    first_line = text.strip().splitlines()[0] if text.strip() else ""
    match = re.match(r"^(?:DECIS[AÃ]O|DIRE[CÇ][AÃ]O|SINAL)\s*:\s*(RISE|FALL|AGUARDAR|WAIT)\b", first_line, re.IGNORECASE)
    if not match:
        return "WAIT"
    value = match.group(1).upper()
    return "WAIT" if value in ("AGUARDAR", "WAIT") else value


@app.post("/api/analyze")
async def analyze_chart(
    request: Request,
    image: UploadFile = File(...),
    market: str = Form("Volatility 100 Index"),
    candle_timeframe: str = Form("1 minuto"),
    contract_duration: str = Form("5 minutos"),
    current_price: str = Form(""),
    analysis_style: str = Form("conservadora"),
    notes: str = Form(""),
    x_app_token: str | None = Header(default=None),
):
    if not OPENAI_API_KEY:
        raise HTTPException(status_code=503, detail="O servidor ainda não recebeu a chave da API. Configure OPENAI_API_KEY.")
    if not APP_ACCESS_TOKEN:
        raise HTTPException(status_code=503, detail="O servidor ainda não foi protegido. Configure APP_ACCESS_TOKEN.")
    if not x_app_token or not hmac.compare_digest(x_app_token, APP_ACCESS_TOKEN):
        raise HTTPException(status_code=401, detail="Senha privada do app incorreta.")

    _check_rate_limit(request.client.host if request.client else "unknown")

    content_type = (image.content_type or "").lower()
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if content_type not in allowed_types:
        raise HTTPException(status_code=415, detail="Formato não suportado. Envie JPG, PNG ou WebP.")

    image_bytes = await image.read(MAX_IMAGE_BYTES + 1)
    if not image_bytes:
        raise HTTPException(status_code=400, detail="A imagem enviada está vazia.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="A imagem ultrapassa o limite de 8 MB.")

    safe_market = market[:80].strip() or "Não informado"
    safe_candle = candle_timeframe[:40].strip()
    safe_duration = contract_duration[:40].strip()
    safe_price = current_price[:40].strip() or "Não informado"
    safe_style = analysis_style[:20].strip()
    safe_notes = notes[:1200].strip() or "Nenhuma"

    prompt = f"""Analise SOMENTE a captura de tela do gráfico enviada, como um analista técnico cauteloso. O usuário quer avaliar o possível movimento para a duração informada; não execute operações.

DADOS INFORMADOS PELO USUÁRIO:
- Mercado: {safe_market}
- Período de cada candle: {safe_candle}
- Duração pretendida do contrato: {safe_duration}
- Preço atual informado: {safe_price}
- Estilo: {safe_style}
- Observações do usuário: {safe_notes}

REGRAS OBRIGATÓRIAS:
1. Comece a resposta com EXATAMENTE uma destas linhas: "DECISÃO: RISE", "DECISÃO: FALL" ou "DECISÃO: AGUARDAR". Se a imagem estiver pouco clara, faltar informação, houver conflito entre sinais ou a entrada estiver atrasada, escolha AGUARDAR.
2. Não invente RSI, MACD, médias móveis, volume, notícias, probabilidades, indicadores ou valores que não estejam visíveis ou explicitamente fornecidos. Diga claramente o que é visível e o que não pode ser verificado pela imagem.
3. Diferencie tendência maior, movimento recente, suportes/resistências aproximados e sinais de confirmação ou invalidação. Valores devem ser aproximados e só quando a escala permitir leitura.
4. Considere que uma imagem é estática: não há candles futuros, fluxo ao vivo nem garantia de que o preço continua igual. Não diga que um rompimento aconteceu se não estiver claramente visível.
5. Não apresente percentual de acerto nem promessa de lucro. Não use martingale nem recomende aumentar aposta para recuperar perdas.
6. Seja conciso, em português brasileiro, com esta estrutura após a linha inicial: "Leitura", "Pontos de atenção", "O que confirmaria", "O que invalidaria" e "Conclusão".
7. Mesmo que haja viés direcional, se o preço parecer esticado contra resistência/suporte ou a imagem não permitir confirmar, prefira AGUARDAR. Não transforme uma opinião visual em certeza.
"""

    encoded = base64.b64encode(image_bytes).decode("ascii")
    data_url = f"data:{content_type};base64,{encoded}"
    body = {
        "model": OPENAI_MODEL,
        "instructions": "Você é um assistente de leitura técnica visual prudente. Siga rigorosamente o formato e as limitações presentes na mensagem do usuário. Não execute ordens financeiras.",
        "input": [{
            "role": "user",
            "content": [
                {"type": "input_text", "text": prompt},
                {"type": "input_image", "image_url": data_url, "detail": "high"},
            ],
        }],
        "max_output_tokens": 1100,
    }

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(75.0, connect=15.0)) as client:
            response = await client.post(
                OPENAI_RESPONSES_URL,
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"},
                json=body,
            )
        if response.status_code >= 400:
            # Do not send internal details or secrets to the browser.
            if response.status_code in (401, 403):
                raise HTTPException(status_code=502, detail="A chave ou a permissão da API foi recusada. Confira a configuração do servidor.")
            if response.status_code == 429:
                raise HTTPException(status_code=503, detail="A API está temporariamente limitada ou sem saldo disponível. Confira o uso e o faturamento da API.")
            raise HTTPException(status_code=502, detail="O serviço de IA retornou um erro. Tente novamente em instantes.")
        payload = response.json()
        answer = _extract_output_text(payload)
        if not answer:
            raise HTTPException(status_code=502, detail="A IA não retornou uma análise legível. Tente outra captura.")
        return {"direction": _extract_direction(answer), "analysis": answer, "model": OPENAI_MODEL}
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="A análise demorou demais. Tente novamente com uma imagem menor.")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Não foi possível conectar ao serviço de IA. Verifique a conexão do servidor.")

@app.get("/sw.js")
async def service_worker():
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
    )
