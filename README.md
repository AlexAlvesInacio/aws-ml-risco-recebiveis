# Risco de atraso de títulos a receber: ML na AWS com Terraform

Projeto de ponta a ponta que estima a probabilidade de um título a receber ser pago em atraso e publica o modelo como API na AWS, com toda a infraestrutura criada por código (Terraform).

A ideia vem do dia a dia de BI financeiro: a equipe de cobrança costuma agir depois que o título vence. Com um score de risco no momento da emissão, dá para priorizar contatos preventivos, ajustar limite de crédito e sugerir formas de pagamento mais seguras.

![Resultado da previsão na API publicada na AWS](docs/prints/pagina.png)

## O que o projeto entrega

- **Dados sintéticos realistas** (`aplicacao/ml/gera_dados.py`): 20 mil títulos com valor, prazo, tempo de relacionamento, histórico de atrasos, uso do limite de crédito, forma de pagamento e segmento do cliente. As regras imitam padrões conhecidos de contas a receber e a semente fixa garante reprodutibilidade.
- **Treino com comparação de modelos** (`aplicacao/ml/treina_modelo.py`): regressão logística contra gradient boosting em validação cruzada de 5 dobras, escolha automática do vencedor, limiar de decisão otimizado por F1 e importância das variáveis por permutação.
- **API Flask** (`aplicacao/app.py`): página web com formulário e endpoint JSON versionado, validação de entrada e rota de saúde.
- **Infraestrutura como código** (`iac/`): bucket S3 privado, EC2 Amazon Linux 2023 sempre na AMI mais recente, IAM com privilégio mínimo, acesso por Session Manager (sem porta 22) e API servida por gunicorn como serviço do systemd.
- **Testes automatizados** (`tests/`) com pytest.

## Arquitetura

```mermaid
flowchart LR
    Dev[Container Docker<br>Terraform + AWS CLI] -->|terraform apply| AWS
    subgraph AWS[AWS us-east-2]
        S3[(Bucket S3<br>código da aplicação)]
        EC2[EC2 Amazon Linux 2023<br>treina o modelo e roda gunicorn :5000]
        IAM[IAM Role<br>leitura do S3 + SSM]
        S3 --> EC2
        IAM --> EC2
    end
    Usuario[Navegador ou sistema] -->|HTTP 5000| EC2
```

O modelo é treinado na própria EC2 durante o primeiro boot. Assim a versão do scikit-learn usada no treino é exatamente a mesma usada pela API, evitando o erro clássico de carregar um `joblib` gerado em outra versão.

## Resultados do modelo

Números do conjunto de teste (4.000 títulos, taxa de atraso de 24,6%). O arquivo completo está em [`docs/metricas.json`](docs/metricas.json).

| Métrica | Valor |
|---|---|
| Modelo escolhido | Gradient boosting (ROC AUC 0,752 na validação cruzada contra 0,751 da logística) |
| ROC AUC | 0,758 |
| Precisão média (PR) | 0,530 |
| Limiar de alerta | 0,26 |
| Recall no limiar | 65,7% dos atrasos identificados |
| Precisão no limiar | 43,5% |

As variáveis mais importantes foram o percentual de atraso nos últimos 12 meses, o uso do limite de crédito, a forma de pagamento e o valor do título. A faixa de risco devolvida pela API é baixa abaixo do limiar, média entre o limiar e 50% e alta a partir de 50%.

## Como executar

### Pré-requisitos

Docker, uma conta AWS e credenciais AWS válidas com permissões para provisionar os recursos do laboratório (S3, EC2, IAM, SSM e STS). Não use credenciais da conta root nem versione chaves de acesso.

### 1. Rodar localmente (opcional)

```bash
cd aplicacao
python -m venv .venv
source .venv/bin/activate          # no Windows: .venv\Scripts\activate
pip install -r requirements.txt pytest
python ml/gera_dados.py
python ml/treina_modelo.py
python app.py                      # abre em http://localhost:5000
cd .. && pytest -q
```

