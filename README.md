![youtube-api-scheduler](assets/banner.png)

# youtube-api-scheduler

[![testes](https://img.shields.io/github/actions/workflow/status/nadiaguedess/youtube-api-scheduler/tests.yml?branch=main&label=testes&color=2ea44f)](https://github.com/nadiaguedess/youtube-api-scheduler/actions/workflows/tests.yml) ![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-2ea44f) ![YouTube Data API v3](https://img.shields.io/badge/YouTube%20Data%20API-v3-5b5bd6) ![Zero tokens](https://img.shields.io/badge/zero%20tokens%20de%20IA-determin%C3%ADstico-0f766e) ![License: MIT](https://img.shields.io/badge/License-MIT-yellow)

Script em Python que sobe **vídeo, capa e legenda `.srt`** pela **API oficial do YouTube (Data API v3)** e **agenda a publicação** nos próximos horários livres.

Sem navegador, sem copiar e colar no Studio e **sem gastar token de IA**: é um script determinístico. Se você usa um agente, ele só entra quando algo foge do padrão (um aviso de formato, uma capa pendente, um horário fora dos slots).

**Para quem é:** quem publica vídeo curto (Shorts) toda semana e quer deixar o envio rotineiro no automático, mantendo a revisão humana antes de ir ao ar.

**No primeiro dia dá para:** configurar as credenciais, rodar `python publicar.py --simular --lote meu-lote --agendar auto` e ver a tabela de conferência (título, horário agendado, capa, legenda e cota estimada) sem enviar nada. Depois, tirar o `--simular`, conferir o canal e digitar `CONFIRMO`.

---

## O que faz

- **Envia o vídeo** (`videos.insert`, upload resumível com repetição automática em falhas temporárias).
- **Aplica a capa** (`thumbnails.set`), com plano B quando o canal ainda não está verificado por telefone.
- **Envia a legenda** `.srt` (`captions.insert`).
- **Agenda** (`status.publishAt`) no próximo horário livre dos seus `slots` (ex.: ter/qui/dom às 19h), sem repetir horário e sem colidir com o que já foi agendado.
- **Tudo sobe PRIVADO**, com ou sem data. Não existe opção para publicar como público na hora: quem decide ir ao ar é o agendamento que você revisou.
- **Modo simulação** (`--simular` ou `--dry-run`): faz todas as validações sem credenciais, sem rede e sem gravar nada.
- **Validações antes de enviar:** título (até 100 caracteres), descrição (até 5000 bytes), tags (500 caracteres), capa (PNG/JPG, tamanho e proporção 9:16), duração e formato do MP4 (aviso para vídeo horizontal ou acima do limite de Short) e `.srt` válido.
- **Registro local** (`publicacoes.log` na pasta do lote e `agenda.json`) só com datas, ids e status. Nunca token, segredo nem cabeçalho HTTP.
- **Segurança por padrão:** o refresh token fica no cofre do sistema (`keyring`), o `client_secret.json` fica fora do repositório e nada sensível é impresso.

---

## Como funciona

```
lotes/<lote>/<episodio>/   video.mp4, titulo.txt, descricao.txt, tags.txt, capa.png, legenda.srt
        │
        ▼
 publicar.py  ──  valida tudo  ──  tabela de conferência  ──  você digita CONFIRMO
        │
        ▼
 YouTube Data API v3:  videos.insert (privado + publishAt)  →  thumbnails.set  →  captions.insert
        │
        ▼
 publicacoes.log + agenda.json  (as próximas execuções já enxergam os horários ocupados)
```

O YouTube é quem publica no horário (`publishAt`): o seu computador **não precisa estar ligado** na hora de ir ao ar. Só precisa estar ligado na hora do envio.

---

## Quickstart em 3 minutos

Pré-requisitos: Python **3.11 ou mais novo** e uma conta Google com um canal do YouTube.

```bash
# 1. instalar
git clone https://github.com/nadiaguedess/youtube-api-scheduler.git
cd youtube-api-scheduler
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. configurar (veja "Credenciais" abaixo para baixar o client_secret.json)
cp .env.example .env                  # Windows: copy .env.example .env
cp config.exemplo.toml config.toml    # Windows: copy config.exemplo.toml config.toml

# 3. autorizar uma vez e simular um lote
python publicar.py --autorizar
python publicar.py --simular --lote 2026-12-01 --agendar auto
```

Sem credenciais ainda? Dá para rodar só o passo `--simular`: ele não usa rede nem login. Copie `exemplos/lote-exemplo` para `lotes/`, coloque um `video.mp4` dentro de `ep1-exemplo` e rode `python publicar.py --simular --lote lote-exemplo`.

### Exemplo real de saída do `--simular`

Lote com dois episódios, rodado numa terça-feira às 9h (fuso `America/Sao_Paulo`, slots ter/qui/dom às 19h). Repare que o slot de terça às 19h foi pulado de propósito, pela margem de 24 h do `--agendar auto`:

```text
========================================================================
CONFERÊNCIA ANTES DO ENVIO  |  canal: (canal a conferir) (será conferido no envio real)
========================================================================
[1] episódio: ep1-edicao   (video.mp4)
    título (40 car.): 3 erros de edição que travam o seu Short
    descrição: 55 bytes; #Shorts: sim
    descrição (200 primeiros car.): 'Dica rápida de vídeo curto.\n\nSiga para mais.\n\n#Shorts'
    tags: 3 tags, 12/500 car.
    vídeo: 30.0 s, 1080x1920
    horário: quinta 03/12/2026 19:00  |  UTC: 2026-12-03T22:00:00Z
    capa: depende do canal (auto)
    legenda: vai (legenda.srt, idioma pt-BR)
[2] episódio: ep2-gancho   (video.mp4)
    título (33 car.): O gancho dos 3 primeiros segundos
    descrição: 55 bytes; #Shorts: sim
    descrição (200 primeiros car.): 'Dica rápida de vídeo curto.\n\nSiga para mais.\n\n#Shorts'
    tags: 3 tags, 12/500 car.
    vídeo: 30.0 s, 1080x1920
    horário: domingo 06/12/2026 19:00  |  UTC: 2026-12-06T22:00:00Z
    capa: depende do canal (auto)
    legenda: vai (legenda.srt, idioma pt-BR)
========================================================================
Conferência do canal (channels.list mine=true): será feita no envio real.
Conferência da categoria 27 (videoCategories.list BR): será feita no envio real.
Cota estimada: 2 upload(s) do balde 'Video Uploads' (100 por dia) + ≈100 unidades de capa (thumbnails.set ≈50 cada, 2 possível(is)) + ≈800 unidades de legenda (captions.insert ≈400 cada, 2 arquivo(s)) + ≈2 unidades de consultas (channels.list e videoCategories.list, ≈1 cada) + ≈1 unidade por consulta de processamento (videos.list a cada 15 s, até 40 por capa). Total do balde geral: 10.000 unidades/dia.
SIMULAÇÃO: nada foi enviado.
```

Cada episódio ganhou um horário diferente, em ordem. Na hora de enviar de verdade o script confere o canal e pede `CONFIRMO`.

---

## Credenciais da YouTube Data API v3 (passo a passo)

1. Acesse o [Google Cloud Console](https://console.cloud.google.com/) e crie um projeto (ex.: `youtube-scheduler`).
2. Em **APIs e serviços → Biblioteca**, procure **YouTube Data API v3** e clique em **Ativar**.
3. Em **APIs e serviços → Tela de permissão OAuth** (ou *Google Auth Platform*), configure o app:
   - Tipo de usuário: **Externo**.
   - Preencha nome do app e e-mail de suporte.
   - Em **Usuários de teste**, adicione o e-mail da conta dona do canal.
4. Em **Credenciais → Criar credenciais → ID do cliente OAuth**, escolha **App para computador** (*Desktop app*) e crie.
5. Clique em **Fazer download do JSON**. Esse é o `client_secret.json`.
6. Guarde o arquivo **fora do repositório e fora de pastas sincronizadas na nuvem**, por exemplo em `~/.youtube-api-scheduler/client_secret.json`.
7. Copie `.env.example` para `.env` e aponte o caminho:

   ```bash
   cp .env.example .env     # Windows: copy .env.example .env
   ```

   ```dotenv
   YT_SCHEDULER_CLIENT_SECRET=~/.youtube-api-scheduler/client_secret.json
   YT_SCHEDULER_LOTES=./lotes
   ```

8. Copie a configuração de exemplo e ajuste (idioma, categoria, slots, fuso):

   ```bash
   cp config.exemplo.toml config.toml   # Windows: copy config.exemplo.toml config.toml
   ```

9. Autorize **uma vez**, no navegador do seu computador:

   ```bash
   python publicar.py --autorizar
   ```

   - Na tela do Google, escolha o canal que vai receber os vídeos (se for um canal de marca, escolha a marca).
   - O script mostra nome, id e status do canal. Digite `CONFIRMO` para gravar o id em `config.toml` (`canal_esperado_id`). Sem `CONFIRMO`, a autorização é apagada do cofre.
   - O **refresh token** fica só no cofre do sistema (Gerenciador de Credenciais do Windows, Keychain no macOS ou Secret Service no Linux).
   - Escopos pedidos: `youtube.upload` (enviar vídeo e capa) e `youtube.force-ssl` (enviar legenda e consultar o canal).

> **Atenção ao modo Teste:** enquanto o app do Google Cloud estiver como *Em teste*, o refresh token vence em 7 dias e é preciso rodar `--autorizar` de novo. Publicar o app (*Em produção*) elimina esse vencimento; como é um app só seu, o Google mostrará um aviso de "app não verificado" que você pode aceitar.

Para apagar a autorização deste computador: `python publicar.py --revogar-local`.

---

## Configuração

### Variáveis de ambiente (`.env`)

| Variável | Para que serve | Padrão |
|---|---|---|
| `YT_SCHEDULER_CLIENT_SECRET` | caminho do `client_secret.json` | `~/.youtube-api-scheduler/client_secret.json` |
| `YT_SCHEDULER_LOTES` | pasta que contém os lotes | `./lotes` |
| `YT_SCHEDULER_CONFIG` | caminho de outro `config.toml` | `./config.toml` |
| `YT_SCHEDULER_KEYRING_SERVICE` | nome do item no cofre (útil para mais de um canal) | `youtube-api-scheduler` |

### `config.toml`

Veja todos os campos comentados em [`config.exemplo.toml`](config.exemplo.toml). Os principais:

| Chave | O que faz |
|---|---|
| `slots` | horários do agendamento automático, ex.: `["ter 19:00", "qui 19:00", "dom 19:00"]` |
| `fuso` | fuso IANA dos horários (ex.: `America/Sao_Paulo`, `UTC`) |
| `margem_auto_horas` | no `--agendar auto`, só usa slots a partir de *agora + estas horas* (padrão 24), para dar tempo de revisar no Studio |
| `margem_min` | margem mínima para um horário explícito (padrão 15 min) |
| `capa_modo` | `auto` (só tenta se o canal permitir), `sempre` ou `nunca` |
| `legenda_modo` | `auto` (envia o `.srt` se existir) ou `nunca` |
| `idioma` | idioma do vídeo e da legenda (ex.: `pt-BR`) |
| `padrao_video` | padrão do arquivo de vídeo na pasta do episódio (padrão `*.mp4`) |
| `site_obrigatorio` | se preenchido, a descrição precisa conter esse texto (vazio = desligado) |

---

## Estrutura de pastas dos vídeos

```
lotes/
  2026-12-01/                  <- lote (vai em --lote)
    ep1-exemplo/               <- um episódio por pasta
      video.mp4                <- exatamente 1 arquivo que case com padrao_video
      titulo.txt               <- obrigatório
      descricao.txt            <- obrigatório
      tags.txt                 <- obrigatório (vírgula ou uma por linha)
      capa.png | capa.jpg      <- opcional
      legenda.srt              <- opcional
```

Há um exemplo dos arquivos de texto em [`exemplos/lote-exemplo`](exemplos/lote-exemplo).

---

## Uso

| O que | Comando |
|---|---|
| Simular um lote (nada é enviado) | `python publicar.py --simular --lote 2026-12-01 --agendar auto` |
| Mesmo que acima (alias) | `python publicar.py --dry-run --lote 2026-12-01 --agendar auto` |
| Agendar o lote inteiro nos próximos slots livres | `python publicar.py --lote 2026-12-01 --agendar auto` |
| Agendar um episódio num horário | `python publicar.py --lote 2026-12-01 --episodio ep1-exemplo --agendar 2026-12-10T19:00` |
| Subir privado, sem data | `python publicar.py --lote 2026-12-01 --episodio ep1-exemplo` |
| Sem capa / sem legenda | acrescente `--sem-capa` / `--sem-legenda` |
| Aplicar só a capa depois | `python publicar.py --so-capa --lote 2026-12-01 --episodio ep1-exemplo` |
| Enviar só a legenda depois | `python publicar.py --so-legenda --lote 2026-12-01 --episodio ep1-exemplo` |
| Informar horários já usados por fora | `--ocupados 2026-12-08T19:00,2026-12-10T19:00` |
| Reenviar um episódio já enviado | acrescente `--reenviar` (pede `CONFIRMO`) |

Antes de enviar, o script mostra uma tabela de conferência (canal, título, horário local e UTC, capa, legenda e avisos) e só envia se você digitar exatamente `CONFIRMO`.

### Como o `--agendar auto` escolhe o horário

- Um vídeo por slot livre, em ordem, sem repetir horário dentro do lote.
- Só usa slots a partir de *agora + `margem_auto_horas`*. Com 24 h, numa terça às 16h o primeiro slot livre é a quinta, não "hoje às 19h".
- Pula horários já registrados nos `publicacoes.log` dos lotes e no `agenda.json`.
- **Vídeos agendados por fora do script (direto no Studio, por exemplo) não são vistos.** Informe-os com `--ocupados`.
- No `--simular --episodio X --agendar auto`, os outros episódios do lote não ficam reservados. Para ver a distribuição do lote inteiro, simule sem `--episodio`.

### Rotina semanal sugerida

1. Gere os vídeos da semana em `lotes/<lote>/<episodio>/`.
2. `python publicar.py --simular --lote <lote> --agendar auto` e confira a tabela e os avisos.
3. Rode sem `--simular`, confira o canal e digite `CONFIRMO`.
4. Revise cada vídeo no YouTube Studio antes do horário. Eles ficam **privados** até a hora agendada.

---

## Agendamento recorrente (opcional)

O `--agendar auto` já deixa o **YouTube** publicando no horário certo. Se você também quer que o **envio** rode sozinho toda semana, use `--auto-confirmar`: ele dispensa o `CONFIRMO` final, mas **cancela o envio** (em vez de seguir) se houver aviso de formato, reenvio ou canal não confirmado. Exige `canal_esperado_id` preenchido (rode `--autorizar` uma vez).

> O `--auto-confirmar` retira a conferência humana. Use só depois de rodar o `--simular` algumas vezes e confiar no seu padrão de arquivos.

**Linux/macOS (cron), toda segunda às 9h, usando uma pasta de lote com a data do dia:**

```cron
0 9 * * 1  cd /caminho/youtube-api-scheduler && .venv/bin/python publicar.py --lote "$(date +\%F)" --agendar auto --auto-confirmar >> envio.log 2>&1
```

**Windows (Agendador de Tarefas), toda segunda às 9h**, usando [`scripts/rodar-semanal.ps1`](scripts/rodar-semanal.ps1) (ele calcula o nome do lote pela data de hoje):

```powershell
$acao = New-ScheduledTaskAction -Execute "powershell.exe" `
  -Argument '-NoProfile -File "C:\caminho\youtube-api-scheduler\scripts\rodar-semanal.ps1"'
$gatilho = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 9am
Register-ScheduledTask -TaskName "youtube-api-scheduler" -Action $acao -Trigger $gatilho
```

Ajuste o nome do lote em `rodar-semanal.ps1` se a sua pasta não for a data do dia.

---

## Cota da API

Cada projeto tem uma cota diária. Valores de referência da documentação oficial (confira os atuais no Google Cloud Console):

| Chamada | Custo |
|---|---|
| `videos.insert` | balde próprio "Video Uploads" (100 por dia por padrão) |
| `captions.insert` | 400 unidades |
| `thumbnails.set` | ≈ 50 unidades |
| `channels.list`, `videos.list`, `videoCategories.list` | ≈ 1 unidade |

O `--simular` imprime uma estimativa de cota do lote.

## Plano B: canal sem verificação por telefone

Capa personalizada exige canal verificado por telefone (youtube.com/verify). Com `capa_modo = "auto"` o script só tenta a capa se o canal permitir. Se não permitir, o vídeo sobe sem capa, aparece **CAPA PENDENTE** com o motivo e o código de saída continua 0. Depois de verificar o canal, rode `--so-capa`. Falha de legenda funciona do mesmo jeito (**LEGENDA PENDENTE** e `--so-legenda`).

---

## Segurança

- **Nunca** versione `client_secret*.json`, `token*.json`, `.env` ou `config.toml` (todos estão no `.gitignore`).
- O refresh token fica só no cofre do sistema. O código nunca abre o `client_secret.json` (quem lê é a biblioteca de OAuth) e nunca imprime nem grava tokens em log.
- O `publicacoes.log` guarda só campos conhecidos (datas, ids, status), nunca cabeçalhos HTTP.
- Tudo sobe privado. O script recusa flags como `--publico` e `--publish`.
- Se você publicar o seu fork, rode `pytest` antes: o teste `tests/test_sanitizacao.py` falha se aparecer segredo, caminho pessoal ou arquivo sensível no repositório.
- Se um segredo vazar, revogue o cliente OAuth no Google Cloud Console e gere outro.

## Testes

```bash
pip install -r requirements-dev.txt
ruff check .
pytest -q
```

Os testes usam um cliente do YouTube falso: **nenhuma chamada real à API** é feita. O CI (`.github/workflows/tests.yml`) roda `ruff` e `pytest` a cada push e pull request.

---

## Como está organizado

```
publicar.py            comando principal (CLI)
yt_scheduler/          módulos: agenda, auth, canal, config, log, lote, upload, validacao
tests/                 testes automatizados (incluindo a checagem de sanitização)
exemplos/              exemplo da estrutura de um lote (arquivos de texto e .srt)
scripts/               script de exemplo para o Agendador de Tarefas do Windows
assets/                banner do README
config.exemplo.toml    configuração de exemplo (sem segredos)
.env.example           variáveis de ambiente de exemplo (sem segredos)
.github/               CI (testes) e modelos de Issue
```

---

## Testou? Conta pra gente

- ⭐ **Deixe uma Star** se o script te poupou tempo. Isso ajuda mais gente a achar o repositório.
- 🐞 **Achou um problema?** Abra uma [Issue de bug](https://github.com/nadiaguedess/youtube-api-scheduler/issues/new?template=bug.md). Não cole tokens, `client_secret` nem links privados.
- 💡 **Tem uma ideia?** Abra uma [Issue de sugestão](https://github.com/nadiaguedess/youtube-api-scheduler/issues/new?template=sugestao.md).
- 🎬 **Mostre o que você fez** abrindo uma [Issue de exemplo](https://github.com/nadiaguedess/youtube-api-scheduler/issues/new?template=compartilhar-exemplo.md) com o link do seu canal ou vídeo (só se for público).

---

## Licença e créditos

[MIT](LICENSE). Use, adapte e redistribua.

Este é um projeto independente. Não é afiliado ao YouTube nem ao Google. "YouTube" e "Google Cloud" são marcas dos seus respectivos donos.

---

<sub>Feito por Nádia · [X](https://x.com/nadiagueds) · [Instagram](https://www.instagram.com/nadiaguedess/)</sub>
