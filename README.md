# Calculadora NOC/SOC (Python + Docker)

Versão Python da calculadora de precificação NOC (Zabbix) e SOC (Wazuh). Usa o mesmo front-end e as mesmas regras da versão Worker, e o mesmo banco: Cloudflare D1, `calc-noc-soc`.

## Estrutura

```
app/
  web.py        rotas Flask (mesmas da versão Worker, mais as rotas do pentest)
  pentest.py    cálculo do pentest (teste de intrusão), 100% parametrizado
  d1.py         cliente do D1 pela API REST
  acesso.py     valida o JWT do Cloudflare Access em cada requisição
  validacao.py  regras de entrada, sem banco e sem rede
  openapi.json  especificação da API (OpenAPI 3.0.3), servida em /api/openapi.json
  config.py     variáveis de ambiente
  static/       página e logotipo
tests/          212 testes unitários e de segurança (pytest), inclusive a validação do token do Access; e2e em tests/e2e (ver abaixo)
schema.sql      estrutura do banco (referência)
seed.sql        parâmetros iniciais (referência; sem chaves antigas)
migrations/     alterações do banco, em ordem: 002 a 013
```

## Migrações do D1

As migrações ficam em `migrations/` e são aplicadas em ordem, uma vez cada:

- `006_planilha.sql`: preço pela tabela da planilha (ativos por tier, volume, prazo, combo, setup).
- `007_iot_ping.sql`: categoria "IoT e dispositivos conectados", monitorada por ping e teste de porta.
- `008_limpeza.sql`: remove o parâmetro `fxr`, que nenhum cálculo usa.
- `010_disco_v5.sql`: disco pela matemática do Wazuh 5 e do Zabbix (eventos, categorias e 50 GB de sistema).
- `011_rotulo_dispositivos_rede.sql`: rótulo "Dispositivos de rede (Syslog e API, sem agente)" no SOC. Só muda o nome.
- `012_ha_replicas.sql`: parâmetros do HA do indexer (`wazuh_replicas`, `ha_fator_preco`). **A aplicação não sobe sem elas**: o cálculo lê esses parâmetros.
- `013_pentest_parametros.sql`: parâmetros do pentest (grupo `pentest`) e as tabelas `pentest_alvos` e `pentest_modalidades`. **Não aplicada no D1 ainda**: sem ela, a tela Pentest responde 409. Aplicar só com cópia prévia das tabelas.

Antes de aplicar qualquer migração no banco de produção, faça cópia das tabelas.

## Pré-requisitos

1. **Docker e Docker Compose** no servidor 10.0.1.100.
2. **API token do Cloudflare** com permissão **Account → D1 → Edit**, na conta INFRATI. Guarde o valor; ele não aparece de novo.
3. **Aplicação Access** protegendo o nome por onde a equipe vai acessar (ex.: `calc.infrati.cloud`). É ela que exige o login; a aplicação não verifica o token sozinha.

## Instalação

```bash
cp .env.example .env        # preencha CF_API_TOKEN
docker compose up -d --build
curl http://localhost:8090/api/saude   # deve responder {"ok":true,...}
```

### Atualizar o servidor sem mexer no `.env`

O `.env` fica fora do git. Depois de cada `git pull`, rode:

```bash
python3 scripts/sincronizar_env.py
```

O script só age quando o `.env.example` tem chave nova: faz backup do `.env` (`.env.bak-AAAAMMDDHHMMSS`, fora do git) e acrescenta a chave com o valor padrão do exemplo. Valores já preenchidos nunca são alterados. Sem chave nova, o arquivo não é tocado. Depois, `docker compose up -d --build`.

## Como a equipe acessa

O login é feito pelo **Cloudflare Access**, na frente do túnel. A aplicação publica a porta 8090 do host em todas as interfaces (porta interna do container: 8000), e o caminho recomendado é o **Cloudflare Tunnel (cloudflared)**, apontando para `http://10.0.1.100:8090`, com o nome `calc.infrati.cloud`. A aplicação confere, em cada requisição, o JWT que o Access envia no cabeçalho `Cf-Access-Jwt-Assertion` (ou no cookie `CF_Authorization`): assinatura com as chaves do time, AUD da aplicação e emissor do time. Quem fez cada alteração é o e-mail desse token. Sem token válido, a resposta é 401. As variáveis `CF_ACCESS_TEAM_DOMAIN` e `CF_ACCESS_AUD` estão no `.env`; o compose não sobe sem elas. A porta 8090 segue publicada em todas as interfaces, como hoje. Quem a alcança sem o token do Access recebe 401 em qualquer rota, exceto `/api/saude`, que o healthcheck usa.

## Testes

```bash
pip install -r requirements.txt pytest
pytest -q
```

Os testes de navegador rodam contra um servidor local com banco de teste (Chrome em `/usr/bin/google-chrome`, Playwright instalado):

```bash
python tests/e2e/servidor_local.py /tmp/e2e.db 8765      # sobe a app com banco de teste
python tests/e2e/fluxo_navegador.py 8765                 # fluxo completo da cotação
python tests/e2e/margem_navegador.py 8765                # confere a conta da margem interna
python tests/e2e/xss_navegador.py 8765                   # confere que o texto do usuário não executa
python tests/e2e/paridade_planilha.py 8765               # confere os valores com a planilha de referência
python tests/e2e/csp_navegador.py 8770                   # sobe a própria instância e confere o CSP em todas as telas (porta livre)
```

`requirements.lock` tem as versões testadas. Para reproduzir exatamente essas versões: `pip install -r requirements.lock`. O Dockerfile usa `requirements.txt`, então o lock fica como referência até ser adotado.

## Limitações conhecidas

- **Banco:** o D1 é SQLite. A regra da equipe pede MariaDB ou PostgreSQL. Por enquanto continua no D1, como combinado. Para migrar ao PostgreSQL em 10.0.1.101, basta trocar a classe `D1` por um driver equivalente com o mesmo método `run(sql, params)`, e trocar `?` por `%s`.
- **Transação:** a API REST do D1 executa uma instrução por vez. A alteração de parâmetro e o registro de auditoria são duas chamadas; se a segunda falhar, a alteração fica sem registro. O erro é logado.
