# Calculadora NOC/SOC (Python + Docker)

Versão Python da calculadora de precificação NOC (Zabbix) e SOC (Wazuh). Usa o mesmo front-end e as mesmas regras da versão Worker, e o mesmo banco: Cloudflare D1, `calc-noc-soc`.

## Estrutura

```
app/
  web.py        rotas Flask (mesmas da versão Worker)
  d1.py         cliente do D1 pela API REST
  validacao.py  regras de entrada, sem banco e sem rede
  config.py     variáveis de ambiente
  static/       página e logotipo
tests/          123 testes unitários e de segurança (pytest); e2e em tests/e2e (ver abaixo)
schema.sql      estrutura do banco (referência)
seed.sql        parâmetros iniciais (referência; sem chaves antigas)
migrations/     alterações do banco, em ordem: 002 a 009
```

## Migrações do D1

As migrações ficam em `migrations/` e são aplicadas em ordem, uma vez cada:

- `006_planilha.sql`: preço pela tabela da planilha (ativos por tier, volume, prazo, combo, setup).
- `007_iot_ping.sql`: categoria "IoT e dispositivos conectados", monitorada por ping e teste de porta.
- `008_limpeza.sql`: remove o parâmetro `fxr`, que nenhum cálculo usa.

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

## Como a equipe acessa

O login é feito pelo **Cloudflare Access**, na frente do túnel. A aplicação publica a porta 8090 do host em todas as interfaces (porta interna do container: 8000), e o caminho recomendado é o **Cloudflare Tunnel (cloudflared)**, apontando para `http://10.0.1.100:8090`, com o nome `calc.infrati.cloud`. Quem fez cada alteração é lido do cabeçalho `Cf-Access-Authenticated-User-Email`, que o Access envia. **Importante:** a aplicação não confere o token do Access. Como a porta 8090 está em todas as interfaces, qualquer host da rede interna que a alcance passa direto pela aplicação, sem login. Restrinja essa porta no firewall do servidor para aceitar só o tráfego do cloudflared.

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
```

`requirements.lock` tem as versões testadas. Para reproduzir exatamente essas versões: `pip install -r requirements.lock`. O Dockerfile usa `requirements.txt`, então o lock fica como referência até ser adotado.

## Limitações conhecidas

- **Banco:** o D1 é SQLite. A regra da equipe pede MariaDB ou PostgreSQL. Por enquanto continua no D1, como combinado. Para migrar ao PostgreSQL em 10.0.1.101, basta trocar a classe `D1` por um driver equivalente com o mesmo método `run(sql, params)`, e trocar `?` por `%s`.
- **Transação:** a API REST do D1 executa uma instrução por vez. A alteração de parâmetro e o registro de auditoria são duas chamadas; se a segunda falhar, a alteração fica sem registro. O erro é logado.
