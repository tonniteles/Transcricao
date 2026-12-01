# API de Transcrição e Diarização — Guia de Consumo

API HTTPS local que recebe um arquivo de áudio e devolve a transcrição separada por locutor
(quem falou o quê, com tempos de início e fim).

- **URL base (padrão):** `https://<IP_DO_SERVIDOR>:8000`
  (substitua `<IP_DO_SERVIDOR>` pelo IP da máquina onde a API roda, ex.: `https://192.168.0.50:8000`;
  na própria máquina use `https://127.0.0.1:8000`)
- **HTTPS:** certificado próprio do servidor — o cliente precisa confiar no arquivo `ca.crt`
  (ver [Certificado HTTPS](#certificado-https))
- **Formato de envio:** `multipart/form-data`
- **Autenticação:** token por cliente no header `Authorization: Bearer <token>` (ver [Autenticação](#autenticação))
- **Tamanho máximo do upload:** 500 MB por padrão (`MAX_UPLOAD_MB` no `.env` do servidor)
- **Duração máxima do áudio:** 4 horas por padrão (`MAX_DURACAO_MIN`); áudios mais longos devem ser divididos
- **Documentação interativa (Swagger):** `GET /docs` e **especificação OpenAPI:** `GET /openapi.json`
  — desligadas por padrão; o administrador pode habilitá-las (`DOCS_HABILITADOS=true`)

> **Acesso pela rede:** o serviço systemd escuta em `0.0.0.0:8000`, ou seja, aceita conexões
> de outras máquinas. Se houver firewall no servidor, libere a porta (ex.: `sudo ufw allow 8000/tcp`).
> O tráfego é criptografado (HTTPS); conexões em `http://` não são aceitas.
> O servidor pode aceitar conexões **apenas de IPs cadastrados** no firewall: se a conexão não
> abrir (timeout / recusada), informe ao administrador o IP público de onde seu sistema acessa a API.

---

## Sumário

- [Certificado HTTPS](#certificado-https)
- [Autenticação](#autenticação)
- [Endpoints](#endpoints)
  - [GET /health](#get-health)
  - [POST /transcrever](#post-transcrever)
- [Formatos de resposta](#formatos-de-resposta)
- [Erros](#erros)
- [Desempenho, filas e timeouts](#desempenho-filas-e-timeouts)
- [Exemplos de clientes](#exemplos-de-clientes)
  - [curl](#curl)
  - [Python](#python-requests)
  - [JavaScript / Node.js](#javascript--nodejs)
  - [PHP](#php)
- [Boas práticas](#boas-práticas)

---

## Certificado HTTPS

A API usa um certificado emitido por uma autoridade certificadora (CA) **própria do servidor**,
não por uma CA pública. Por isso o cliente precisa receber do administrador o arquivo **`ca.crt`**
e configurá-lo como confiável — sem isso a conexão falha com erro de certificado
(`SSL certificate problem: unable to get local issuer certificate`, `CERTIFICATE_VERIFY_FAILED`…).

| Cliente | Como confiar no `ca.crt` |
|---|---|
| curl | `curl --cacert ca.crt ...` |
| Python `requests` | `requests.post(..., verify="ca.crt")` |
| Python `httpx` | `httpx.Client(verify="ca.crt")` |
| Node.js | variável de ambiente `NODE_EXTRA_CA_CERTS=/caminho/ca.crt` ao iniciar o processo |
| PHP (cURL) | `CURLOPT_CAINFO => "/caminho/ca.crt"` |
| Linux (todo o sistema) | `sudo cp ca.crt /usr/local/share/ca-certificates/transcricao.crt && sudo update-ca-certificates` |
| Windows (todo o sistema) | PowerShell como administrador: `Import-Certificate -FilePath ca.crt -CertStoreLocation Cert:\LocalMachine\Root` |
| Navegador (Swagger em `/docs`) | instale no sistema (linhas acima) ou importe nas configurações de certificados do navegador, como **autoridade** |

- O certificado vale para o IP/nome do servidor cadastrado nele. Acessar por outro IP ou nome
  dá erro de nome (`hostname mismatch`) — peça ao administrador para incluí-lo.
- **Não desative a verificação** (`curl -k`, `verify=False`, `CURLOPT_SSL_VERIFYPEER => false`):
  a criptografia continua, mas qualquer máquina no caminho poderia se passar pelo servidor e
  capturar o token.
- O `ca.crt` é público (pode ser distribuído livremente); o que é secreto fica só no servidor.

---

## Autenticação

Cada sistema/cliente recebe um token próprio, cadastrado pelo administrador do servidor
(veja "Clientes e tokens" no README). Envie-o em toda chamada a `POST /transcrever`:

```http
Authorization: Bearer <seu_token>
```

- `GET /health` não exige token (nem `/docs` e `/openapi.json`, quando habilitados).
- Com o Swagger habilitado (`/docs`), clique em **Authorize** e cole o token para testar pelo navegador.
- Token ausente, inválido ou revogado → `401 Unauthorized`.
- **Bloqueio automático:** um IP que erra o token **10 vezes em 10 minutos** fica bloqueado
  por **1 hora** — nesse período as conexões simplesmente não abrem (timeout / recusada), em
  qualquer endpoint. Não repita automaticamente uma chamada que recebeu `401`: corrija o token.
  Se o bloqueio acontecer por engano, peça ao administrador para liberar o IP.
- O token e o tamanho do arquivo são verificados **antes** do upload: uma chamada recusada
  não chega a transferir o áudio.
- Guarde o token como senha (variável de ambiente / cofre de segredos), nunca no código-fonte
  ou no front-end de um site.

---

## Endpoints

### `GET /health`

Verifica se o serviço está no ar e se os modelos já foram carregados na GPU.

**Resposta `200 OK`:**

```json
{ "status": "ok", "modelos_carregados": true }
```

> Logo após iniciar o serviço os modelos podem levar alguns segundos (ou minutos, no
> primeiro download) para carregar. Enquanto isso a porta pode ainda não responder.

---

### `POST /transcrever`

Transcreve e diariza um arquivo de áudio.

**Content-Type:** `multipart/form-data` · **Autenticação:** `Authorization: Bearer <token>` (obrigatória)

| Campo | Tipo | Obrigatório | Padrão | Descrição |
|---|---|---|---|---|
| `arquivo` | arquivo | **sim** | — | Áudio ou vídeo nos formatos aceitos: `mp3`, `wav`, `m4a`, `mp4`, `mov`, `ogg`, `opus`, `flac`, `aac`, `wma`, `webm`, `mkv`, `avi`, `3gp`, `amr`, `aiff`, `ac3`, `ts`… (ver [Formatos aceitos](#formatos-aceitos)) |
| `idioma` | texto | não | `WHISPER_LANGUAGE` do `.env` (`pt`) | Código do idioma: `pt`, `en`, `es`… Aceita também `pt-BR`/`pt_BR` (normalizado para `pt`). Envie vazio no `.env` para detecção automática. |
| `num_speakers` | inteiro | não | automático | Número **exato** de locutores. Quando conhecido, melhora bastante a separação. |
| `min_speakers` | inteiro | não | automático | Mínimo de locutores (ignorado se `num_speakers` for enviado). |
| `max_speakers` | inteiro | não | automático | Máximo de locutores (ignorado se `num_speakers` for enviado). |
| `formato` | texto | não | `json` | Formato da resposta: `json`, `txt` ou `srt`. |

#### Formatos aceitos

O formato é identificado pelo **conteúdo** do arquivo (o nome/extensão é só uma dica). São aceitos
os formatos comuns de áudio e vídeo — MP3, WAV, AIFF, CAF, FLAC, Ogg/Opus/Vorbis, AAC (ADTS),
AC-3, AMR, WMA/ASF, MP4/M4A/MOV/3GP, Matroska/WebM, AVI, FLV, MPEG-TS/MPEG-PS, RealMedia, entre
outros. **Não são aceitos** playlists e listas de arquivos (`.m3u8`/HLS, `ffconcat`, DASH) nem
imagens: retornam `400`. De vídeos, só a trilha de áudio é usada.

**Dicas de uso dos locutores**

- Ligação/atendimento entre duas pessoas → `num_speakers=2`
- Reunião com número incerto de participantes → `min_speakers=2` e `max_speakers=6`
- Não sabe nada → não envie nenhum dos três

---

## Formatos de resposta

### `formato=json` (padrão)

`Content-Type: application/json`

```json
{
  "duracao": 63.4,
  "tempo_processamento": 5.1,
  "idioma": "pt",
  "locutores": ["SPEAKER_00", "SPEAKER_01"],
  "falas": [
    { "speaker": "SPEAKER_00", "start": 0.52, "end": 4.10, "text": "Bom dia, tudo bem?" },
    { "speaker": "SPEAKER_01", "start": 4.60, "end": 6.00, "text": "Tudo ótimo, e você?" },
    { "speaker": "SPEAKER_00", "start": 6.30, "end": 9.85, "text": "Tudo certo. Vamos começar." }
  ]
}
```

| Campo | Tipo | Descrição |
|---|---|---|
| `duracao` | número | Duração do áudio, em segundos. |
| `tempo_processamento` | número | Tempo gasto na GPU (transcrição + diarização), em segundos. |
| `idioma` | texto | Idioma usado/detectado. |
| `locutores` | lista de texto | Locutores encontrados, em ordem alfabética. |
| `falas` | lista | Trechos contínuos de um mesmo locutor, em ordem cronológica. |
| `falas[].speaker` | texto | Rótulo do locutor (`SPEAKER_00`, `SPEAKER_01`, …). |
| `falas[].start` / `end` | número | Início e fim da fala, em segundos (2 casas decimais). |
| `falas[].text` | texto | Texto transcrito. |

> Os rótulos `SPEAKER_XX` são atribuídos por áudio: `SPEAKER_00` em um arquivo **não** é
> necessariamente a mesma pessoa que `SPEAKER_00` em outro.

### `formato=txt`

`Content-Type: text/plain`

```text
[00:00:00] SPEAKER_00: Bom dia, tudo bem?
[00:00:04] SPEAKER_01: Tudo ótimo, e você?
[00:00:06] SPEAKER_00: Tudo certo. Vamos começar.
```

### `formato=srt`

`Content-Type: application/x-subrip` — legenda pronta para players de vídeo.

```text
1
00:00:00,520 --> 00:00:04,100
[SPEAKER_00] Bom dia, tudo bem?

2
00:00:04,600 --> 00:00:06,000
[SPEAKER_01] Tudo ótimo, e você?
```

---

## Erros

Os erros seguem o padrão do FastAPI: corpo JSON com o campo `detail`.

| Status | Quando acontece | Exemplo de `detail` |
|---|---|---|
| `400 Bad Request` | Arquivo inválido, corrompido, sem trilha de áudio, em formato não aceito (ex.: playlist), mais longo que o limite (`MAX_DURACAO_MIN`, padrão 240 min), ou idioma não suportado. | `"Não foi possível decodificar o arquivo: formato não suportado, corrompido ou sem trilha de áudio."` / `"Áudio maior que o limite de 240 minutos."` / `"A decodificação do áudio demorou demais (arquivo inválido ou malformado)."` / `"Arquivo de áudio vazio ou sem trilha de áudio."` / `"'xx' is not a valid language code ..."` |
| `401 Unauthorized` | Token ausente, inválido ou revogado, ou header `Authorization` fora do formato `Bearer <token>`. | `"Token ausente ou inválido."` |
| `411 Length Required` | Requisição sem o header `Content-Length` (envio em *chunked*). Os clientes HTTP comuns enviam esse header automaticamente em uploads de arquivo. | `"Header Content-Length obrigatório."` |
| `413 Content Too Large` | Corpo da requisição maior que o limite do servidor (`MAX_UPLOAD_MB`, padrão 500 MB). | `"Arquivo maior que o limite de 500 MB."` |
| `422 Unprocessable Entity` | Campo obrigatório ausente (`arquivo`) ou com tipo/valor inválido (ex.: `formato=pdf`, `num_speakers=abc`). | lista de erros de validação |
| *(sem resposta: timeout ou conexão recusada)* | IP bloqueado por erros de token (1 h) ou não liberado no firewall do servidor — ver [Autenticação](#autenticação). | — |
| `500 Internal Server Error` | Falha interna inesperada (ex.: biblioteca CUDA ausente, ffmpeg não instalado no servidor). O `detail` traz um **código** que aparece no log do servidor junto com o erro completo (`journalctl -u transcricao \| grep <código>`). | `"Erro interno ao processar o áudio (código 3f9a1c2e). Informe esse código ao administrador."` |
| `503 Service Unavailable` | **Fila cheia** (já há `MAX_FILA` requisições em andamento, padrão 4; recusada antes do upload) ou **GPU sem memória** (a memória é liberada automaticamente; se persistir, o áudio pode ser longo demais para a GPU). Tente de novo após o tempo do header `Retry-After`. | `"Servidor ocupado: fila de processamento cheia. ..."` / `"GPU sem memória para processar este áudio. ..."` |

Exemplo de `422`:

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "arquivo"],
      "msg": "Field required"
    }
  ]
}
```

---

## Desempenho, filas e timeouts

- O processamento é **síncrono**: a resposta só volta quando a transcrição termina.
- **Uma requisição é processada por vez** na GPU; as demais aguardam na fila (evita estourar
  a memória de vídeo). A fila tem tamanho máximo (`MAX_FILA`, padrão 4 requisições contando a
  que está sendo processada): com ela cheia, a API responde `503` com `Retry-After: 60` antes de
  receber o arquivo.
- Referência aproximada numa RTX 3050 com `large-v3-turbo`: alguns segundos por minuto de áudio.
  Áudios longos (1 h+) podem levar vários minutos.
- **Configure o timeout do seu cliente** de acordo — recomendação: no mínimo **10 minutos**
  para áudios de até 1 hora. Muitos clientes HTTP usam 30–60 s por padrão e vão abortar antes.
- Se houver um proxy reverso (nginx etc.) na frente, aumente também `client_max_body_size`
  (para pelo menos o `MAX_UPLOAD_MB` da API) e `proxy_read_timeout`.

---

## Exemplos de clientes

### curl

```bash
TOKEN="seu_token_aqui"
# Todos os comandos usam --cacert ca.crt (certificado da API, fornecido pelo administrador)

# JSON (padrão), 2 locutores
curl --cacert ca.crt -H "Authorization: Bearer $TOKEN" -F "arquivo=@reuniao.mp3" -F "num_speakers=2" \
     https://<IP_DO_SERVIDOR>:8000/transcrever

# Texto legível salvo em arquivo
curl --cacert ca.crt -H "Authorization: Bearer $TOKEN" -F "arquivo=@reuniao.mp3" -F "formato=txt" \
     -o reuniao.txt https://<IP_DO_SERVIDOR>:8000/transcrever

# Legenda SRT, idioma inglês, entre 2 e 5 locutores
curl --cacert ca.crt -H "Authorization: Bearer $TOKEN" \
     -F "arquivo=@video.mp4" -F "idioma=en" -F "min_speakers=2" -F "max_speakers=5" \
     -F "formato=srt" -o video.srt https://<IP_DO_SERVIDOR>:8000/transcrever

# Healthcheck (não exige token)
curl --cacert ca.crt https://<IP_DO_SERVIDOR>:8000/health
```

No Windows (PowerShell) use `curl.exe` no lugar de `curl`.

### Python (requests)

```python
import os
import requests

URL = "https://<IP_DO_SERVIDOR>:8000/transcrever"
TOKEN = os.environ["TRANSCRICAO_TOKEN"]  # não deixe o token fixo no código

with open("reuniao.mp3", "rb") as f:
    resp = requests.post(
        URL,
        headers={"Authorization": f"Bearer {TOKEN}"},
        files={"arquivo": ("reuniao.mp3", f)},
        data={"num_speakers": 2, "idioma": "pt", "formato": "json"},
        timeout=600,  # segundos — áudios longos demoram
        verify="ca.crt",  # certificado da API (fornecido pelo administrador)
    )

if resp.status_code != 200:
    raise RuntimeError(f"Erro {resp.status_code}: {resp.text}")

resultado = resp.json()
print(f"Duração: {resultado['duracao']}s | Locutores: {resultado['locutores']}")
for fala in resultado["falas"]:
    print(f"[{fala['start']:7.2f}s] {fala['speaker']}: {fala['text']}")
```

Python assíncrono (httpx):

```python
import asyncio
import os
import httpx

TOKEN = os.environ["TRANSCRICAO_TOKEN"]

async def transcrever(caminho: str) -> dict:
    async with httpx.AsyncClient(timeout=600, verify="ca.crt") as client:
        with open(caminho, "rb") as f:
            resp = await client.post(
                "https://<IP_DO_SERVIDOR>:8000/transcrever",
                headers={"Authorization": f"Bearer {TOKEN}"},
                files={"arquivo": (caminho, f)},
                data={"num_speakers": "2"},
            )
        resp.raise_for_status()
        return resp.json()

print(asyncio.run(transcrever("reuniao.mp3")))
```

### JavaScript / Node.js

Node.js 18+ (fetch nativo). Inicie o processo com o certificado da API:
`NODE_EXTRA_CA_CERTS=/caminho/ca.crt node app.mjs`

```javascript
import { readFile } from "node:fs/promises";

const audio = await readFile("reuniao.mp3");
const form = new FormData();
form.append("arquivo", new Blob([audio]), "reuniao.mp3");
form.append("num_speakers", "2");
form.append("formato", "json");

const resp = await fetch("https://<IP_DO_SERVIDOR>:8000/transcrever", {
  method: "POST",
  headers: { Authorization: `Bearer ${process.env.TRANSCRICAO_TOKEN}` },
  body: form,
  signal: AbortSignal.timeout(600_000), // 10 min
});

if (!resp.ok) throw new Error(`Erro ${resp.status}: ${await resp.text()}`);

const resultado = await resp.json();
for (const f of resultado.falas) {
  console.log(`[${f.start.toFixed(2)}s] ${f.speaker}: ${f.text}`);
}
```

Navegador (upload a partir de um `<input type="file">`):

```javascript
const input = document.querySelector("#audio");
const form = new FormData();
form.append("arquivo", input.files[0]);
form.append("num_speakers", "2");

const resp = await fetch("https://<IP_DO_SERVIDOR>:8000/transcrever", {
  method: "POST",
  headers: { Authorization: `Bearer ${token}` },
  body: form,
});
const resultado = await resp.json();
```

> O navegador só aceita a conexão se o `ca.crt` estiver instalado no sistema/navegador.
> Chamadas direto do navegador a partir de outra origem exigem CORS habilitado na API
> (não vem ativado por padrão). Além disso, qualquer token usado no navegador fica visível para
> o usuário: prefira chamar a API pelo seu back-end.

### PHP

```php
<?php
$ch = curl_init("https://<IP_DO_SERVIDOR>:8000/transcrever");
curl_setopt_array($ch, [
    CURLOPT_POST           => true,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_TIMEOUT        => 600,
    CURLOPT_CAINFO         => "/caminho/ca.crt", // certificado da API
    CURLOPT_HTTPHEADER     => ["Authorization: Bearer " . getenv("TRANSCRICAO_TOKEN")],
    CURLOPT_POSTFIELDS     => [
        "arquivo"      => new CURLFile("reuniao.mp3"),
        "num_speakers" => 2,
        "formato"      => "json",
    ],
]);

$corpo  = curl_exec($ch);
$status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
curl_close($ch);

if ($status !== 200) {
    die("Erro $status: $corpo");
}

$resultado = json_decode($corpo, true);
foreach ($resultado["falas"] as $f) {
    printf("[%.2fs] %s: %s\n", $f["start"], $f["speaker"], $f["text"]);
}
```

---

## Boas práticas

1. **Informe `num_speakers` sempre que souber** — é o que mais melhora a diarização.
2. **Ajuste o timeout do cliente** (≥ 10 min) e trate `400`/`401`/`413`/`422`/`500`/`503` separadamente.
   Só `503` vale repetir automaticamente (respeitando o `Retry-After`); **nunca repita em `401`** —
   erros de token seguidos bloqueiam o seu IP por 1 hora.
3. **Verifique `GET /health`** antes de enviar lotes, especialmente logo após reiniciar o serviço.
4. **Envie arquivos em sequência** em processamentos em lote — a API já serializa o uso da GPU,
   então paralelizar no cliente não acelera e só aumenta o tempo de espera de cada requisição.
5. **Áudio de qualidade importa:** 16 kHz ou mais, pouco ruído de fundo e sem compressão
   excessiva. O áudio é convertido para mono antes do processamento.
6. **Dados sensíveis:** tudo roda localmente, nada é enviado para serviços externos; os arquivos
   enviados são apagados do servidor ao fim de cada requisição.
