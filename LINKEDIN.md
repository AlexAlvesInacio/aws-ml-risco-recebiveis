Como utilizar dados para antecipar o risco de atraso em contas a receber?

A partir de um desafio do dia a dia financeiro, desenvolvi um projeto end-to-end que integra Engenharia de Dados, Machine Learning e infraestrutura na AWS.

O objetivo é estimar a probabilidade de atraso de um título no momento da emissão, permitindo que a equipe de cobrança priorize ações preventivas.

A arquitetura inclui:
• Geração de 20 mil registros sintéticos com Python e Pandas.
• Pipeline de preparação, treinamento e validação de modelos com Scikit-learn.
• Comparação entre regressão logística e gradient boosting com validação cruzada.
• Provisionamento de infraestrutura com Terraform, Docker, AWS S3, EC2, IAM e Systems Manager.
• Disponibilização do modelo por API REST com Flask e Gunicorn, interface web e testes com Pytest.

O modelo selecionado atingiu ROC AUC de 0,7581 e identificou 65,65% dos atrasos no conjunto de teste sintético, com limiar de decisão ajustado para cobrança preventiva.

Um ponto importante foi trabalhar todo o ciclo da solução: da geração dos dados ao provisionamento, disponibilização e destruição da infraestrutura, com 14 recursos AWS destruídos ao final do laboratório.

O projeto partiu de um laboratório de Terraform da Data Science Academy, que adaptei para um problema financeiro, com dados, modelo e aplicação próprios.

Código e documentação: https://github.com/AlexAlvesInacio/aws-ml-risco-recebiveis

#EngenhariaDeDados #AWS #Terraform #Python #MachineLearning #MLOps #Docker #CloudComputing