### 2. Subir a imagem de ferramentas

```bash
docker build -t risco-recebiveis-tools .
docker run -dit --name risco-recebiveis -v ./:/projeto risco-recebiveis-tools
docker exec -it risco-recebiveis bash
terraform version && aws --version
aws configure                      # informe a chave e a região us-east-2
```

No Windows, troque `./` pelo caminho completo da pasta do projeto.

### 3. Criar a infraestrutura

```bash
terraform init
terraform plan -var="cidr_liberado=SEU.IP.AQUI/32"
terraform apply -var="cidr_liberado=SEU.IP.AQUI/32"
```

Ao final o Terraform mostra `api_url`. Aguarde de 3 a 5 minutos para a EC2 instalar as dependências e treinar o modelo, e então abra o endereço no navegador.

Substitua `SEU.IP.AQUI` pelo seu IP público. **Segurança:** o valor padrão original de `cidr_liberado` permite acesso de qualquer IP à porta 5000. Use o CIDR restrito nos comandos acima; a API usa HTTP sem autenticação e destina-se exclusivamente a um laboratório com dados sintéticos. Para produção, implemente HTTPS, autenticação e execução do serviço com usuário sem privilégios.

### 4. Testar a API

```bash
curl -X POST http://SEU_DNS:5000/api/v1/prever \
  -H "Content-Type: application/json" \
  -d '{"valor_titulo": 4200, "prazo_dias": 30, "tempo_cliente_meses": 24,
       "qtd_titulos_12m": 10, "pct_atraso_12m": 20, "uso_limite_pct": 60,
       "forma_pagamento": "boleto", "segmento": "varejo"}'
```

Resposta:

```json
{"alerta": true, "faixa_risco": "medio", "limiar": 0.26,
 "modelo": "gradient_boosting", "probabilidade_atraso": 0.3554}
```

Outras rotas: `GET /api/v1/modelo` (métricas do modelo em produção) e `GET /saude`.

### 5. Destruir tudo

```bash
terraform destroy -var="cidr_liberado=SEU.IP.AQUI/32"
```

O bucket usa `force_destroy`, então é apagado mesmo com arquivos dentro. Na execução documentada, o Terraform informou a destruição de 14 recursos. A API não permanece disponível após a destruição.

## Estrutura

```
.
├── Dockerfile                  imagem com Terraform e AWS CLI mais recentes
├── aplicacao/                  tudo o que vai para a EC2
│   ├── app.py
│   ├── requirements.txt
│   ├── ml/gera_dados.py
│   ├── ml/treina_modelo.py
│   ├── templates/index.html
│   └── static/estilo.css
├── iac/                        Terraform
│   ├── versions.tf
│   ├── variables.tf
│   ├── main.tf
│   ├── user_data.sh.tftpl
│   └── outputs.tf
├── tests/test_app.py
└── docs/                       métricas e prints
```

## Prints

Formulário da aplicação rodando na EC2 criada pelo Terraform:

![Formulário](docs/prints/formulario.png)

Resultado para um cliente com 2 meses de relacionamento e 50% dos títulos pagos em atraso: probabilidade de 67,9%, risco alto.

![Resultado](docs/prints/pagina.png)

O `terraform apply` criou 14 recursos (bucket, objetos no S3, IAM, security group e EC2) e devolveu o endereço da API em `api_url`.

## Próximos passos

Trocar os dados sintéticos por uma extração real anonimizada (por exemplo, de um ERP em SQL Server), guardar o estado do Terraform em backend S3, colocar um load balancer com HTTPS na frente da API e automatizar testes e `terraform plan` com GitHub Actions.

## Créditos

A base de infraestrutura (S3 + EC2 + Flask provisionados com Terraform) partiu de um laboratório do curso de Terraform da Data Science Academy. Tema, dados, modelo, aplicação e modernização da infraestrutura foram desenvolvidos por mim.

## Licença

MIT (ver [`LICENSE`](LICENSE)).
