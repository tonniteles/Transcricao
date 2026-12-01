# Transcricao

Transcrição + diarização (quem falou o quê) de arquivos de áudio, 100% local na GPU,
com API HTTP (FastAPI) e linha de comando.

- Transcrição: [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (`large-v3-turbo` por padrão)
- Diarização: [pyannote.audio](https://github.com/pyannote/pyannote-audio)

## Requisitos

- GPU NVIDIA com ≥ 4 GB de VRAM (alvo: RTX 3050) e driver NVIDIA recente (com suporte a CUDA 12.8+, exigido pelo PyTorch ≥ 2.7)
- **Python 3.11, 3.12 ou 3.13** (o 3.14 ainda não tem suporte completo de torch/pyannote)
- **ffmpeg** no PATH: `winget install Gyan.FFmpeg` (Windows) / `sudo apt install ffmpeg` (Linux)
- Linux: veja a seção da sua distro (Debian e Ubuntu têm passos diferentes para driver e Python)
- Conta no Hugging Face com os termos aceitos em
  [pyannote/speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1)
  e um [token de acesso](https://huggingface.co/settings/tokens)

## Instalação (Windows / PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# PyTorch com CUDA 12.6
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt

copy .env.example .env   # e preencha HF_TOKEN
```

## Instalação (Linux – Debian 12/13)

No Debian o firmware fica nos componentes `contrib`/`non-free` (desabilitados por padrão) e o
driver NVIDIA vem do repositório oficial da NVIDIA (o do Debian é antigo para o PyTorch atual).
O Python 3.13 que já vem no Debian 13 é usado direto (no Debian 12 é o 3.11, também suportado).

### 0. Preparação

```bash
# (opcional) corrige o aviso "sudo: unable to resolve host <nome>"
echo "127.0.1.1 $(hostname)" | sudo tee -a /etc/hosts

# A GPU precisa aparecer aqui. Em VM, é necessário PCI passthrough da placa.
lspci | grep -i nvidia
```

### 1. Habilitar os repositórios `contrib` e `non-free`

Verifique qual arquivo de repositórios seu sistema usa:

```bash
cat /etc/apt/sources.list.d/debian.sources
```

- **Se o arquivo existir** (padrão em instalações novas do Debian 13 – Trixie), edite-o:

  ```bash
  sudo nano /etc/apt/sources.list.d/debian.sources
  ```

  e garanta que **todas** as linhas `Components:` fiquem assim:

  ```text
  Components: main contrib non-free non-free-firmware
  ```

- **Se você usa o formato antigo** (`/etc/apt/sources.list`, comum no Debian 12 ou em upgrades):

  ```bash
  sudo nano /etc/apt/sources.list
  ```

  e adicione `contrib non-free non-free-firmware` ao final de cada linha `deb` do trixie
  (ou do bookworm, no Debian 12). Exemplo:

  ```text
  deb http://deb.debian.org/debian trixie main contrib non-free non-free-firmware
  ```

### 2. Instalar os cabeçalhos do kernel e o driver NVIDIA

O driver do repositório do Debian (`nvidia-driver`) é antigo demais para as versões
recentes do PyTorch (2.7.0 ou superior). Por isso o driver é instalado direto do
**repositório oficial da NVIDIA para Debian**.

```bash
# Atualize a lista de pacotes
sudo apt update

# Headers do kernel em uso (necessários para compilar o módulo da RTX 3050)
sudo apt install -y linux-headers-$(uname -r)

# Ative o repositório oficial da NVIDIA via extrepo
sudo apt install -y extrepo
sudo extrepo enable nvidia-cuda
sudo apt update

# Driver NVIDIA atualizado
sudo apt install -y cuda-drivers

sudo reboot
```

> **Já instalou o `nvidia-driver` do Debian antes?** Se o `apt install cuda-drivers` acusar
> conflito, remova os pacotes antigos e tente de novo:
>
> ```bash
> sudo apt purge '*nvidia*'
> sudo apt autoremove
> sudo apt install -y cuda-drivers
> sudo reboot
> ```

Após reiniciar, confira (a coluna `CUDA Version` deve mostrar 12.8 ou superior):

```bash
nvidia-smi
```

> Com **Secure Boot** ligado, aceite o cadastro da chave MOK na tela azul do boot
> (ou desligue o Secure Boot), senão o módulo `nvidia` não carrega.

### 3. ffmpeg, ambiente Python e dependências

O Debian 13 já vem com o **Python 3.13**, que é usado diretamente.

```bash
# ffmpeg e o módulo venv do Python do sistema
sudo apt install -y ffmpeg python3-venv python3-pip

python3 --version          # deve mostrar Python 3.13.x
python3 -m venv .venv
source .venv/bin/activate

# PyTorch com CUDA 12.6
pip install --upgrade pip
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt

cp .env.example .env     # e preencha HF_TOKEN
```

> **`No space left on device` no `pip install`?** O `/tmp` (tmpfs, em memória) encheu com os
> pacotes grandes do PyTorch/CUDA. Veja [pip: `/tmp` cheio](#pip-no-space-left-on-device-tmp-tmpfs-cheio).

## Instalação (Linux – Ubuntu / Debian)

```bash
# Driver NVIDIA — pule se `nvidia-smi` já mostrar a GPU
#   Ubuntu: sudo ubuntu-drivers install
#   Debian: siga o passo 2 da seção "Instalação (Linux – Debian 12/13)" (repositório da NVIDIA)
sudo reboot

# Python 3.13, venv e ffmpeg
sudo apt update
sudo apt install -y python3.13 python3.13-venv ffmpeg
# Se o python3.13 não estiver no repositório (ex.: Ubuntu 22.04/24.04):
#   sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt update
#   sudo apt install -y python3.13 python3.13-venv

python3.13 -m venv .venv
source .venv/bin/activate

# PyTorch com CUDA 12.6
pip install --upgrade pip
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126

# Dependências do projeto usando uma pasta temporária em disco
# (evita "No space left on device" quando o /tmp é tmpfs pequeno)
mkdir -p ~/pip_tmp ~/pip_cache
TMPDIR=~/pip_tmp pip install --cache-dir=~/pip_cache -r requirements.txt
rm -rf ~/pip_tmp ~/pip_cache

cp .env.example .env     # e preencha HF_TOKEN
```

> Em outras distros (Fedora, Arch…) instale o driver NVIDIA, `python3.13` e `ffmpeg` pelo
> gerenciador de pacotes; os passos de venv/pip são os mesmos.

Confira a GPU (qualquer sistema):

```bash
nvidia-smi
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

Se algo der errado, veja [Problemas comuns](#problemas-comuns).

## Uso

### Linha de comando

Ative o ambiente antes (`.\.venv\Scripts\Activate.ps1` no Windows, `source .venv/bin/activate` no Linux).

```bash
python transcrever.py reuniao.mp3                       # gera saidas/reuniao.txt
python transcrever.py reuniao.mp3 --formato todos       # txt, json e srt
python transcrever.py reuniao.mp3 --speakers 2          # número de locutores conhecido
```

### API

```bash
uvicorn app.api:app --host 127.0.0.1 --port 8000
```

Documentação interativa: http://127.0.0.1:8000/docs (botão **Authorize** para informar o token) —
só com `DOCS_HABILITADOS=true` no `.env` (desligada por padrão, por segurança).

A API só sobe com o arquivo de tokens criado — veja [Clientes e tokens](#clientes-e-tokens).

📘 **Guia completo de consumo da API** (endpoints, parâmetros, respostas, erros e exemplos em
curl, Python, JavaScript e PHP): [docs/API.md](docs/API.md)

Windows (PowerShell):

```powershell
$TOKEN = "seu_token_aqui"
curl.exe -H "Authorization: Bearer $TOKEN" -F "arquivo=@reuniao.mp3" -F "num_speakers=2" http://127.0.0.1:8000/transcrever
curl.exe -H "Authorization: Bearer $TOKEN" -F "arquivo=@reuniao.mp3" -F "formato=txt" http://127.0.0.1:8000/transcrever
```

Linux:

```bash
TOKEN="seu_token_aqui"
curl -H "Authorization: Bearer $TOKEN" -F "arquivo=@reuniao.mp3" -F "num_speakers=2" http://127.0.0.1:8000/transcrever
curl -H "Authorization: Bearer $TOKEN" -F "arquivo=@reuniao.mp3" -F "formato=txt" http://127.0.0.1:8000/transcrever
```

Campos do formulário (`POST /transcrever`):

| campo | descrição |
|---|---|
| `arquivo` | áudio (mp3, wav, m4a, ogg, mp4…) — obrigatório |
| `idioma` | `pt`, `en`… (padrão do `.env`) |
| `num_speakers` | número exato de locutores |
| `min_speakers` / `max_speakers` | faixa de locutores |
| `formato` | `json` (padrão), `txt` ou `srt` |

Exemplo de resposta JSON:

```json
{
  "duracao": 63.4,
  "tempo_processamento": 5.1,
  "idioma": "pt",
  "locutores": ["SPEAKER_00", "SPEAKER_01"],
  "falas": [
    {"speaker": "SPEAKER_00", "start": 0.52, "end": 4.1, "text": "Bom dia, tudo bem?"},
    {"speaker": "SPEAKER_01", "start": 4.6, "end": 6.0, "text": "Tudo ótimo."}
  ]
}
```

### Clientes e tokens

Só quem tem um token cadastrado em `tokens.json` (raiz do projeto) pode usar `POST /transcrever`.
O arquivo é uma lista com o nome do cliente e o token dele:

```json
[
  { "cliente": "sistema-atendimento", "token": "..." },
  { "cliente": "equipe-juridico", "token": "..." }
]
```

Para cadastrar um cliente, gere o token com o comando abaixo (cria o `tokens.json` se não
existir, com permissão `600`) e entregue o token ao cliente por um canal seguro:

```bash
python -m app.auth novo sistema-atendimento
```

- **Revogar:** apague o item do cliente no `tokens.json`.
- Adicionar ou remover clientes **não exige reiniciar** a API: o arquivo é relido quando muda.
  Se ele for salvo com erro (JSON inválido), a API mantém a lista anterior e registra o erro no log.
- Sem `tokens.json` (ou com ele vazio/inválido) a API **não sobe** — o erro aparece no log.
- O `tokens.json` está no `.gitignore`; o modelo versionado é o `tokens.example.json`.
- Cada transcrição é registrada no log com o nome do cliente (`journalctl -u transcricao`).
- O serviço roda como o usuário `gigalink`: crie o arquivo com esse usuário (ou ajuste o dono
  com `sudo chown gigalink: /opt/transcricao/tokens.json`).

## Rodar como serviço (Linux / systemd)

O arquivo [`deploy/transcricao.service`](deploy/transcricao.service) sobe a API automaticamente no
boot e a reinicia em caso de falha. Ele assume o projeto em `/opt/transcricao` e o usuário
`gigalink` — ajuste `User`, `Group`, `WorkingDirectory` e `ExecStart` se for diferente.

```bash
# Certificados HTTPS (uma vez; veja a seção abaixo) — rode como o usuário do serviço
/opt/transcricao/deploy/gerar_certificados.sh

sudo cp /opt/transcricao/deploy/transcricao.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now transcricao
```

Comandos úteis:

```bash
systemctl status transcricao          # estado do serviço
journalctl -u transcricao -f          # logs em tempo real
sudo systemctl restart transcricao    # reiniciar (ex.: após git pull ou mudar o .env)
sudo systemctl stop transcricao       # parar
curl --cacert /opt/transcricao/certs/ca.crt https://127.0.0.1:8000/health   # "modelos_carregados": true
```

> Pare o `uvicorn` que estiver rodando no terminal antes de iniciar o serviço (mesma porta 8000).
> O serviço escuta em `0.0.0.0` (acessível pela rede em `https://<IP_DO_SERVIDOR>:8000`).
> Libere a porta 8000 no firewall se houver um (ex.: `sudo ufw allow 8000/tcp`). A API exige
> token ([Clientes e tokens](#clientes-e-tokens)) e só aceita HTTPS ([Certificados HTTPS](#certificados-https)).
> Para restringir ao acesso local, troque `--host 0.0.0.0` por `--host 127.0.0.1` no `ExecStart`.

### Certificados HTTPS

O serviço serve HTTPS direto pelo uvicorn, com uma **CA própria** e um certificado do servidor
assinado por ela, ambos válidos por **30 anos**. O script cria tudo em `/opt/transcricao/certs`
(fora do git):

```bash
cd /opt/transcricao
deploy/gerar_certificados.sh                         # localhost, hostname e IPs da máquina
deploy/gerar_certificados.sh 200.10.20.30 api.empresa.com.br   # + IPs/nomes extras (NAT, DNS)
DIAS=36500 deploy/gerar_certificados.sh              # outra validade (100 anos)
```

| arquivo | uso | quem recebe |
|---|---|---|
| `ca.crt` | certificado da CA | **os clientes** — é o único que se distribui |
| `ca.key` | chave da CA (assina os certificados) | ninguém; guarde também uma cópia offline |
| `servidor.crt` / `servidor.key` | certificado e chave usados pelo uvicorn | ninguém |

- Rode como o usuário do serviço (`gigalink`), para ele conseguir ler as chaves (permissão `600`).
- **IP ou nome novo?** Rode o script de novo com o extra e reinicie o serviço. Os extras anteriores
  são mantidos (`certs/extras.txt`) e a CA é reaproveitada — os clientes **não** precisam de um
  `ca.crt` novo. Apagar a pasta `certs/` cria uma CA nova, e aí todos os clientes precisam do novo `ca.crt`.
- Clientes acessam por `https://` e configuram o `ca.crt` — veja
  [Certificado HTTPS no guia da API](docs/API.md#certificado-https).
- O serviço aceita TLS 1.2 e 1.3, e no 1.2 só cifras modernas (ECDHE com AES-GCM ou ChaCha20).
- Veja quando cada certificado vence: `openssl x509 -in certs/servidor.crt -noout -enddate`.
- Em uso pelo terminal (`uvicorn` manual, sem o serviço) a API continua em HTTP; para HTTPS
  acrescente `--ssl-keyfile certs/servidor.key --ssl-certfile certs/servidor.crt`.

### Segurança com IP público

Checklist para expor a API na internet. As defesas da própria API (token, limites de upload,
duração e fila, HTTPS) já vêm ativas; os itens abaixo são do servidor.

#### Firewall (ufw)

Se os clientes têm IP fixo, libere a porta **só para eles** — é a proteção mais forte:

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow OpenSSH                       # não perca o acesso SSH ao ativar o firewall!
sudo ufw allow from 203.0.113.10 to any port 8000 proto tcp   # cliente A
sudo ufw allow from 198.51.100.0/24 to any port 8000 proto tcp # rede do cliente B
sudo ufw enable
sudo ufw status numbered
```

Se os clientes podem vir de qualquer lugar, libere a porta para todos e limite novas conexões
por IP (o `limit` bloqueia temporariamente quem abrir 6+ conexões em 30 s):

```bash
sudo ufw limit 8000/tcp
```

Para revogar uma regra: `sudo ufw status numbered` e `sudo ufw delete <número>`.

> O SSH também fica exposto: prefira login por chave (`PasswordAuthentication no` em
> `/etc/ssh/sshd_config`) e, se possível, restrinja-o aos IPs da administração
> (`sudo ufw allow from <IP_ADMIN> to any port 22 proto tcp` no lugar de `ufw allow OpenSSH`).

#### Bloqueio automático de quem erra o token (fail2ban)

Toda requisição recusada é registrada no log com o IP de origem
(`acesso_negado motivo=token ip=...`, `recusado motivo=tamanho|fila_cheia ...`), e as transcrições
com IP, cliente e arquivo. O fail2ban usa essas linhas para bloquear por 1 h o IP que errar o
token 10 vezes em 10 minutos:

```bash
sudo apt install -y fail2ban
sudo cp /opt/transcricao/deploy/fail2ban/transcricao-filter.conf /etc/fail2ban/filter.d/transcricao.conf
sudo cp /opt/transcricao/deploy/fail2ban/transcricao-jail.conf   /etc/fail2ban/jail.d/transcricao.conf
sudo systemctl restart fail2ban

sudo fail2ban-client status transcricao              # IPs bloqueados
sudo fail2ban-client set transcricao unbanip <IP>    # desbloquear
journalctl -u transcricao | grep acesso_negado       # tentativas registradas
```

Ajuste `maxretry`, `findtime`, `bantime` e `ignoreip` (seus IPs, que nunca devem ser bloqueados)
em `/etc/fail2ban/jail.d/transcricao.conf`.

#### Isolamento do serviço (systemd)

O `transcricao.service` roda com isolamento do systemd (`NoNewPrivileges`, `ProtectSystem`,
`PrivateTmp`, sem capabilities etc.), limitando o que um invasor conseguiria fazer caso o ffmpeg ou
alguma biblioteca seja explorado. Confira a nota de exposição com
`systemd-analyze security transcricao` (deve ficar em torno de 3.4 – OK).

Se após atualizar o serviço não subir ou a GPU não for encontrada (`journalctl -u transcricao -b`),
comente as linhas da seção `Isolamento` do `/etc/systemd/system/transcricao.service`, uma por vez,
rodando `sudo systemctl daemon-reload && sudo systemctl restart transcricao` a cada tentativa, para
achar a que conflita.

#### Arquivos sensíveis e atualizações

```bash
chmod 600 /opt/transcricao/.env /opt/transcricao/tokens.json   # HF_TOKEN e tokens dos clientes
```

- O ffmpeg roda restrito: só lê o arquivo enviado (`-protocol_whitelist file`) e só em formatos
  de áudio/vídeo (`-format_whitelist`); playlists (`m3u8`, `ffconcat`) que tentariam ler outros
  arquivos do servidor são recusadas com `400`.
- Mantenha o sistema e o **ffmpeg** atualizados (`sudo apt update && sudo apt upgrade`): ele
  processa arquivos enviados pelos clientes.
- Verifique vulnerabilidades conhecidas nas dependências Python de tempos em tempos:
  `.venv/bin/python -m pip install pip-audit && .venv/bin/python -m pip_audit`.

### Migrando de `trascricao` para `transcricao`

Versões anteriores usavam o nome `trascricao` (serviço e pasta `/opt/trascricao`). Para migrar
um servidor já instalado:

```bash
# 1. Para e remove o serviço antigo
sudo systemctl disable --now trascricao
sudo rm /etc/systemd/system/trascricao.service

# 2. Renomeia a pasta e atualiza o código
sudo mv /opt/trascricao /opt/transcricao
cd /opt/transcricao
git pull

# 3. Recria o tokens.json se ainda não existir (necessário desde a autenticação por token)
.venv/bin/python -m app.auth novo <nome-do-cliente>

# 4. Gera os certificados HTTPS (necessário desde o suporte a HTTPS)
deploy/gerar_certificados.sh

# 5. Instala e sobe o serviço novo
sudo cp /opt/transcricao/deploy/transcricao.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now transcricao
curl --cacert certs/ca.crt https://127.0.0.1:8000/health
```

Depois, entregue o `certs/ca.crt` aos clientes e avise que a URL passou a ser `https://`.

> Os executáveis do venv (`.venv/bin/pip`, `.venv/bin/uvicorn`…) guardam o caminho antigo e
> deixam de funcionar após mover a pasta. O serviço não é afetado (usa `.venv/bin/python -m uvicorn`);
> para instalar pacotes use `.venv/bin/python -m pip`, ou recrie o venv seguindo a instalação.
> Se `TOKENS_FILE` estiver definido no `.env` com o caminho antigo, atualize-o.

## Configuração (`.env`)

| variável | padrão | observação |
|---|---|---|
| `MODEL_NAME` | `large-v3-turbo` | `small`, `medium`, `large-v3`… |
| `COMPUTE_TYPE` | `float16` | `int8_float16` economiza VRAM |
| `WHISPER_LANGUAGE` | `pt` | vazio = detecção automática (não use `LANGUAGE`: no Linux é a variável de locale) |
| `DIARIZATION_MODEL` | `pyannote/speaker-diarization-community-1` | ou `pyannote/speaker-diarization-3.1` |
| `MAX_UPLOAD_MB` | `500` | tamanho máximo do upload na API (acima disso: `413`) |
| `DOCS_HABILITADOS` | `false` | Swagger em `/docs` e `/openapi.json`; mantenha `false` com a API na internet |
| `MAX_FILA` | `4` | requisições simultâneas (1 processando + as que aguardam a GPU); acima disso: `503` antes do upload |
| `MAX_DURACAO_MIN` | `240` | duração máxima do áudio, em minutos (acima disso: `400`); protege a RAM contra arquivos pequenos muito comprimidos |
| `TOKENS_FILE` | `tokens.json` na raiz do projeto | caminho do arquivo de clientes autorizados (use caminho absoluto) |

### VRAM da RTX 3050

| versão da placa | sugestão |
|---|---|
| 8 GB (desktop) | padrão: `large-v3-turbo` + `float16` |
| 6 GB (desktop) / 4 GB (notebook) | `large-v3-turbo` + `COMPUTE_TYPE=int8_float16` |
| deu `CUDA out of memory` | `COMPUTE_TYPE=int8_float16` e `BEAM_SIZE=1`, ou `MODEL_NAME=medium`/`small` |

## Problemas comuns

### `GatedRepoError: 403 ... you are not in the authorized list`

O token foi lido, mas a conta dona dele ainda não tem acesso ao modelo de diarização.

1. Logado na **mesma conta** que gerou o `HF_TOKEN`, abra
   https://huggingface.co/pyannote/speaker-diarization-community-1 e aceite os termos.
2. Em https://huggingface.co/settings/tokens use um token do tipo **Read**. Se for
   **Fine-grained**, marque *"Read access to contents of all public gated repos you can access"*.
3. Teste o acesso (deve retornar `HTTP/2 200` ou `302`):

   ```bash
   source .env
   curl -sI -H "Authorization: Bearer $HF_TOKEN" \
     https://huggingface.co/pyannote/speaker-diarization-community-1/resolve/main/config.yaml | head -1
   ```

### `The NVIDIA driver on your system is too old` / `torch.cuda.is_available()` = `False`

O driver é mais antigo que o CUDA exigido pelo PyTorch instalado. No Debian, instale o driver
pelo repositório oficial da NVIDIA (passo 2 da [instalação no Debian](#instalação-linux--debian-1213)):
`sudo extrepo enable nvidia-cuda && sudo apt update && sudo apt install -y cuda-drivers`, e reinicie.

### `'en_US:en' is not a valid language code`

No Linux, `LANGUAGE` é uma variável de locale do sistema e tem prioridade sobre o `.env`.
O idioma agora é configurado em `WHISPER_LANGUAGE`: troque no seu `.env` a linha
`LANGUAGE=pt` por `WHISPER_LANGUAGE=pt` e reinicie o `uvicorn`. Também dá para enviar o
idioma por requisição: `-F "idioma=pt"`.

### pip: `No space left on device` (`/tmp` tmpfs cheio)

Os pacotes do PyTorch/CUDA têm vários GB e o pip os descompacta no `/tmp`, que em muitos
sistemas é um tmpfs (em memória) pequeno. Use uma pasta temporária provisória no disco:

```bash
mkdir -p ~/pip_tmp ~/pip_cache
TMPDIR=~/pip_tmp pip install --cache-dir=~/pip_cache -r requirements.txt
rm -rf ~/pip_tmp ~/pip_cache
```

O mesmo vale para a instalação do PyTorch: troque `-r requirements.txt` por
`torch torchaudio --index-url https://download.pytorch.org/whl/cu126`.

### `HF_TOKEN não definido no .env`

Copie `.env.example` para `.env` na pasta do projeto e preencha `HF_TOKEN=hf_...`.
O `.env` é lido da pasta do projeto (ao lado de `transcrever.py`), de qualquer diretório em que você rode o `uvicorn` / `transcrever.py`.

### `sudo: unable to resolve host <nome>`

O nome da máquina não está no `/etc/hosts` (inofensivo). Corrija com:

```bash
echo "127.0.1.1 $(hostname)" | sudo tee -a /etc/hosts
```

### `Library libcublas.so.12 is not found` / `libcudnn` não encontrada (Linux)

O faster-whisper usa cuBLAS/cuDNN do **CUDA 12**. Elas vêm no `requirements.txt` e o projeto
as carrega sozinho (`app/cuda_libs.py`). Se o erro aparecer, instale-as e reinicie o `uvicorn`:

```bash
pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"
```

Se ainda assim falhar, exporte o caminho manualmente antes de subir o servidor:

```bash
export LD_LIBRARY_PATH=$(python -c "import os, nvidia.cublas.lib, nvidia.cudnn.lib; print(os.path.dirname(nvidia.cublas.lib.__file__) + ':' + os.path.dirname(nvidia.cudnn.lib.__file__))")
```

### `CUDA out of memory`

Veja [VRAM da RTX 3050](#vram-da-rtx-3050).
